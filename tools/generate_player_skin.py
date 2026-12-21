#!/usr/bin/env python3
"""Extract the approved 7-view turnaround and build PlayerSkin128.png.

The atlas is a 128x128 opaque palette. Each used cell is sampled at its
pixel center so point filtering cannot bleed neighboring colors.

Unity ignores this script because it lives outside Assets/.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIN_PATH = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Textures", "PlayerSkin128.png")
REF_CANDIDATES_4 = [
    os.path.join(ROOT, "tools", "refs", "swordsman_ref_turnaround_4views.png"),
    "/home/ubuntu/.cursor/projects/agent-repos-critsau/uploads/swordsman_ref_turnaround_4views_5762.png",
    "/home/ubuntu/.cursor/projects/agent-repos-critsau/assets/swordsman_ref_turnaround_4views.png",
]
REF_CANDIDATES_TB = [
    os.path.join(ROOT, "tools", "refs", "swordsman_ref_turnaround_top_bottom.png"),
    "/home/ubuntu/.cursor/projects/agent-repos-critsau/uploads/swordsman_ref_turnaround_top_bottom_f175.png",
    "/home/ubuntu/.cursor/projects/agent-repos-critsau/assets/swordsman_ref_turnaround_top_bottom.png",
]

TEX = 128
# Coarser grid than the original 80-voxel carve so each cube reads larger.
# 44 voxels keeps the lean silhouette, face, coat flaps, boots, and katana.
H = 44  # voxel height, boot soles at y=0, hair tip at y=H-1
VOXEL_REF_H = 80  # previous fine-grid height; sculpt thresholds scale from this


def _first_existing(paths):
    for path in paths:
        if os.path.exists(path):
            return path
    raise FileNotFoundError("turnaround reference not found: " + ", ".join(paths))


def load_turnaround_images():
    four = np.array(Image.open(_first_existing(REF_CANDIDATES_4)).convert("RGB"))
    topb = np.array(Image.open(_first_existing(REF_CANDIDATES_TB)).convert("RGB"))
    return four, topb


def _luma(rgb):
    return rgb.astype(np.int32).sum(axis=2) / 3.0


def segment_foreground(rgb, label_cut=0.90):
    """Foreground vs studio gray, keeping pale skin, gold fittings, and dark cloth."""
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    luma = (r.astype(np.int32) + g + b) / 3.0
    warm = (r > b + 14) & (r > 150) & (g > 120) & (luma < 245)
    gold = (r > 130) & (g > 90) & (b < 140) & (r > b + 35) & (g > b + 15) & (luma < 210)
    dark = luma < 118
    fg = dark | warm | gold
    h = fg.shape[0]
    fg[int(h * label_cut) :, :] = False
    fg = ndimage.binary_closing(fg, iterations=2)
    fg = ndimage.binary_fill_holes(fg)
    # Recover anti-aliased silhouette pixels that sit next to the dark body.
    near = ndimage.binary_dilation(fg, iterations=1)
    edge = near & (luma < 188) & (luma >= 118)
    fg = fg | edge
    fg = ndimage.binary_closing(fg, iterations=1)
    fg = ndimage.binary_fill_holes(fg)
    fg[int(h * label_cut) :, :] = False
    return fg


def largest_components(fg, count, min_size=1500):
    lab, n = ndimage.label(fg)
    sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
    comps = []
    for i, size in enumerate(sizes, start=1):
        if size < min_size:
            continue
        ys, xs = np.where(lab == i)
        comps.append(
            {
                "id": i,
                "size": int(size),
                "bbox": (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())),
            }
        )
    comps.sort(key=lambda c: -c["size"])
    comps = comps[:count]
    comps.sort(key=lambda c: c["bbox"][0])
    return lab, comps


@dataclass
class AlignedView:
    name: str
    rgb: np.ndarray  # high-res crop, image Y down
    mask: np.ndarray
    rgb_h: np.ndarray  # height-normalized, image Y down, shape (H, W, 3)
    mask_h: np.ndarray  # shape (H, W)
    # voxel axis mapping
    flip_x: bool  # True when image-right is negative voxel axis


def _crop_component(rgb, lab, comp):
    x0, y0, x1, y1 = comp["bbox"]
    mask = lab[y0 : y1 + 1, x0 : x1 + 1] == comp["id"]
    crop = rgb[y0 : y1 + 1, x0 : x1 + 1].copy()
    # Drop leftover floor: keep rows that still contain dark boot/cloth pixels.
    luma = _luma(crop)
    dark_rows = np.where((mask & (luma < 110)).any(axis=1))[0]
    if len(dark_rows):
        top = int(dark_rows.min())
        bot = int(dark_rows.max())
        mask = mask[top : bot + 1]
        crop = crop[top : bot + 1]
        # tighten x
        ys, xs = np.where(mask)
        mask = mask[:, xs.min() : xs.max() + 1]
        crop = crop[:, xs.min() : xs.max() + 1]
    crop[~mask] = (0, 0, 0)
    return crop, mask


def downsample_mask(mask, height, width, keep_thin=True):
    """Area-downsample a boolean mask. Thin hair and hilts survive in the upper rows."""
    src_h, src_w = mask.shape
    out = np.zeros((height, width), dtype=bool)
    hair_rows = int(height * 0.28)
    for y in range(height):
        y0 = int(y * src_h / height)
        y1 = max(y0 + 1, int((y + 1) * src_h / height))
        for x in range(width):
            x0 = int(x * src_w / width)
            x1 = max(x0 + 1, int((x + 1) * src_w / width))
            block = mask[y0:y1, x0:x1]
            if block.size == 0:
                continue
            if keep_thin and y >= height - hair_rows:
                out[y, x] = bool(block.any())
            else:
                out[y, x] = float(block.mean()) >= 0.34
    return out


def _normalize_height(crop, mask, height=H):
    ch, cw = mask.shape
    nw = max(1, int(round(cw * (height / float(ch)))))
    rgb_h = np.array(Image.fromarray(crop).resize((nw, height), Image.Resampling.BOX))
    # downsample_mask keeps thin pixels on high Y, so flip to put hair there first.
    mask_h = np.flipud(downsample_mask(np.flipud(mask), height, nw, keep_thin=True))
    rgb_h[~mask_h] = (0, 0, 0)
    return rgb_h, mask_h


def extract_aligned_views(height=H):
    four, topb = load_turnaround_images()
    fg4 = segment_foreground(four)
    lab4, comps4 = largest_components(fg4, 4)
    if len(comps4) != 4:
        raise RuntimeError(f"expected 4 orthographic figures, found {len(comps4)}")

    # Front image-right is the character's left (-X). Back image-left is -X.
    # Left view faces -X: image-left is front (+Z). Right view faces +X: image-left is back (-Z).
    specs = [
        ("front", True),
        ("left", True),
        ("back", False),
        ("right", False),
    ]
    views = {}
    for (name, flip_x), comp in zip(specs, comps4):
        crop, mask = _crop_component(four, lab4, comp)
        rgb_h, mask_h = _normalize_height(crop, mask, height)
        views[name] = AlignedView(name, crop, mask, rgb_h, mask_h, flip_x)

    fg7 = segment_foreground(topb, label_cut=0.88)
    lab7, comps7 = largest_components(fg7, 3, min_size=2000)
    if len(comps7) != 3:
        raise RuntimeError(f"expected top/bottom/iso figures, found {len(comps7)}")
    extra_names = ["top", "bottom", "iso"]
    extras = {}
    for name, comp in zip(extra_names, comps7):
        crop, mask = _crop_component(topb, lab7, comp)
        extras[name] = (crop, mask)
    return views, extras


def view_masks_voxel(views, height=H):
    """Return body-space masks with y=0 at the soles.

    Front/back: (Y, X) with X increasing toward +X (character right).
    Left/right: (Y, Z) with Z increasing toward +Z (character front).
    """
    out = {}
    for name, view in views.items():
        mask = np.flipud(view.mask_h)
        rgb = np.flipud(view.rgb_h)
        if name in ("front", "left"):
            # front: image-right = -X, so flip to make index increase with +X
            # left: image-left = +Z, so flip to make index increase with +Z
            mask = np.fliplr(mask)
            rgb = np.fliplr(rgb)
        out[name] = {"mask": mask, "rgb": rgb, "view": view}
    return out


def is_background_color(rgb):
    r, g, b = [int(v) for v in rgb]
    luma = (r + g + b) / 3.0
    sat = max(r, g, b) - min(r, g, b)
    return luma >= 175 and sat <= 18


def is_gold_color(rgb):
    r, g, b = [int(v) for v in rgb]
    return r > 130 and g > 90 and b < 145 and r > b + 35 and g > b + 15


def is_skin_color(rgb):
    r, g, b = [int(v) for v in rgb]
    luma = (r + g + b) / 3.0
    return r > b + 12 and r > 145 and g > 115 and luma < 245 and luma > 120


def is_silver_color(rgb):
    r, g, b = [int(v) for v in rgb]
    luma = (r + g + b) / 3.0
    sat = max(r, g, b) - min(r, g, b)
    return luma >= 145 and sat <= 36 and luma < 245


def clean_sample(rgb, fallback):
    if rgb is None or is_background_color(rgb):
        return fallback
    return tuple(int(v) for v in rgb)


def sample_highres(view: AlignedView, u, v_from_bottom, height=H):
    """Sample the high-res crop. u is 0..1 across the normalized voxel width."""
    ch, cw = view.mask.shape
    # normalized voxel image uses the same aspect as the crop
    x = int(np.clip(round(u * (cw - 1)), 0, cw - 1))
    y_from_top = int(np.clip(round((1.0 - v_from_bottom) * (ch - 1)), 0, ch - 1))
    if view.mask[y_from_top, x]:
        return tuple(int(c) for c in view.rgb[y_from_top, x])
    # search nearby foreground
    best = None
    best_d = 1e9
    for rad in range(1, 8):
        y0, y1 = max(0, y_from_top - rad), min(ch, y_from_top + rad + 1)
        x0, x1 = max(0, x - rad), min(cw, x + rad + 1)
        sub_m = view.mask[y0:y1, x0:x1]
        if not sub_m.any():
            continue
        ys, xs = np.where(sub_m)
        for yy, xx in zip(ys, xs):
            d = (yy + y0 - y_from_top) ** 2 + (xx + x0 - x) ** 2
            if d < best_d:
                best_d = d
                best = tuple(int(c) for c in view.rgb[yy + y0, xx + x0])
        if best is not None:
            return best
    return None


class PaletteAtlas:
    """Pack opaque colors into 128x128, one pixel per cell, sampled at centers."""

    def __init__(self):
        self.colors = []
        self.index = {}
        self.image = np.zeros((TEX, TEX, 4), dtype=np.uint8)

    def quantize(self, rgb):
        r, g, b = [int(v) for v in rgb]
        # Keep accents crisp; gently posterize cloth so the atlas stays compact.
        if is_gold_color((r, g, b)) or is_silver_color((r, g, b)) or is_skin_color((r, g, b)):
            return (r, g, b)
        return (r & ~3, g & ~3, b & ~3)

    def add(self, rgb):
        key = self.quantize(rgb)
        if key not in self.index:
            if len(self.colors) >= TEX * TEX:
                # Fold into the nearest existing color.
                arr = np.array(self.colors, dtype=np.int16)
                d = np.abs(arr - np.array(key, dtype=np.int16)).sum(axis=1)
                key = self.colors[int(np.argmin(d))]
            else:
                self.index[key] = len(self.colors)
                self.colors.append(key)
        return self.index[key]

    def uv(self, color_index):
        x = color_index % TEX
        y = color_index // TEX
        return ((x + 0.5) / TEX, 1.0 - (y + 0.5) / TEX)

    def build_image(self):
        self.image[:, :] = (12, 13, 16, 255)
        for i, (r, g, b) in enumerate(self.colors):
            x = i % TEX
            y = i // TEX
            self.image[y, x] = (r, g, b, 255)
        # Fill unused cells with opaque charcoal so any stray sample stays solid.
        return self.image

    def save(self, path=SKIN_PATH):
        img = self.build_image()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Image.fromarray(img, "RGBA").save(path)
        opaque = int(np.sum(img[:, :, 3] == 255))
        print(f"wrote {path} colors={len(self.colors)} opaque={opaque}")
        return img


def main():
    views, extras = extract_aligned_views()
    debug = os.path.join("/tmp", "player_turnaround_views")
    os.makedirs(debug, exist_ok=True)
    for name, view in views.items():
        Image.fromarray(view.rgb_h).save(os.path.join(debug, f"{name}.png"))
        Image.fromarray(view.mask_h.astype(np.uint8) * 255).save(os.path.join(debug, f"{name}_mask.png"))
        print(name, "highres", view.mask.shape, "norm", view.mask_h.shape, "flip", view.flip_x)
    for name, (crop, mask) in extras.items():
        print(name, "highres", mask.shape)
        Image.fromarray(crop).save(os.path.join(debug, f"{name}.png"))
    print("extracted aligned turnaround views")


if __name__ == "__main__":
    main()
