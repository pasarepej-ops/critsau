#!/usr/bin/env python3
"""Reconstruct the player from the approved 7-view turnaround.

Orthographic silhouettes are carved into a voxel visual hull, split into the
articulated Unity parts, and colored by projecting the matching turnaround
view onto every outward face.

Unity ignores this script because it lives outside Assets/.
"""
from __future__ import annotations

import argparse
import math
import os
from collections import defaultdict

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

from generate_player_skin import (
    H,
    VOXEL_REF_H,
    PaletteAtlas,
    SKIN_PATH,
    clean_sample,
    downsample_mask,
    extract_aligned_views,
    is_gold_color,
    is_silver_color,
    is_skin_color,
    sample_highres,
    view_masks_voxel,
)

# Scale distances that were tuned on the 80-voxel grid.
VOXEL_SCALE = H / float(VOXEL_REF_H)


def vox_i(n, minimum=1):
    return max(minimum, int(round(n * VOXEL_SCALE)))


def vox_f(n):
    return n * VOXEL_SCALE

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Models", "Player")
PREVIEW_DIR = "/tmp/player_previews"
COMPARE_PATH = "/tmp/player_previews/side_by_side_7view.png"

PLAYER_WORLD_SCALE = 0.8
TARGET_WORLD_HEIGHT = 1.84

# Filled after the uniform world-height fit. Values are local Unity units.
ASSEMBLY = {}
FIT_SCALE = 1.0


def guid_for(rel_path):
    import hashlib

    return hashlib.md5(("critsau-player-" + rel_path).encode("utf-8")).hexdigest()


MODEL_META_PATHS = {
    "PlayerHead": "3d680c46eca7e5083cd37847b4c5bd04",
    "PlayerTorso": "7288815512702e43ede9c7cade0a26ec",
}


def keep_existing_meta(path):
    return os.path.exists(path)


# Face axes: outward normal, corners in right-handed CCW order from outside.
FACES = (
    ((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
    ((-1, 0, 0), ((0, 0, 1), (0, 1, 1), (0, 1, 0), (0, 0, 0))),
    ((0, 1, 0), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))),
    ((0, -1, 0), ((0, 0, 1), (0, 0, 0), (1, 0, 0), (1, 0, 1))),
    ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
    ((0, 0, -1), ((1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0))),
)


def write_obj(path, name, verts, norms, uvs, faces):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# Visual-hull voxel mesh from turnaround: {name}\n")
        f.write(f"o {name}\n")
        for x, y, z in verts:
            f.write(f"v {x:.5f} {y:.5f} {z:.5f}\n")
        for u, v in uvs:
            f.write(f"vt {u:.6f} {v:.6f}\n")
        for x, y, z in norms:
            f.write(f"vn {x:.5f} {y:.5f} {z:.5f}\n")
        for a, b, c in faces:
            f.write(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}\n")


def _hilt_mask(mask):
    """The wrapped hilt is a separate silhouette run beside the head."""
    h, w = mask.shape
    y0, y1 = int(h * 0.06), int(h * 0.36)
    cand = np.zeros_like(mask)
    for y in range(y0, y1):
        xs = np.where(mask[y])[0]
        if len(xs) == 0:
            continue
        breaks = np.where(np.diff(xs) > 1)[0]
        runs = []
        start = 0
        for b in list(breaks) + [len(xs) - 1]:
            runs.append(xs[start : b + 1])
            start = b + 1
        if len(runs) <= 1:
            continue
        runs.sort(key=len, reverse=True)
        for run in runs[1:]:
            if 2 <= len(run) <= 28:
                cand[y, run] = True
    if not cand.any():
        return cand
    lab, n = ndimage.label(cand)
    best = None
    best_size = 0
    for i in range(1, n + 1):
        size = int((lab == i).sum())
        if size > best_size:
            best_size = size
            best = i
    if best is None or best_size < 20:
        return np.zeros_like(mask)
    return lab == best


def _bronze_mask(rgb, mask):
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    return mask & (r > 110) & (g > 70) & (b < 140) & (r > b + 22) & (g > b + 6)


def saya_length_fraction(back_view):
    """Saya length from tsuba to the bronze tip, as a fraction of crop height."""
    mask = back_view.mask
    hilt = _hilt_mask(mask)
    bronze = _bronze_mask(back_view.rgb, mask)
    if not hilt.any() or not bronze.any():
        return 0.52
    ys, xs = np.where(hilt)
    pts = np.stack([xs.astype(np.float64), ys.astype(np.float64)], axis=1)
    center = pts.mean(axis=0)
    cov = np.cov((pts - center).T)
    vals, vecs = np.linalg.eigh(cov)
    direction = vecs[:, int(np.argmax(vals))]
    direction = direction / (np.linalg.norm(direction) + 1e-9)
    if direction[1] < 0:
        direction = -direction
    proj = (pts - center) @ direction
    tsuba = center + direction * float(proj.max())
    by, bx = np.where(bronze)
    # Tip bronze sits well below the tsuba; hilt wrap highlights sit above it.
    low = by > tsuba[1] + mask.shape[0] * 0.18
    if not np.any(low):
        return 0.52
    tip = np.array([float(bx[low].mean()), float(by[low].mean())])
    # Prefer the lowest bronze cluster so a bright tsuba is not treated as the tip.
    tip_y = float(np.percentile(by[low], 85))
    tip_x = float(bx[low][by[low] >= tip_y - 8].mean())
    tip = np.array([tip_x, tip_y])
    length = float(np.linalg.norm(tip - tsuba))
    return float(np.clip(length / float(mask.shape[0]), 0.42, 0.62))


def katana_masks_highres(view, saya_frac=0.52):
    """Detect the diagonal katana on a high-res crop.

    Returns body and katana masks in the same image orientation as the crop.
    """
    mask = view.mask
    hilt = _hilt_mask(mask)
    if not hilt.any():
        return mask.copy(), np.zeros_like(mask)

    ys, xs = np.where(hilt)
    pts = np.stack([xs.astype(np.float64), ys.astype(np.float64)], axis=1)
    center = pts.mean(axis=0)
    cov = np.cov((pts - center).T)
    vals, vecs = np.linalg.eigh(cov)
    direction = vecs[:, int(np.argmax(vals))]
    direction = direction / (np.linalg.norm(direction) + 1e-9)
    # Point the axis downward so the saya continues from the tsuba.
    if direction[1] < 0:
        direction = -direction

    # Tsuba sits at the lower end of the hilt.
    proj = (pts - center) @ direction
    tsuba = center + direction * float(proj.max())
    hilt_len = float(proj.max() - proj.min()) + 6.0
    saya_len = saya_frac * float(mask.shape[0])
    band_r = max(4.5, 8.5 * mask.shape[0] / 600.0)

    yy, xx = np.mgrid[0 : mask.shape[0], 0 : mask.shape[1]]
    relx = xx - tsuba[0]
    rely = yy - tsuba[1]
    along = relx * direction[0] + rely * direction[1]
    lat = np.abs(relx * direction[1] - rely * direction[0])
    # Stop at the saya tip so the band cannot slide onto the coat hem.
    band = mask & (lat <= band_r) & (along >= -hilt_len) & (along <= saya_len)
    # Side views: the hilt axis is steeper than the saya, so an unconstrained
    # band walks onto the front coat hem. Keep the saya on the back half.
    if view.name in ("left", "right"):
        for y in range(mask.shape[0]):
            if y <= tsuba[1] + 4:
                continue
            xs = np.where(mask[y])[0]
            if len(xs) == 0:
                continue
            if view.name == "left":
                # Left view faces -X: image-left is the front.
                front_limit = xs.min() + 0.28 * (xs.max() - xs.min())
                band[y, : int(np.ceil(front_limit))] = False
            else:
                # Right view faces +X: image-right is the front.
                front_limit = xs.max() - 0.28 * (xs.max() - xs.min())
                band[y, int(np.floor(front_limit)) :] = False

    # The body silhouette drops the whole protruding hilt. The saya lies on the
    # coat, so it stays in the body outline and is carved as its own mesh.
    body = mask & ~ndimage.binary_dilation(hilt, iterations=2)
    # Saya tip can stick past the coat; drop thin tip pixels off the core.
    dist = ndimage.distance_transform_edt(mask)
    tip = band & (dist <= 5.0) & (along > saya_len * 0.72)
    body &= ~tip
    katana_full = band | hilt
    return body, katana_full


def strip_katana_view(view, aligned_mask, aligned_rgb):
    body_hi, kat_hi = katana_masks_highres(view)
    h, w = aligned_mask.shape
    body = downsample_mask(body_hi, h, w)
    kat = downsample_mask(kat_hi, h, w)
    # Keep the normalized silhouette as the outer limit.
    body &= aligned_mask
    kat &= aligned_mask
    # Anything in the raw silhouette that the body lost at the hilt stays katana.
    kat |= aligned_mask & ~body
    body = aligned_mask & ~kat
    return body, kat


def center_canvas(mask, rgb, width, x_shift=0):
    h, w = mask.shape
    canvas_m = np.zeros((h, width), dtype=bool)
    canvas_c = np.zeros((h, width, 3), dtype=np.uint8)
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return canvas_m, canvas_c, 0
    cx = float(xs.mean()) + x_shift
    dst0 = int(round(width / 2.0 - cx))
    src0 = 0
    if dst0 < 0:
        src0 = -dst0
        dst0 = 0
    ww = min(w - src0, width - dst0)
    if ww > 0:
        canvas_m[:, dst0 : dst0 + ww] = mask[:, src0 : src0 + ww]
        canvas_c[:, dst0 : dst0 + ww] = rgb[:, src0 : src0 + ww]
    return canvas_m, canvas_c, dst0 - src0


def canvas_shift(mask, width):
    """Horizontal shift that centers this mask on a canvas of the given width."""
    h = mask.shape[0]
    y0, y1 = int(h * 0.45), int(h * 0.70)
    ys, xs = np.where(mask[y0:y1])
    if len(xs) == 0:
        ys, xs = np.where(mask)
    if len(xs) == 0:
        return 0
    return int(round(width / 2.0 - float(xs.mean())))


def apply_shift(mask, rgb, width, shift):
    h = mask.shape[0]
    out_m = np.zeros((h, width), dtype=bool)
    out_c = np.zeros((h, width, 3), dtype=np.uint8)
    src0 = 0
    dst0 = shift
    if dst0 < 0:
        src0 = -dst0
        dst0 = 0
    ww = min(mask.shape[1] - src0, width - dst0)
    if ww > 0:
        out_m[:, dst0 : dst0 + ww] = mask[:, src0 : src0 + ww]
        if rgb is not None:
            out_c[:, dst0 : dst0 + ww] = rgb[:, src0 : src0 + ww]
    return out_m, out_c


def torso_center(mask):
    h = mask.shape[0]
    y0, y1 = int(h * 0.45), int(h * 0.70)
    ys, xs = np.where(mask[y0:y1])
    if len(xs) == 0:
        ys, xs = np.where(mask)
    if len(xs) == 0:
        return mask.shape[1] / 2.0
    return float(xs.mean())


def align_pair(mask_a, rgb_a, mask_b, rgb_b):
    """Center both masks on one canvas. Returns canvases and the source-column shifts."""
    width = max(mask_a.shape[1], mask_b.shape[1]) + 8
    shift_a = int(round(width / 2.0 - torso_center(mask_a)))
    shift_b = int(round(width / 2.0 - torso_center(mask_b)))
    ca, cxa = apply_shift(mask_a, rgb_a, width, shift_a)
    cb, cxb = apply_shift(mask_b, rgb_b, width, shift_b)
    return ca, cxa, cb, cxb, shift_a, shift_b, width


def close_inside(mask, iterations=1):
    """Morphological close that does not erode the canvas border."""
    pad = np.pad(mask, iterations + 1, constant_values=False)
    closed = ndimage.binary_closing(pad, iterations=iterations)
    return closed[iterations + 1 : -(iterations + 1), iterations + 1 : -(iterations + 1)]


def fill_inside(mask):
    pad = np.pad(mask, 1, constant_values=False)
    filled = ndimage.binary_fill_holes(pad)
    return filled[1:-1, 1:-1]


def carve_hull(xy, zy):
    w = xy.shape[1]
    d = zy.shape[1]
    vol = np.zeros((w, H, d), dtype=bool)
    for y in range(H):
        xs = np.where(xy[y])[0]
        zs = np.where(zy[y])[0]
        if len(xs) == 0 or len(zs) == 0:
            continue
        vol[np.ix_(xs, [y], zs)] = True
    return vol


def largest_volume(vol):
    lab, n = ndimage.label(vol)
    if n <= 1:
        return vol
    sizes = ndimage.sum(vol, lab, range(1, n + 1))
    keep = int(np.argmax(sizes)) + 1
    return lab == keep


def landmarks_from_front(xy):
    """Landmarks in voxel Y, soles at 0."""
    widths = []
    runs = []
    for y in range(H):
        xs = np.where(xy[y])[0]
        if len(xs) == 0:
            widths.append(0)
            runs.append(0)
        else:
            widths.append(int(xs.max() - xs.min() + 1))
            runs.append(int(1 + np.sum(np.diff(xs) > 1)))
    widths = np.array(widths)
    # Neck: narrowest row between hair and shoulders, in the upper quarter.
    y_hi = int(H * 0.86)
    y_lo = int(H * 0.68)
    neck = y_lo + int(np.argmin(widths[y_lo:y_hi]))
    # Shoulders: first row below the neck where width jumps.
    shoulder = neck
    shoulder_span = vox_i(8)
    shoulder_jump = vox_i(3)
    for y in range(neck, max(0, neck - shoulder_span), -1):
        if widths[y] >= widths[neck] + shoulder_jump:
            shoulder = y
            break
    # Coat hem: lowest rows still wider than the legs, before the silhouette splits.
    hem = int(H * 0.16)
    hem_look = vox_i(3)
    hem_drop = vox_i(2)
    for y in range(int(H * 0.28), 2, -1):
        if runs[y] >= 2 and widths[y] < widths[min(H - 1, y + hem_look)] - hem_drop:
            hem = y
            break
    # Hip / belt: a bit above mid height, under the torso.
    hip = int(round(H * 0.47))
    boot = max(vox_i(4), int(round(H * 0.11)))
    return {
        "neck": int(neck),
        "shoulder": int(shoulder),
        "hip": int(hip),
        "hem": int(hem),
        "boot": int(boot),
        "widths": widths,
        "runs": runs,
    }


def split_parts(vol, xy, zy, marks):
    """Assign carved voxels to articulated parts."""
    w, h, d = vol.shape
    parts = {name: np.zeros_like(vol) for name in (
        "head", "torso", "arm_l", "arm_r", "leg_l", "leg_r",
        "coat_back", "coat_left", "coat_right",
    )}
    neck = marks["neck"]
    shoulder = marks["shoulder"]
    hip = marks["hip"]
    hem = marks["hem"]
    boot = marks["boot"]

    # Body center from the hip band.
    xs_c = []
    zs_c = []
    for y in range(max(0, hip - vox_i(2)), min(H, hip + vox_i(4))):
        xs, zs = np.where(vol[:, y, :])
        xs_c.extend(xs.tolist())
        zs_c.extend(zs.tolist())
    cx = float(np.mean(xs_c)) if xs_c else w / 2.0
    cz = float(np.mean(zs_c)) if zs_c else d / 2.0

    # Arm inner edge: at each height, arms are the outer X runs if a gap exists,
    # otherwise the outer 28% of the local width, but never inside the chest core.
    def arm_bounds(y):
        xs = np.where(xy[y])[0]
        if len(xs) == 0:
            return None
        # Find gaps
        gaps = np.where(np.diff(xs) > 1)[0]
        if len(gaps) >= 1 and xs.max() - xs.min() > vox_i(8):
            # leftmost run and rightmost run
            left_end = xs[gaps[0]]
            right_start = xs[gaps[-1] + 1]
            return left_end, right_start
        half = (xs.max() - xs.min() + 1) * 0.5
        inner = max(vox_f(3.0), half * 0.52)
        return cx - inner, cx + inner

    # Leg columns from the open front below the hem.
    leg_rows = []
    for y in range(0, max(hem + 1, boot + 2)):
        xs = np.where(xy[y])[0]
        if len(xs) < 2:
            continue
        gaps = np.where(np.diff(xs) > 1)[0]
        if len(gaps) == 0:
            continue
        # two main runs
        left = xs[: gaps[0] + 1]
        right = xs[gaps[-1] + 1 :]
        if len(left) and len(right):
            leg_rows.append((left.min(), left.max(), right.min(), right.max()))
    if leg_rows:
        ll0 = int(np.median([r[0] for r in leg_rows]))
        ll1 = int(np.median([r[1] for r in leg_rows]))
        lr0 = int(np.median([r[2] for r in leg_rows]))
        lr1 = int(np.median([r[3] for r in leg_rows]))
    else:
        ll0, ll1 = int(cx - vox_i(6)), int(cx - vox_i(2))
        lr0, lr1 = int(cx + vox_i(1)), int(cx + vox_i(5))

    # Leg depth from the side silhouette near the boots, inset from the coat.
    z_leg = []
    for y in range(0, boot + vox_i(3)):
        zs = np.where(zy[y])[0]
        if len(zs):
            z_leg.append((int(zs.min()), int(zs.max())))
    if z_leg:
        z0 = int(np.median([a for a, b in z_leg]))
        z1 = int(np.median([b for a, b in z_leg]))
    else:
        z0, z1 = int(cz - vox_i(3)), int(cz + vox_i(4))
    # Legs are slimmer than the coat; keep a forward boot bias.
    z_mid = 0.5 * (z0 + z1)
    z_leg0 = int(round(z_mid - vox_f(2.4)))
    z_leg1 = int(round(z_mid + vox_f(3.2)))

    occupied = np.argwhere(vol)
    for x, y, z in occupied:
        x = int(x)
        y = int(y)
        z = int(z)
        # The detected neck row sits across the lower face. The chin is the
        # voxel row below it, so the whole jaw stays with the head.
        chin = max(0, neck - 1)
        if y >= chin:
            parts["head"][x, y, z] = True
            continue

        bounds = arm_bounds(y) if hip - 1 <= y <= shoulder + 1 else None
        if bounds is not None and y <= shoulder + 1 and y >= hip - 1:
            left_edge, right_edge = bounds
            if x <= left_edge:
                parts["arm_l"][x, y, z] = True
                continue
            if x >= right_edge:
                parts["arm_r"][x, y, z] = True
                continue

        # Legs live inside the coat from the soles up to the hip.
        boot_z_pad = vox_i(2) if y <= boot else 0
        in_left_leg = (ll0 - 1) <= x <= (ll1 + 1) and z_leg0 <= z <= z_leg1 + boot_z_pad
        in_right_leg = (lr0 - 1) <= x <= (lr1 + 1) and z_leg0 <= z <= z_leg1 + boot_z_pad
        if y <= hip and (in_left_leg or in_right_leg) and y < neck:
            # Below the hem the silhouette is the legs themselves.
            if y <= hem + 1 or in_left_leg or in_right_leg:
                if x < cx and in_left_leg:
                    parts["leg_l"][x, y, z] = True
                    continue
                if x >= cx and in_right_leg:
                    parts["leg_r"][x, y, z] = True
                    continue

        # Remaining lower voxels are the coat shell.
        if y < hip + 2:
            # hollow later; mark candidate
            if z <= cz - 0.2 and abs(x - cx) <= vox_f(1.2) and y < hip - vox_i(2):
                # back slit stays open lower down; still coat beside it
                pass
            if x < cx - 0.4 and z > cz - 1:
                parts["coat_left"][x, y, z] = True
            elif x > cx + 0.4 and z > cz - 1:
                parts["coat_right"][x, y, z] = True
            else:
                parts["coat_back"][x, y, z] = True
            continue

        parts["torso"][x, y, z] = True

    # Hollow the coat to a thin shell and keep the front open.
    # Two voxels on the 80-grid becomes one voxel on the coarser carve.
    coat_shell = max(1, vox_i(2))
    for name in ("coat_back", "coat_left", "coat_right"):
        shell = parts[name]
        if not shell.any():
            continue
        eroded = ndimage.binary_erosion(shell, iterations=coat_shell)
        parts[name] = shell & ~eroded

    # Open the front V below the belt so legs read from the front.
    coat_v = vox_f(1.6)
    hem_keep = hem + vox_i(4)
    for y in range(0, hip):
        for x in range(w):
            if abs(x - cx) <= coat_v:
                parts["coat_left"][x, y, :] = False
                parts["coat_right"][x, y, :] = False
                # keep a little of the back coat across the slit only above mid-calf
                if y < hem_keep:
                    parts["coat_back"][x, y, int(cz) :] = False

    # Make sure legs exist even where the hull was coat-solid: stamp slim legs
    # from the measured columns if the split left them too thin.
    def stamp_leg(part, x0, x1):
        for y in range(0, hip + 1):
            # taper slightly toward the knee
            t = y / float(max(1, hip))
            xa = int(round(x0 + 0.15))
            xb = int(round(x1 - 0.15))
            z_a = z_leg0
            z_b = z_leg1 + (vox_i(2) if y <= boot else 0)
            if y <= boot:
                xa -= 1
                xb += 1
            for x in range(max(0, xa), min(w, xb + 1)):
                for z in range(max(0, z_a), min(d, z_b + 1)):
                    parts[part][x, y, z] = True

    min_leg_voxels = max(12, int(round(40 * (VOXEL_SCALE ** 3))))
    if parts["leg_l"].sum() < min_leg_voxels:
        stamp_leg("leg_l", ll0, ll1)
    if parts["leg_r"].sum() < min_leg_voxels:
        stamp_leg("leg_r", lr0, lr1)

    # Chin, mouth, and lower face stay exclusively on the head. Shoulder-cap
    # copies must not put those voxels back onto the torso.
    chin = max(0, neck - 1)
    parts["head"][:, chin:, :] |= vol[:, chin:, :]
    for name in ("torso", "arm_l", "arm_r", "coat_back", "coat_left", "coat_right", "leg_l", "leg_r"):
        parts[name][:, chin:, :] = False

    # Neck plug under the chin so look-pitch cannot open the collar ring.
    plug_y = max(0, chin - 1)
    for x in range(w):
        for z in range(d):
            if abs(x - cx) <= vox_f(1.2) and abs(z - cz) <= vox_f(1.2):
                parts["head"][x, plug_y, z] = True

    # Shoulder caps stay with the torso so arm swing does not tear a hole.
    for y in range(shoulder - 1, min(H, chin)):
        for x in range(w):
            for z in range(d):
                if not vol[x, y, z]:
                    continue
                if abs(x - cx) <= vox_f(4.5):
                    parts["torso"][x, y, z] = True
                    parts["arm_l"][x, y, z] = False
                    parts["arm_r"][x, y, z] = False

    return parts, {"cx": cx, "cz": cz, "leg_l": (ll0, ll1), "leg_r": (lr0, lr1), "z_leg": (z_leg0, z_leg1)}


def carve_katana(kmasks, body_cx, body_cz, canvas_w, canvas_d):
    """Carve the diagonal katana from its own side/back masks."""
    back = kmasks["back"]
    left = kmasks["left"]
    right = kmasks.get("right")
    pts = []
    for y in range(H):
        xs = np.where(back[y])[0]
        zs = np.where(left[y])[0]
        if right is not None and len(zs) == 0:
            zs = np.where(right[y])[0]
        if len(xs) == 0 and len(zs) == 0:
            continue
        x = float(np.median(xs)) if len(xs) else body_cx
        z = float(np.median(zs)) if len(zs) else body_cz - vox_f(3.0)
        pts.append((x, float(y), z))
    vol = np.zeros((canvas_w, H, canvas_d), dtype=bool)
    if len(pts) < 4:
        return vol, pts
    pts = np.array(pts, dtype=np.float64)
    order = np.argsort(pts[:, 1])
    pts = pts[order]
    # Smooth the centerline so a noisy row cannot kink the saya.
    if len(pts) >= 5:
        kernel = np.array([0.15, 0.2, 0.3, 0.2, 0.15])
        for axis in (0, 2):
            pts[:, axis] = np.convolve(pts[:, axis], kernel, mode="same")
            pts[0, axis] = pts[1, axis]
            pts[-1, axis] = pts[-2, axis]
    y_top = float(pts[:, 1].max())
    y_bot = float(pts[:, 1].min())
    tsuba_y = y_bot + 0.78 * (y_top - y_bot)
    for i in range(len(pts) - 1):
        a = pts[i]
        b = pts[i + 1]
        steps = max(2, int(np.linalg.norm(b - a) * 3))
        for s in range(steps + 1):
            t = s / float(steps)
            p = a + (b - a) * t
            y = p[1]
            radius = 1
            x0 = int(round(p[0]))
            yy0 = int(round(p[1]))
            z0 = int(round(p[2]))
            for x in range(max(0, x0 - radius), min(canvas_w, x0 + radius + 1)):
                for yy in range(max(0, yy0 - radius), min(H, yy0 + radius + 1)):
                    for z in range(max(0, z0 - radius), min(canvas_d, z0 + radius + 1)):
                        if max(abs(x - x0), abs(yy - yy0), abs(z - z0)) <= radius:
                            vol[x, yy, z] = True
    idx = int(np.argmin(np.abs(pts[:, 1] - tsuba_y)))
    p = pts[idx]
    tsuba_r = max(1.35, vox_f(2.35))
    for x in range(canvas_w):
        for yy in range(H):
            for z in range(canvas_d):
                dx = x - p[0]
                dz = z - p[2]
                if dx * dx + dz * dz <= tsuba_r ** 2 and abs(yy - p[1]) <= 0.7:
                    vol[x, yy, z] = True
    return vol, pts


def fallback_color(part, nx, ny, nz, y, marks):
    if part == "head":
        if y >= marks["neck"] + vox_i(6):
            return (22, 23, 28)
        return (214, 196, 178)
    if part.startswith("leg"):
        if y <= marks["boot"]:
            return (16, 17, 20) if ny >= 0 else (12, 13, 16)
        return (20, 21, 26)
    if part == "katana":
        return (28, 26, 24)
    if ny < 0:
        return (12, 13, 16)
    return (24, 25, 30)


def sample_oriented(view_name, canvas_x, canvas_y, aligned, geom):
    """Map a canvas column back onto the unflipped high-res crop."""
    info = geom["place"][view_name]
    src = canvas_x - info["shift"]
    if src < -1 or src > info["src_w"]:
        return None
    src = int(np.clip(src, 0, info["src_w"] - 1))
    u_flip = (src + 0.5) / float(info["src_w"])
    u = 1.0 - u_flip if info["flip"] else u_flip
    v = (canvas_y + 0.5) / float(H)
    return sample_highres(aligned[view_name]["view"], u, v)


def project_color(part, x, y, z, nx, ny, nz, aligned, marks, geom):
    """Sample the turnaround view that faces this outward voxel face."""
    fallback = fallback_color(part, nx, ny, nz, y, marks)
    sample = None
    if nz > 0:
        sample = sample_oriented("front", x, y, aligned, geom)
    elif nz < 0:
        sample = sample_oriented("back", x, y, aligned, geom)
    elif nx < 0:
        sample = sample_oriented("left", z, y, aligned, geom)
    elif nx > 0:
        sample = sample_oriented("right", z, y, aligned, geom)
    elif ny > 0:
        top = geom.get("top")
        if top is not None and part != "katana":
            crop, mask = top
            ch, cw = mask.shape
            # Top crop bounds map onto the carved footprint. Image bottom is front (+Z).
            x0, x1, z0, z1 = geom["foot"]
            u = 1.0 - (x - x0 + 0.5) / float(max(1, x1 - x0 + 1))
            # Top crop: image bottom is the character front (+Z).
            v_img = (z - z0 + 0.5) / float(max(1, z1 - z0 + 1))
            px = int(np.clip(round(u * (cw - 1)), 0, cw - 1))
            py = int(np.clip(round(v_img * (ch - 1)), 0, ch - 1))
            if mask[py, px]:
                sample = tuple(int(c) for c in crop[py, px])
        if sample is None or (isinstance(sample, tuple) and sum(sample) > 280):
            sample = (24, 25, 30) if y >= marks["neck"] else sample_oriented("front", x, y, aligned, geom)
        elif y >= marks["neck"] + vox_i(2):
            # Overhead hair stays charcoal even if the top crop misses a spike.
            if sample is None or sum(sample) > 220:
                sample = (24, 25, 30)
    else:
        sample = (14, 15, 18)
        if y <= marks["boot"]:
            sample = (28, 29, 33)
    color = clean_sample(sample, fallback)
    color = reject_edge_bleed(part, color, fallback, y, marks, nz)
    if part == "katana":
        y0, y1 = geom.get("katana_span", (max(1, int(H * 0.25)), max(2, int(H * 0.91))))
        tsuba = y0 + 0.78 * (y1 - y0)
        wrap_mod = max(2, vox_i(3))
        if y >= tsuba + vox_f(1.2):
            # White wrap diamonds follow the diagonal hilt, not horizontal rows.
            if int(round(x + y)) % wrap_mod == 0 and nz != 0:
                return (214, 218, 224)
            return (26, 26, 30)
        if y >= tsuba - vox_f(1.6):
            return (196, 158, 68)
        if y <= y0 + 0.22 * (y1 - y0) and sample is not None and is_gold_color(sample):
            return (120, 86, 48)
        return (20, 20, 24)
    # Keep the anime face readable: pale skin stays warm, never studio gray.
    face_hi = marks["neck"] + vox_i(8)
    if part == "head" and nz > 0 and marks["neck"] - 1 <= y <= face_hi:
        if is_skin_color(color) or color[0] > 140:
            return color
    return color


def reject_edge_bleed(part, color, fallback, y, marks, nz):
    """Drop studio-gray silhouette samples that leaked onto dark cloth or hair."""
    r, g, b = [int(v) for v in color]
    luma = (r + g + b) / 3.0
    sat = max(r, g, b) - min(r, g, b)
    face_hi = marks["neck"] + vox_i(8)
    if part == "head" and nz > 0 and marks["neck"] - 1 <= y <= face_hi:
        if is_skin_color(color) or (r > 140 and r > b + 8):
            return color
    if is_gold_color(color) or is_skin_color(color):
        return color
    # Silver studs and the buckle stay, but a pale gray edge does not.
    if part in ("coat", "leg_l", "leg_r") and sat <= 36 and luma >= 120:
        return fallback
    if is_silver_color(color) and 168 <= luma <= 220 and sat <= 28 and part in ("torso", "arm", "katana"):
        return color
    if part == "head" and luma > 78 and sat <= 34:
        return (22, 23, 28)
    if part != "katana" and sat <= 30 and luma >= 108:
        return fallback
    return color


def is_background_like(rgb):
    r, g, b = [int(v) for v in rgb]
    luma = (r + g + b) / 3.0
    sat = max(r, g, b) - min(r, g, b)
    return luma >= 160 and sat <= 22


def extract_mesh(part_vol, part, origin, atlas, aligned, marks, geom, vox):
    occupied = {tuple(p) for p in np.argwhere(part_vol)}
    verts, norms, uvs, faces = [], [], [], []
    ox, oy, oz = origin
    for x, y, z in occupied:
        for (nx, ny, nz), corners in FACES:
            if (x + nx, y + ny, z + nz) in occupied:
                continue
            color = project_color(part, x, y, z, nx, ny, nz, aligned, marks, geom)
            # Katana gold / wrap accents from the back and side views.
            if part == "katana":
                if is_gold_color(color):
                    color = (194, 162, 74) if color[0] < 210 else color
                elif is_silver_color(color):
                    color = (214, 218, 224)
            idx = atlas.add(color)
            uv = atlas.uv(idx)
            base = len(verts) + 1
            for cx, cy, cz in corners:
                verts.append(((x + cx - ox) * vox, (y + cy - oy) * vox, (z + cz - oz) * vox))
                norms.append((float(nx), float(ny), float(nz)))
                uvs.append(uv)
            faces.append((base, base + 1, base + 2))
            faces.append((base, base + 2, base + 3))
    return verts, norms, uvs, faces


def rot_matrix(rx, ry, rz):
    ax, ay, az = [math.radians(a) for a in (rx, ry, rz)]
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    rxm = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    rym = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rzm = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return rzm @ rym @ rxm


def assembled_y_extents(meshes, assembly):
    ymin, ymax = 1e9, -1e9
    for name, (verts, _n, _uv, _f) in meshes.items():
        xf = assembly[name]
        r = rot_matrix(*xf["rot"])
        p = np.array(xf["pos"], dtype=np.float64)
        v = np.array(verts, dtype=np.float64) @ r.T + p
        ymin = min(ymin, float(v[:, 1].min()))
        ymax = max(ymax, float(v[:, 1].max()))
    return ymin, ymax


def build_all():
    views, extras = extract_aligned_views(H)
    aligned = view_masks_voxel(views, H)

    body = {}
    katana_m = {}
    colors = {}
    saya_frac = saya_length_fraction(views["back"])
    print(f"saya length fraction={saya_frac:.3f}")
    for name in ("front", "left", "back", "right"):
        view = views[name]
        body_hi, kat_hi = katana_masks_highres(view, saya_frac)
        # Match voxel orientation: Y up, and flip X/Z the same way as the aligned views.
        body_hi = np.flipud(body_hi)
        kat_hi = np.flipud(kat_hi)
        if name in ("front", "left"):
            body_hi = np.fliplr(body_hi)
            kat_hi = np.fliplr(kat_hi)
        h, w = aligned[name]["mask"].shape
        bmask = downsample_mask(body_hi, h, w)
        kmask = downsample_mask(kat_hi, h, w) & aligned[name]["mask"]
        bmask = bmask & aligned[name]["mask"]
        # If downsampling dropped a thin hilt pixel, keep the body inside the stripped mask.
        if bmask.sum() < 0.85 * aligned[name]["mask"].sum():
            bmask = aligned[name]["mask"] & ~kmask
        body[name] = bmask
        katana_m[name] = kmask
        colors[name] = aligned[name]["rgb"]
        print(f"{name}: body={int(bmask.sum())} katana={int(kmask.sum())} raw={int(aligned[name]['mask'].sum())}")

    # Front/back share X. Left/right share Z.
    f_m, f_c, b_m, b_c, shift_f, shift_b, width_x = align_pair(
        body["front"], colors["front"], body["back"], colors["back"]
    )
    l_m, l_c, r_m, r_c, shift_l, shift_r, width_z = align_pair(
        body["left"], colors["left"], body["right"], colors["right"]
    )
    # Front is the gameplay silhouette, so XY follows the front body mask.
    # Back fills only rows the front lost, which keeps hair spikes, coat flare,
    # and the leg gap instead of letting the intersection shave them off.
    xy = f_m.copy()
    for y in range(H):
        if not xy[y].any() and b_m[y].any():
            xy[y] = b_m[y]
    hair_from = int(H * 0.74)
    xy = close_inside(xy, iterations=1)
    xy = fill_inside(xy)
    # Restore the front outline after cleanup so spikes and the coat hem stay exact.
    xy |= f_m
    xy[hair_from:] = f_m[hair_from:]
    xy[0] = f_m[0] | b_m[0]
    xy[H - 1] = f_m[H - 1] | b_m[H - 1]

    # Left view is the depth authority. Right fills rows the left view lost.
    zy = l_m.copy()
    for y in range(H):
        if not zy[y].any() and r_m[y].any():
            zy[y] = r_m[y]
    zy = close_inside(zy, iterations=1)
    zy |= l_m
    zy[0] = l_m[0] | r_m[0]
    zy[H - 1] = l_m[H - 1] | r_m[H - 1]

    vol = largest_volume(carve_hull(xy, zy))
    print(f"hull voxels={int(vol.sum())} canvas={vol.shape}")

    marks = landmarks_from_front(xy)
    print("landmarks", {k: marks[k] for k in ("neck", "shoulder", "hip", "hem", "boot")})

    parts, geom = split_parts(vol, xy, zy, marks)
    geom["width"] = vol.shape[0]
    geom["depth"] = vol.shape[2]
    occ = np.argwhere(vol)
    geom["foot"] = (int(occ[:, 0].min()), int(occ[:, 0].max()), int(occ[:, 2].min()), int(occ[:, 2].max()))
    geom["top"] = extras.get("top")
    geom["bottom"] = extras.get("bottom")
    geom["place"] = {
        "front": {"shift": shift_f, "src_w": body["front"].shape[1], "flip": True},
        "back": {"shift": shift_b, "src_w": body["back"].shape[1], "flip": False},
        "left": {"shift": shift_l, "src_w": body["left"].shape[1], "flip": True},
        "right": {"shift": shift_r, "src_w": body["right"].shape[1], "flip": False},
    }

    # Katana masks use the same body shifts so the hilt stays off the spine.
    kf, _ = apply_shift(katana_m["front"], None, width_x, shift_f)
    kb, _ = apply_shift(katana_m["back"], None, width_x, shift_b)
    kl, _ = apply_shift(katana_m["left"], None, width_z, shift_l)
    kr, _ = apply_shift(katana_m["right"], None, width_z, shift_r)
    geom["katana_masks"] = {"front": kf, "back": kb, "left": kl, "right": kr}
    # Front view places the hilt on the character's left. The back panel of this
    # turnaround is mirrored, so the front mask is the X authority.
    # Carve the weapon as the visual hull of those katana silhouettes.
    katana_vol = np.zeros((vol.shape[0], H, vol.shape[2]), dtype=bool)
    last_zs = None
    last_xs = None
    kpts = []
    # Walk from the hilt downward so a short side mask can still carry the tip.
    z_limit = int(round(geom["cz"] + vox_i(1)))
    for y in range(H - 1, -1, -1):
        xs = np.where(kf[y])[0]
        zs = np.where(kl[y])[0]
        zs = zs[zs <= z_limit]
        if len(zs) == 0 and last_zs is not None and len(xs):
            zs = last_zs
        if len(xs) == 0 and last_xs is not None and len(zs):
            xs = last_xs
        if len(xs) == 0 or len(zs) == 0:
            continue
        katana_vol[np.ix_(xs, [y], zs)] = True
        last_zs = zs
        last_xs = xs
        kpts.append((float(np.median(xs)), float(y), float(np.median(zs))))
    kpts = np.array(kpts, dtype=np.float64) if kpts else []
    # Gold guard: widen the hull for two rows just under the hilt.
    if isinstance(kpts, np.ndarray) and len(kpts):
        y0 = float(kpts[:, 1].min())
        y1 = float(kpts[:, 1].max())
        tsuba_y = int(round(y0 + 0.78 * (y1 - y0)))
        for y in range(max(0, tsuba_y - 1), min(H, tsuba_y + 2)):
            xs = np.where(katana_vol[:, y, :].any(axis=1))[0]
            zs = np.where(katana_vol[:, y, :].any(axis=0))[0]
            if len(xs) == 0 or len(zs) == 0:
                continue
            pad = vox_i(1)
            x0, x1 = max(0, xs.min() - pad), min(vol.shape[0] - 1, xs.max() + pad)
            z0, z1 = max(0, zs.min() - pad), min(vol.shape[2] - 1, zs.max() + pad)
            katana_vol[x0 : x1 + 1, y, z0 : z1 + 1] = True
    if katana_vol.any():
        kys = np.where(katana_vol)[1]
        geom["katana_span"] = (int(kys.min()), int(kys.max()))
    print(f"katana voxels={int(katana_vol.sum())} samples={len(kpts)}")
    if isinstance(kpts, np.ndarray) and len(kpts):
        print(
            "katana span",
            f"y {kpts[:,1].min():.1f}-{kpts[:,1].max():.1f}",
            f"x {kpts[:,0].min():.1f}-{kpts[:,0].max():.1f}",
            f"z {kpts[:,2].min():.1f}-{kpts[:,2].max():.1f}",
        )

    # Pivot origins in voxel space. Parts are authored around these joints.
    cx, cz = geom["cx"], geom["cz"]
    neck = marks["neck"]
    shoulder = marks["shoulder"]
    hip = marks["hip"]
    # Shoulder X from arm voxels.
    arm_l_xs = np.where(parts["arm_l"])[0]
    arm_r_xs = np.where(parts["arm_r"])[0]
    shoulder_x_l = float(np.median(arm_l_xs)) if len(arm_l_xs) else cx - 6
    shoulder_x_r = float(np.median(arm_r_xs)) if len(arm_r_xs) else cx + 6
    leg_l_xs = np.where(parts["leg_l"])[0]
    leg_r_xs = np.where(parts["leg_r"])[0]
    hip_x_l = float(np.median(leg_l_xs)) if len(leg_l_xs) else cx - 3
    hip_x_r = float(np.median(leg_r_xs)) if len(leg_r_xs) else cx + 3

    origins = {
        "PlayerHead": (cx, float(max(0, neck - 1)), cz),
        "PlayerTorso": (cx, float(hip), cz),
        "PlayerCoatBack": (cx, float(hip), cz),
        "PlayerCoatLeft": (cx, float(hip), cz),
        "PlayerCoatRight": (cx, float(hip), cz),
        "PlayerArmLeft": (shoulder_x_l, float(shoulder), cz),
        "PlayerArmRight": (shoulder_x_r, float(shoulder), cz),
        "PlayerLegLeft": (hip_x_l, float(hip), cz),
        "PlayerLegRight": (hip_x_r, float(hip), cz),
        "PlayerKatana": (cx, float(hip), cz),
    }
    volumes = {
        "PlayerHead": parts["head"],
        "PlayerTorso": parts["torso"],
        "PlayerCoatBack": parts["coat_back"],
        "PlayerCoatLeft": parts["coat_left"],
        "PlayerCoatRight": parts["coat_right"],
        "PlayerArmLeft": parts["arm_l"],
        "PlayerArmRight": parts["arm_r"],
        "PlayerLegLeft": parts["leg_l"],
        "PlayerLegRight": parts["leg_r"],
        "PlayerKatana": katana_vol,
    }
    part_ids = {
        "PlayerHead": "head",
        "PlayerTorso": "torso",
        "PlayerCoatBack": "coat",
        "PlayerCoatLeft": "coat",
        "PlayerCoatRight": "coat",
        "PlayerArmLeft": "arm",
        "PlayerArmRight": "arm",
        "PlayerLegLeft": "leg_l",
        "PlayerLegRight": "leg_r",
        "PlayerKatana": "katana",
    }

    # Temporary voxel size; uniform fit happens after assembly extents are known.
    vox = 1.0
    atlas = PaletteAtlas()
    raw = {}
    for name, volume in volumes.items():
        if volume.sum() == 0:
            raise RuntimeError(f"{name} carved empty")
        mesh = extract_mesh(volume, part_ids[name], origins[name], atlas, aligned, marks, geom, vox)
        raw[name] = mesh
        print(f"{name}: voxels={int(volume.sum())} tris={len(mesh[3])}")

    # Assembly in unscaled voxel units: pivot world = origin - hip_origin, Y relative.
    # Head pivot at neck, arms at shoulders, legs/torso/coat/katana at hip/waist.
    base_assembly = {
        "PlayerTorso": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0)},
        "PlayerHead": {"pos": (0.0, float(max(0, neck - 1) - hip), 0.0), "rot": (0.0, 0.0, 0.0)},
        "PlayerCoatBack": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0)},
        "PlayerCoatLeft": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0)},
        "PlayerCoatRight": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0)},
        "PlayerArmLeft": {"pos": (shoulder_x_l - cx, float(shoulder - hip), 0.0), "rot": (0.0, 0.0, 6.0)},
        "PlayerArmRight": {"pos": (shoulder_x_r - cx, float(shoulder - hip), 0.0), "rot": (0.0, 0.0, -6.0)},
        "PlayerLegLeft": {"pos": (hip_x_l - cx, 0.0, 0.0), "rot": (0.0, 0.0, 0.0)},
        "PlayerLegRight": {"pos": (hip_x_r - cx, 0.0, 0.0), "rot": (0.0, 0.0, 0.0)},
        "PlayerKatana": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0)},
    }

    ymin, ymax = assembled_y_extents(raw, base_assembly)
    local_height = ymax - ymin
    # After player scale 0.8, world height must be 1.84, so local height = 1.84 / 0.8 = 2.3
    target_local = TARGET_WORLD_HEIGHT / PLAYER_WORLD_SCALE
    scale = target_local / local_height
    print(f"fit: local {local_height:.4f} -> scale {scale:.6f} target local {target_local:.4f}")

    meshes = {}
    for name, (verts, norms, uvs, faces) in raw.items():
        meshes[name] = ([(x * scale, y * scale, z * scale) for x, y, z in verts], norms, uvs, faces)

    global ASSEMBLY, FIT_SCALE
    FIT_SCALE = 1.0
    ASSEMBLY = {}
    for name, xf in base_assembly.items():
        px, py, pz = xf["pos"]
        ASSEMBLY[name] = {"pos": (px * scale, py * scale, pz * scale), "rot": xf["rot"]}

    ymin, ymax = assembled_y_extents(meshes, ASSEMBLY)
    print(f"fitted local height {ymax - ymin:.4f} world {(ymax - ymin) * PLAYER_WORLD_SCALE:.4f}")
    print("assembly", {k: ASSEMBLY[k]["pos"] for k in ASSEMBLY})

    atlas.save(SKIN_PATH)

    os.makedirs(OUT_DIR, exist_ok=True)
    for name, (verts, norms, uvs, faces) in meshes.items():
        path = os.path.join(OUT_DIR, name + ".obj")
        write_obj(path, name, verts, norms, uvs, faces)

    # Persist pivots for PlayerVisual / verifiers.
    pivot_path = os.path.join(ROOT, "tools", "player_fit.json")
    import json

    payload = {
        "fit_scale": 1.0,
        "hip_y": 0.0,
        "waist_y": 0.0,
        "neck_y": float((max(0, neck - 1) - hip) * scale),
        "shoulder_y": float((shoulder - hip) * scale),
        "shoulder_x": float(abs(shoulder_x_r - cx) * scale),
        "left_shoulder_x": float(abs(shoulder_x_l - cx) * scale),
        "right_shoulder_x": float(abs(shoulder_x_r - cx) * scale),
        "hip_x": float(abs(hip_x_r - cx) * scale),
        "left_hip_x": float(abs(hip_x_l - cx) * scale),
        "right_hip_x": float(abs(hip_x_r - cx) * scale),
        "eye_above_neck": float(max(vox_f(2.0), (marks["neck"] + vox_i(5) - neck)) * scale),
        "vox": scale,
        "voxel_height": int(H),
        "landmarks": {k: int(marks[k]) for k in ("neck", "shoulder", "hip", "hem", "boot")},
    }
    # eye sits on the face, a few voxels above the neck pivot
    face_y = neck + vox_i(4)
    payload["eye_above_neck"] = float((face_y - max(0, neck - 1)) * scale)
    with open(pivot_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print("wrote", pivot_path, payload)
    return meshes, payload


def assemble(meshes):
    tris = []
    for name, (verts, norms, uvs, faces) in meshes.items():
        xf = ASSEMBLY[name]
        r = rot_matrix(*xf["rot"])
        p = np.array(xf["pos"], dtype=np.float64)
        v = np.array(verts, dtype=np.float64) @ r.T + p
        n = np.array(norms, dtype=np.float64) @ r.T
        vt = np.array(uvs, dtype=np.float64)
        for a, b, c in faces:
            tris.append((v[a - 1], v[b - 1], v[c - 1], n[a - 1], vt[a - 1], vt[b - 1], vt[c - 1]))
    return tris


def render_ortho(tris, skin, axis, out_path, size=(420, 640), flip_x=False):
    """Orthographic view. axis is 'front','back','left','right','top','bottom'."""
    w, h = size
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (229, 230, 232)
    zbuf = np.full((h, w), 1e9, dtype=np.float64)
    skin_px = np.array(skin, dtype=np.uint8)

    pts = np.array([v for tri in tris for v in tri[:3]], dtype=np.float64)
    mins = pts.min(axis=0)
    maxs = pts.max(axis=0)
    center = 0.5 * (mins + maxs)

    def project(p):
        x, y, z = p - center
        if axis == "front":
            sx, sy, depth = -x, y, -z
        elif axis == "back":
            sx, sy, depth = x, y, z
        elif axis == "left":
            sx, sy, depth = -z, y, x
        elif axis == "right":
            sx, sy, depth = z, y, -x
        elif axis == "top":
            sx, sy, depth = -x, -z, -y
        else:
            sx, sy, depth = -x, z, y
        return sx, sy, depth

    proj = [project(p) for p in pts]
    xs = [p[0] for p in proj]
    ys = [p[1] for p in proj]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-3)
    scale = 0.86 * min(w, h) / span

    def to_screen(p):
        sx, sy, depth = project(p)
        px = (sx * scale) + w * 0.5
        py = h * 0.5 - sy * scale
        return px, py, depth

    light = {
        "front": np.array([0.25, 0.55, 0.80]),
        "back": np.array([-0.2, 0.55, -0.8]),
        "left": np.array([-0.8, 0.5, 0.25]),
        "right": np.array([0.8, 0.5, 0.25]),
        "top": np.array([0.2, 0.9, 0.3]),
        "bottom": np.array([0.2, -0.9, 0.3]),
    }[axis]
    light = light / np.linalg.norm(light)

    for v0, v1, v2, n, uv0, uv1, uv2 in tris:
        p0, p1, p2 = to_screen(v0), to_screen(v1), to_screen(v2)
        xs_ = [p0[0], p1[0], p2[0]]
        ys_ = [p0[1], p1[1], p2[1]]
        minx = max(0, int(math.floor(min(xs_))))
        maxx = min(w - 1, int(math.ceil(max(xs_))))
        miny = max(0, int(math.floor(min(ys_))))
        maxy = min(h - 1, int(math.ceil(max(ys_))))
        if minx > maxx or miny > maxy:
            continue
        area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1])
        if abs(area) < 1e-8:
            continue
        shade = 0.82 + 0.18 * max(0.0, float(np.dot(n, light)))
        for y in range(miny, maxy + 1):
            for x in range(minx, maxx + 1):
                w0 = (p1[0] - x) * (p2[1] - y) - (p2[0] - x) * (p1[1] - y)
                w1 = (p2[0] - x) * (p0[1] - y) - (p0[0] - x) * (p2[1] - y)
                w2 = (p0[0] - x) * (p1[1] - y) - (p1[0] - x) * (p0[1] - y)
                if area < 0:
                    w0, w1, w2, a = -w0, -w1, -w2, -area
                else:
                    a = area
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                b0, b1, b2 = w0 / a, w1 / a, w2 / a
                z = b0 * p0[2] + b1 * p1[2] + b2 * p2[2]
                if z >= zbuf[y, x]:
                    continue
                u = b0 * uv0[0] + b1 * uv1[0] + b2 * uv2[0]
                v = b0 * uv0[1] + b1 * uv1[1] + b2 * uv2[1]
                tx = int(min(127, max(0, math.floor(u * 128.0))))
                ty = int(min(127, max(0, math.floor((1.0 - v) * 128.0))))
                col = skin_px[ty, tx]
                if col[3] < 16:
                    continue
                zbuf[y, x] = z
                img[y, x, 0] = min(255, int(col[0] * shade))
                img[y, x, 1] = min(255, int(col[1] * shade))
                img[y, x, 2] = min(255, int(col[2] * shade))
    Image.fromarray(img, "RGB").save(out_path)
    print("wrote", out_path)
    return img


def render_iso(tris, skin, out_path, size=(520, 680)):
    w, h = size
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (229, 230, 232)
    zbuf = np.full((h, w), 1e9, dtype=np.float64)
    skin_px = np.array(skin, dtype=np.uint8)
    pts = np.array([v for tri in tris for v in tri[:3]], dtype=np.float64)
    center = 0.5 * (pts.min(axis=0) + pts.max(axis=0))
    # 3/4 back view, matching turnaround panel 7.
    yaw = math.radians(325)
    pitch = math.radians(18)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    def project(p):
        x, y, z = p - center
        xz = x * cy + z * sy
        zz = -x * sy + z * cy
        yy = y * cp - zz * sp
        depth = y * sp + zz * cp
        return xz, yy, depth

    proj = [project(p) for p in pts]
    span = max(max(p[0] for p in proj) - min(p[0] for p in proj), max(p[1] for p in proj) - min(p[1] for p in proj), 1e-3)
    scale = 0.84 * min(w, h) / span

    def to_screen(p):
        sx, sy_, depth = project(p)
        return sx * scale + w * 0.5, h * 0.52 - sy_ * scale, depth

    light = np.array([-0.35, 0.75, -0.45])
    light /= np.linalg.norm(light)
    for v0, v1, v2, n, uv0, uv1, uv2 in tris:
        p0, p1, p2 = to_screen(v0), to_screen(v1), to_screen(v2)
        xs_ = [p0[0], p1[0], p2[0]]
        ys_ = [p0[1], p1[1], p2[1]]
        minx = max(0, int(math.floor(min(xs_))))
        maxx = min(w - 1, int(math.ceil(max(xs_))))
        miny = max(0, int(math.floor(min(ys_))))
        maxy = min(h - 1, int(math.ceil(max(ys_))))
        if minx > maxx or miny > maxy:
            continue
        area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1])
        if abs(area) < 1e-8:
            continue
        shade = 0.80 + 0.20 * max(0.0, float(np.dot(n, light)))
        for y in range(miny, maxy + 1):
            for x in range(minx, maxx + 1):
                w0 = (p1[0] - x) * (p2[1] - y) - (p2[0] - x) * (p1[1] - y)
                w1 = (p2[0] - x) * (p0[1] - y) - (p0[0] - x) * (p2[1] - y)
                w2 = (p0[0] - x) * (p1[1] - y) - (p1[0] - x) * (p0[1] - y)
                if area < 0:
                    w0, w1, w2, a = -w0, -w1, -w2, -area
                else:
                    a = area
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                b0, b1, b2 = w0 / a, w1 / a, w2 / a
                z = b0 * p0[2] + b1 * p1[2] + b2 * p2[2]
                if z >= zbuf[y, x]:
                    continue
                u = b0 * uv0[0] + b1 * uv1[0] + b2 * uv2[0]
                vv = b0 * uv0[1] + b1 * uv1[1] + b2 * uv2[1]
                tx = int(min(127, max(0, math.floor(u * 128.0))))
                ty = int(min(127, max(0, math.floor((1.0 - vv) * 128.0))))
                col = skin_px[ty, tx]
                if col[3] < 16:
                    continue
                zbuf[y, x] = z
                img[y, x, 0] = min(255, int(col[0] * shade))
                img[y, x, 1] = min(255, int(col[1] * shade))
                img[y, x, 2] = min(255, int(col[2] * shade))
    Image.fromarray(img, "RGB").save(out_path)
    print("wrote", out_path)
    return img


def render_previews(meshes):
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    skin = Image.open(SKIN_PATH).convert("RGBA")
    tris = assemble(meshes)
    panels = {}
    for axis in ("front", "left", "back", "right"):
        panels[axis] = render_ortho(tris, skin, axis, os.path.join(PREVIEW_DIR, f"{axis}.png"))
    panels["top"] = render_ortho(tris, skin, "top", os.path.join(PREVIEW_DIR, "top.png"), size=(420, 420))
    panels["bottom"] = render_ortho(tris, skin, "bottom", os.path.join(PREVIEW_DIR, "bottom.png"), size=(420, 420))
    panels["iso"] = render_iso(tris, skin, os.path.join(PREVIEW_DIR, "iso.png"))

    # 7-view sheet
    sheet = Image.new("RGB", (420 * 4 + 30, 640 + 420 + 40), (236, 237, 239))
    draw = ImageDraw.Draw(sheet)
    labels = [("front", 10, 24), ("left", 440, 24), ("back", 870, 24), ("right", 1300, 24)]
    for name, x, y in labels:
        sheet.paste(Image.fromarray(panels[name]), (x, y))
        draw.text((x, 4), name.upper(), fill=(20, 20, 20))
    sheet.paste(Image.fromarray(panels["top"]), (10, 680))
    sheet.paste(Image.fromarray(panels["bottom"]), (440, 680))
    sheet.paste(Image.fromarray(panels["iso"]).resize((420, 420)), (870, 680))
    draw.text((10, 660), "TOP", fill=(20, 20, 20))
    draw.text((440, 660), "BOTTOM", fill=(20, 20, 20))
    draw.text((870, 660), "3/4 BACK", fill=(20, 20, 20))
    sheet_path = os.path.join(PREVIEW_DIR, "assembled_7view.png")
    sheet.save(sheet_path)
    print("wrote", sheet_path)

    # Side-by-side against the approved turnaround, with each view cropped
    # to the figure so proportions can be compared at the same height.
    def crop_figure(arr, bg, tol=18):
        fg = np.any(np.abs(arr.astype(np.int16) - np.array(bg, dtype=np.int16)) > tol, axis=2)
        ys, xs = np.where(fg)
        if len(xs) == 0:
            return Image.fromarray(arr)
        pad = 6
        y0, y1 = max(0, ys.min() - pad), min(arr.shape[0], ys.max() + pad + 1)
        x0, x1 = max(0, xs.min() - pad), min(arr.shape[1], xs.max() + pad + 1)
        return Image.fromarray(arr[y0:y1, x0:x1])

    ref4 = Image.open(os.path.join(ROOT, "tools", "refs", "swordsman_ref_turnaround_4views.png")).convert("RGB")
    ref7 = Image.open(os.path.join(ROOT, "tools", "refs", "swordsman_ref_turnaround_top_bottom.png")).convert("RGB")
    ref4.thumbnail((980, 560))
    ref7.thumbnail((980, 560))
    order = ("front", "left", "back", "right", "top", "bottom", "iso")
    crops = [crop_figure(panels[name], (229, 230, 232)) for name in order]
    target_h = 280
    scaled = []
    for im in crops:
        scale = target_h / float(im.size[1])
        scaled.append(im.resize((max(1, int(im.size[0] * scale)), target_h), Image.Resampling.NEAREST))
    row_w = sum(im.size[0] for im in scaled[:4]) + 50
    canvas_w = max(1000, row_w + 20)
    ours_h = target_h * 2 + 70
    canvas = Image.new("RGB", (canvas_w, ref4.size[1] + ref7.size[1] + ours_h + 70), (245, 245, 246))
    canvas.paste(ref4, (10, 24))
    canvas.paste(ref7, (10, 48 + ref4.size[1]))
    y_ours = 72 + ref4.size[1] + ref7.size[1]
    d = ImageDraw.Draw(canvas)
    d.text((10, 4), "APPROVED TURNAROUND", fill=(10, 10, 10))
    d.text((10, y_ours - 18), "RECONSTRUCTED 7-VIEW", fill=(10, 10, 10))
    x = 10
    for im, label in zip(scaled[:4], ("FRONT", "LEFT", "BACK", "RIGHT")):
        canvas.paste(im, (x, y_ours))
        d.text((x, y_ours + target_h + 2), label, fill=(20, 20, 20))
        x += im.size[0] + 12
    x = 10
    y2 = y_ours + target_h + 22
    for im, label in zip(scaled[4:], ("TOP", "BOTTOM", "3/4 BACK")):
        canvas.paste(im, (x, y2))
        d.text((x, y2 + target_h + 2), label, fill=(20, 20, 20))
        x += im.size[0] + 12
    canvas.save(COMPARE_PATH)
    print("wrote", COMPARE_PATH)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    meshes, _payload = build_all()
    if args.preview:
        render_previews(meshes)


if __name__ == "__main__":
    main()
