#!/usr/bin/env python3
"""Generate seamless 128x128 pixel-art Dirt, Stone, and Wood block textures.

Textures are authored on a 64x64 grid with a limited medieval palette, then
upscaled 2x with nearest-neighbor so each art pixel reads as a 2x2 cluster
on a 1x1x1 voxel. Drawing wraps on both axes so the tiles stay seamless.

Unity ignores this script because it lives outside Assets/.
"""
from __future__ import annotations

import os

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = os.path.join(ROOT, "My project (1)", "Assets", "Textures")
GRID = 64
OUT = 128


def wrap(v, n=GRID):
    return int(v) % n


def put(img, x, y, color):
    img[wrap(y), wrap(x)] = color


def get(img, x, y):
    return tuple(int(c) for c in img[wrap(y), wrap(x)])


def fill(img, color):
    img[:, :] = color


def hash2(x, y, salt):
    n = (int(x) * 374761393 + int(y) * 668265263 + int(salt) * 1274126177) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return (n ^ (n >> 16)) & 0xFFFFFFFF


def bayer(x, y):
    table = ((0, 2), (3, 1))
    return table[y & 1][x & 1]


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def wrapped_delta(a, b):
    d = abs(int(a) - int(b))
    return min(d, GRID - d)


def upscale(grid):
    return np.repeat(np.repeat(grid, 2, axis=0), 2, axis=1)


def save_png(grid, name):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name)
    rgba = np.zeros((OUT, OUT, 4), dtype=np.uint8)
    rgba[:, :, :3] = upscale(grid)
    rgba[:, :, 3] = 255
    Image.fromarray(rgba, "RGBA").save(path)
    print(f"wrote {path} unique={len(np.unique(rgba.reshape(-1, 4), axis=0))}")
    return path


# ---------------------------------------------------------------------------
# Dirt — packed clods, pebbles, roots, moss
# ---------------------------------------------------------------------------

DIRT = {
    "void": (36, 22, 14),
    "deep": (56, 34, 20),
    "shadow": (76, 46, 26),
    "soil": (102, 64, 36),
    "mid": (124, 80, 44),
    "warm": (146, 98, 54),
    "lit": (168, 118, 66),
    "peak": (186, 138, 80),
    "pebble_d": (84, 76, 68),
    "pebble": (116, 106, 94),
    "pebble_l": (150, 140, 126),
    "root": (60, 38, 24),
    "root_l": (90, 60, 36),
    "moss_d": (46, 60, 32),
    "moss": (66, 84, 42),
    "moss_l": (90, 110, 56),
}

# Raised clods sitting in packed soil: (cx, cy, rx, ry).
DIRT_CLODS = [
    (8, 7, 8, 6),
    (28, 5, 9, 6),
    (50, 9, 8, 6),
    (62, 18, 7, 5),
    (16, 22, 8, 6),
    (38, 20, 9, 6),
    (4, 36, 7, 6),
    (24, 38, 9, 6),
    (46, 36, 8, 6),
    (60, 42, 7, 5),
    (12, 52, 8, 6),
    (34, 54, 9, 6),
    (54, 56, 8, 5),
    (2, 14, 6, 5),
    (42, 62, 8, 5),
]


def generate_dirt():
    pal = DIRT
    img = np.zeros((GRID, GRID, 3), dtype=np.uint8)

    # Packed soil base: 4x4 clusters so the earth reads as dirt, not static.
    for y in range(0, GRID, 4):
        for x in range(0, GRID, 4):
            n = hash2(x, y, 3) % 100
            if n < 16:
                patch = pal["shadow"]
            elif n < 48:
                patch = pal["soil"]
            elif n < 78:
                patch = pal["mid"]
            else:
                patch = pal["warm"]
            for dy in range(4):
                for dx in range(4):
                    color = patch
                    if hash2(x + dx, y + dy, 23) % 5 == 0:
                        color = pal["soil"] if patch != pal["soil"] else pal["mid"]
                    put(img, x + dx, y + dy, color)

    height = np.zeros((GRID, GRID), dtype=np.float32)
    for cx, cy, rx, ry in DIRT_CLODS:
        for y in range(GRID):
            for x in range(GRID):
                dx = wrapped_delta(x, cx) / float(rx)
                dy = wrapped_delta(y, cy) / float(ry)
                # Nibble the ellipse so clods look hand-cut, not perfect ovals.
                jag = ((hash2(x, y, cx + cy) % 5) - 2) * 0.04
                d = dx * dx + dy * dy + jag
                if d < 1.0:
                    h = (1.0 - d) ** 1.15
                    if h > height[y, x]:
                        height[y, x] = h

    for y in range(GRID):
        for x in range(GRID):
            h = height[y, x]
            if h <= 0.04:
                continue
            hx = height[y, wrap(x + 1)] - height[y, wrap(x - 1)]
            hy = height[wrap(y + 1), x] - height[wrap(y - 1), x]
            shade = 0.42 + 0.50 * h - 0.35 * hx - 0.42 * hy
            shade = float(np.clip(shade, 0.0, 0.999))
            tones = [pal["shadow"], pal["soil"], pal["mid"], pal["warm"], pal["lit"], pal["peak"]]
            idx = shade * (len(tones) - 1)
            i0 = int(idx)
            i1 = min(i0 + 1, len(tones) - 1)
            frac = idx - i0
            img[y, x] = tones[i1] if frac > 0.42 + 0.10 * bayer(x, y) else tones[i0]
            # Crevice under the clod.
            if h < 0.22:
                img[y, x] = pal["deep"] if bayer(x, y) == 0 else pal["shadow"]

    pebbles = [
        (9, 11, 2),
        (27, 8, 1),
        (45, 12, 2),
        (58, 22, 1),
        (16, 24, 2),
        (34, 21, 1),
        (51, 27, 2),
        (4, 36, 1),
        (22, 35, 2),
        (39, 33, 1),
        (56, 38, 2),
        (12, 48, 1),
        (29, 50, 2),
        (46, 47, 1),
        (61, 54, 2),
        (7, 58, 1),
        (38, 59, 1),
        (19, 18, 1),
    ]
    for cx, cy, r in pebbles:
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy > r * r + (0 if r == 1 else 1):
                    continue
                if dy < 0 or (dy == 0 and dx <= 0):
                    color = pal["pebble_l"]
                elif dy > 0:
                    color = pal["pebble_d"]
                else:
                    color = pal["pebble"]
                put(img, cx + dx, cy + dy, color)
        put(img, cx, cy + r, pal["void"])

    roots = [
        [(5, 20), (6, 21), (7, 21), (8, 22), (9, 23), (10, 23)],
        [(28, 11), (29, 12), (29, 13), (30, 14), (31, 14), (32, 15)],
        [(47, 33), (48, 34), (49, 34), (50, 35), (51, 36), (52, 36)],
        [(15, 45), (16, 46), (17, 46), (18, 47), (19, 48), (20, 48)],
        [(57, 49), (58, 50), (59, 50), (60, 51), (61, 52), (62, 52), (63, 53), (0, 53)],
        [(21, 1), (22, 2), (23, 2), (24, 3), (25, 3)],
        [(41, 41), (42, 42), (43, 42), (44, 43)],
        [(2, 8), (3, 9), (4, 9), (5, 10)],
    ]
    for path in roots:
        for i, (x, y) in enumerate(path):
            put(img, x, y, pal["root"] if i % 2 == 0 else pal["root_l"])
            put(img, x, y + 1, pal["deep"])

    moss = [
        (11, 26),
        (12, 26),
        (12, 27),
        (26, 40),
        (27, 40),
        (27, 41),
        (44, 16),
        (45, 16),
        (8, 56),
        (9, 56),
        (9, 57),
        (52, 45),
        (53, 45),
        (33, 6),
        (18, 60),
        (19, 60),
        (60, 28),
        (1, 42),
        (37, 28),
        (38, 29),
        (24, 19),
        (49, 8),
        (14, 34),
    ]
    for i, (x, y) in enumerate(moss):
        put(img, x, y, pal["moss_l"] if i % 3 == 0 else pal["moss"])
        if i % 2 == 0:
            put(img, x + 1, y, pal["moss_d"])

    return img


# ---------------------------------------------------------------------------
# Stone — staggered ashlar courses, mortar, bevels, cracks
# ---------------------------------------------------------------------------

STONE = {
    "mortar_d": (40, 42, 46),
    "mortar": (56, 58, 62),
    "mortar_l": (72, 74, 78),
    "slate_d": (76, 80, 86),
    "slate": (96, 100, 106),
    "slate_m": (114, 118, 124),
    "slate_l": (134, 138, 144),
    "spec": (166, 170, 174),
    "cool_d": (68, 76, 84),
    "cool": (88, 96, 104),
    "cool_l": (122, 130, 138),
    "warm_d": (84, 80, 76),
    "warm": (106, 102, 96),
    "warm_l": (138, 132, 124),
    "crack": (34, 36, 40),
    "pit": (62, 64, 68),
}

# Mortar columns for each 16px course. Stones occupy the spans between cuts.
STONE_CUTS = [
    [0, 22, 43],
    [11, 32, 53],
    [5, 27, 48],
    [16, 38, 58],
]


def generate_stone():
    pal = STONE
    img = np.zeros((GRID, GRID, 3), dtype=np.uint8)
    fill(img, pal["mortar"])
    variants = [
        (pal["slate_d"], pal["slate"], pal["slate_m"], pal["slate_l"], pal["spec"]),
        (pal["cool_d"], pal["cool"], pal["slate"], pal["cool_l"], pal["spec"]),
        (pal["warm_d"], pal["warm"], pal["slate_m"], pal["warm_l"], pal["spec"]),
        (pal["slate_d"], pal["cool"], pal["slate_m"], pal["slate_l"], pal["spec"]),
    ]

    course_h = 16
    for row, cuts in enumerate(STONE_CUTS):
        y0 = row * course_h
        ordered = sorted(cuts)
        spans = []
        for i, start in enumerate(ordered):
            end = ordered[(i + 1) % len(ordered)]
            if end > start:
                xs = list(range(start + 1, end))
            else:
                xs = list(range(start + 1, GRID)) + list(range(0, end))
            spans.append(xs)

        for stone_i, xs in enumerate(spans):
            tones = variants[(row * 2 + stone_i) % 4]
            _paint_stone_span(img, xs, y0, course_h, tones, pal, row, stone_i)

        for x in ordered:
            for dy in range(course_h):
                put(img, x, y0 + dy, pal["mortar_d"] if dy == course_h - 1 else pal["mortar"])
        for x in range(GRID):
            put(img, x, y0, pal["mortar"])
            put(img, x, y0 + course_h - 1, pal["mortar_d"])

    pits = [
        (8, 6),
        (30, 4),
        (50, 8),
        (4, 20),
        (20, 23),
        (41, 19),
        (60, 22),
        (14, 36),
        (35, 39),
        (55, 35),
        (9, 52),
        (26, 55),
        (46, 50),
        (62, 54),
    ]
    mortar = {pal["mortar"], pal["mortar_d"], pal["mortar_l"]}
    for x, y in pits:
        if get(img, x, y) not in mortar:
            put(img, x, y, pal["pit"])

    cracks = [
        [(14, 3), (15, 4), (15, 5), (16, 6)],
        [(40, 18), (41, 19), (41, 20), (42, 21), (42, 22)],
        [(20, 34), (21, 35), (21, 36), (22, 37)],
        [(8, 49), (9, 50), (9, 51), (10, 52), (10, 53)],
        [(54, 7), (55, 8), (55, 9)],
        [(33, 52), (34, 53), (35, 53), (35, 54)],
    ]
    for path in cracks:
        for x, y in path:
            if get(img, x, y) not in mortar:
                put(img, x, y, pal["crack"])

    return img


def _paint_stone_span(img, xs, y0, height, tones, pal, row, stone_i):
    dark, mid, mid2, light, spec = tones
    if not xs:
        return
    inner_ys = list(range(1, height - 1))
    for yi, dy in enumerate(inner_ys):
        y = y0 + dy
        for xi, x in enumerate(xs):
            cell = hash2(xs[0] + 3, y0 + stone_i, 29) % 3
            base = mid if cell != 1 else mid2
            g = hash2(wrap(x) // 2, wrap(y) // 2, 41 + row) % 8
            if g == 0:
                base = dark
            elif g == 7:
                base = light
            # Bevels.
            if yi == 0:
                base = light
            elif yi == 1:
                base = mix(light, mid, 0.40)
            elif yi == len(inner_ys) - 1:
                base = dark
            if xi == 0 and yi > 1:
                base = mix(light, base, 0.35)
            if xi == len(xs) - 1:
                base = dark
            put(img, x, y, base)

    # Specular nicks on the top inner edge.
    top_y = y0 + 1
    for xi, x in enumerate(xs):
        if xi == 0 or (xi + stone_i + row) % 4 == 0:
            put(img, x, top_y, spec)

    if len(xs) > 7 and (stone_i + row) % 2 == 0:
        put(img, xs[3], y0 + 5, dark)
        put(img, xs[4], y0 + 5, pal["pit"])


# ---------------------------------------------------------------------------
# Wood — oak planks, staggered seams, grain, knots, nails
# ---------------------------------------------------------------------------

WOOD = {
    "groove": (40, 24, 14),
    "seam": (56, 32, 18),
    "dark": (84, 50, 26),
    "oak": (116, 72, 38),
    "mid": (138, 90, 48),
    "warm": (158, 108, 58),
    "lit": (178, 126, 70),
    "peak": (196, 146, 84),
    "grain_d": (96, 58, 30),
    "grain": (126, 80, 42),
    "knot_d": (52, 30, 16),
    "knot": (76, 44, 24),
    "knot_l": (110, 68, 36),
    "nail_d": (60, 58, 56),
    "nail": (106, 102, 96),
    "nail_l": (154, 150, 142),
}


def generate_wood():
    pal = WOOD
    img = np.zeros((GRID, GRID, 3), dtype=np.uint8)
    plank_h = 16
    seams = [
        [0, 32],
        [16, 48],
        [8, 40],
        [24, 56],
    ]
    plank_base = [pal["oak"], pal["grain"], pal["mid"], pal["oak"]]

    for row in range(4):
        y0 = row * plank_h
        base = plank_base[row]
        for dy in range(plank_h):
            y = y0 + dy
            for x in range(GRID):
                wave = int(round(1.6 * np.sin((x * 0.19) + row * 1.3 + dy * 0.41)))
                wobble = (hash2(x // 3, y0, 17) % 3) - 1
                band = (dy + wave + wobble) % 6
                if dy == 0:
                    color = pal["groove"]
                elif dy == 1:
                    color = pal["warm"]
                elif dy == plank_h - 1:
                    color = pal["groove"]
                elif dy == plank_h - 2:
                    color = pal["dark"]
                elif band == 0:
                    color = pal["grain_d"]
                elif band == 2:
                    color = pal["mid"]
                elif band == 4:
                    color = pal["lit"] if (x + row) % 7 == 0 else base
                else:
                    color = base
                if dy not in (0, 1, plank_h - 1, plank_h - 2) and bayer(x, y) == 3 and band == 3:
                    color = pal["warm"]
                img[y, x] = color

        for sx in seams[row]:
            for dy in range(1, plank_h - 1):
                put(img, sx, y0 + dy, pal["seam"])
                put(img, sx + 1, y0 + dy, pal["dark"])
            put(img, sx, y0 + 1, pal["groove"])
            put(img, sx + 1, y0 + 1, pal["groove"])

            nx = sx + 3
            for ny in (y0 + 4, y0 + 11):
                put(img, nx, ny, pal["nail"])
                put(img, nx + 1, ny, pal["nail_d"])
                put(img, nx, ny + 1, pal["nail_d"])
                put(img, nx, ny - 1, pal["nail_l"])

    knots = [
        (12, 7, 3),
        (44, 23, 2),
        (28, 39, 3),
        (6, 55, 2),
        (52, 51, 2),
        (37, 9, 2),
    ]
    for cx, cy, r in knots:
        for dy in range(-r, r + 1):
            for dx in range(-r - 1, r + 2):
                if (dx * dx) / ((r + 0.7) ** 2) + (dy * dy) / ((r + 0.15) ** 2) > 1.0:
                    continue
                if (wrap(cy + dy) % 16) in (0, 15):
                    continue
                if abs(dx) + abs(dy) <= 1:
                    color = pal["knot_d"]
                elif dy < 0:
                    color = pal["knot_l"]
                else:
                    color = pal["knot"]
                put(img, cx + dx, cy + dy, color)
        put(img, cx, cy, pal["knot_d"])
        put(img, cx - 1, cy, pal["knot"])
        put(img, cx + 1, cy, pal["groove"])
        put(img, cx, cy - 1, pal["knot_l"])

    ticks = [
        (5, 5),
        (20, 8),
        (38, 4),
        (55, 7),
        (10, 20),
        (27, 25),
        (46, 21),
        (60, 24),
        (3, 36),
        (18, 41),
        (34, 37),
        (50, 40),
        (14, 52),
        (30, 57),
        (47, 53),
        (61, 56),
        (23, 6),
        (42, 22),
        (11, 38),
        (58, 54),
    ]
    for x, y in ticks:
        if (y % 16) not in (0, 1, 14, 15):
            put(img, x, y, pal["peak"] if (x + y) % 2 == 0 else pal["lit"])
            put(img, x + 1, y, pal["grain_d"])
            if (x + y) % 3 == 0:
                put(img, x + 2, y, pal["grain"])

    return img


def contact_sheet(paths, dest):
    tiles = [np.array(Image.open(p).convert("RGB")) for p in paths]
    h, w = tiles[0].shape[:2]
    sheet = np.zeros((h * 2, w * 2 * len(tiles) + 8 * (len(tiles) - 1), 3), dtype=np.uint8)
    x = 0
    for tile in tiles:
        tiled = np.tile(tile, (2, 2, 1))
        sheet[:, x : x + w * 2] = tiled
        x += w * 2 + 8
    Image.fromarray(sheet, "RGB").save(dest)
    print(f"wrote {dest}")


def seam_score(path):
    img = np.array(Image.open(path).convert("RGB")).astype(np.int16)
    dx_wrap = np.abs(img[:, 0] - img[:, -1]).mean()
    dy_wrap = np.abs(img[0, :] - img[-1, :]).mean()
    dx_in = np.abs(img[:, 1:] - img[:, :-1]).mean()
    dy_in = np.abs(img[1:, :] - img[:-1, :]).mean()
    return dx_wrap, dx_in, dy_wrap, dy_in


def main():
    dirt = generate_dirt()
    stone = generate_stone()
    wood = generate_wood()
    paths = [
        save_png(dirt, "Dirt.png"),
        save_png(stone, "Stone.png"),
        save_png(wood, "Wood.png"),
    ]
    preview_dir = "/tmp/block_textures"
    os.makedirs(preview_dir, exist_ok=True)
    for src in paths:
        name = os.path.basename(src)
        Image.open(src).save(os.path.join(preview_dir, name))
        tiled = np.tile(np.array(Image.open(src).convert("RGB")), (2, 2, 1))
        Image.fromarray(tiled, "RGB").save(os.path.join(preview_dir, name.replace(".png", "_2x2.png")))
        zoom = np.repeat(np.repeat(np.array(Image.open(src).convert("RGB")), 3, axis=0), 3, axis=1)
        Image.fromarray(zoom, "RGB").save(os.path.join(preview_dir, name.replace(".png", "_zoom.png")))
        dxw, dxi, dyw, dyi = seam_score(src)
        print(f"{name} seam dx wrap/in={dxw:.2f}/{dxi:.2f} dy wrap/in={dyw:.2f}/{dyi:.2f}")
    contact_sheet(paths, os.path.join(preview_dir, "contact_2x2.png"))
    singles = np.concatenate([np.array(Image.open(p).convert("RGB")) for p in paths], axis=1)
    Image.fromarray(singles, "RGB").save(os.path.join(preview_dir, "side_by_side.png"))


if __name__ == "__main__":
    main()
