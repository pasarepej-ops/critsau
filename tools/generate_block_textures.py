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
# Stone — raw rough grainy rock, organic mineral patches, pits, fractures
# ---------------------------------------------------------------------------

STONE = {
    "void": (38, 40, 44),
    "shadow": (58, 62, 68),
    "slate_d": (74, 80, 88),
    "slate": (94, 100, 108),
    "slate_m": (112, 118, 126),
    "slate_l": (136, 142, 150),
    "neutral_d": (86, 86, 84),
    "neutral": (108, 108, 106),
    "neutral_m": (124, 124, 120),
    "neutral_l": (142, 142, 136),
    "highlight": (168, 172, 176),
    "speck_d": (66, 68, 72),
    "speck_l": (156, 158, 160),
    "pit": (50, 52, 56),
    "crack": (32, 34, 38),
}

# Organic mineral blobs: (cx, cy, rx, ry, angle, family).
# Families pick cool slate vs weathered neutral so the rock reads as mixed grain.
STONE_PATCHES = [
    (9, 7, 10, 7, 0.55, "cool"),
    (28, 5, 9, 6, -0.35, "neutral"),
    (48, 9, 11, 7, 0.80, "cool"),
    (62, 16, 8, 6, -0.70, "neutral"),
    (16, 20, 9, 7, 0.25, "neutral"),
    (36, 18, 10, 7, -0.50, "cool"),
    (54, 24, 8, 6, 0.40, "neutral"),
    (4, 32, 8, 7, -0.20, "cool"),
    (22, 34, 11, 7, 0.65, "cool"),
    (42, 32, 9, 6, -0.45, "neutral"),
    (58, 38, 9, 7, 0.30, "cool"),
    (12, 48, 10, 7, -0.60, "neutral"),
    (32, 50, 9, 6, 0.50, "cool"),
    (50, 52, 10, 7, -0.25, "neutral"),
    (2, 14, 7, 5, 0.90, "neutral"),
    (40, 62, 9, 6, 0.15, "cool"),
    (61, 56, 7, 5, -0.80, "neutral"),
    (24, 62, 8, 5, 0.35, "cool"),
]


def fade(t):
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def hash_unit(x, y, salt):
    return hash2(x, y, salt) / 4294967295.0


def periodic_noise(x, y, freq, salt):
    """Seamless value noise. `freq` is the lattice count across the 64px tile."""
    fx = (float(x) * freq) / float(GRID)
    fy = (float(y) * freq) / float(GRID)
    x0 = int(np.floor(fx))
    y0 = int(np.floor(fy))
    tx = fade(fx - x0)
    ty = fade(fy - y0)
    x0 %= freq
    y0 %= freq
    x1 = (x0 + 1) % freq
    y1 = (y0 + 1) % freq
    v00 = hash_unit(x0, y0, salt)
    v10 = hash_unit(x1, y0, salt)
    v01 = hash_unit(x0, y1, salt)
    v11 = hash_unit(x1, y1, salt)
    a = v00 + (v10 - v00) * tx
    b = v01 + (v11 - v01) * tx
    return a + (b - a) * ty


def stone_fbm(x, y, salt):
    n = 0.0
    amp = 1.0
    total = 0.0
    freq = 4
    for octave in range(4):
        n += amp * periodic_noise(x, y, freq, salt + octave * 17)
        total += amp
        amp *= 0.52
        freq *= 2
    return n / total


def wrapped_signed_delta(a, b):
    d = (int(a) - int(b) + GRID // 2) % GRID - GRID // 2
    return d


def generate_stone():
    pal = STONE
    img = np.zeros((GRID, GRID, 3), dtype=np.uint8)

    height = np.zeros((GRID, GRID), dtype=np.float32)
    family = np.zeros((GRID, GRID), dtype=np.int8)  # 0 cool slate, 1 weathered neutral

    # Large wrapped mineral field so patches stay organic across tile edges.
    for y in range(GRID):
        for x in range(GRID):
            warp_x = x + 7.5 * (periodic_noise(x, y, 4, 11) - 0.5)
            warp_y = y + 7.5 * (periodic_noise(x, y, 4, 19) - 0.5)
            n = stone_fbm(warp_x, warp_y, 29)
            height[y, x] = 0.28 + 0.34 * n
            family[y, x] = 1 if periodic_noise(warp_x, warp_y, 5, 41) > 0.52 else 0

    for cx, cy, rx, ry, angle, kind in STONE_PATCHES:
        ca = float(np.cos(angle))
        sa = float(np.sin(angle))
        for y in range(GRID):
            for x in range(GRID):
                dx = wrapped_signed_delta(x, cx)
                dy = wrapped_signed_delta(y, cy)
                lx = (dx * ca + dy * sa) / float(rx)
                ly = (-dx * sa + dy * ca) / float(ry)
                jag = ((hash2(x, y, cx * 3 + cy) % 7) - 3) * 0.035
                d = lx * lx + ly * ly + jag
                if d >= 1.0:
                    continue
                h = (1.0 - d) ** 1.20
                if h > height[y, x] - 0.18:
                    height[y, x] = max(height[y, x], 0.22 + 0.70 * h)
                    if h > 0.28:
                        family[y, x] = 0 if kind == "cool" else 1

    cool_tones = [
        pal["shadow"],
        pal["slate_d"],
        pal["slate"],
        pal["slate_m"],
        pal["slate_l"],
        pal["highlight"],
    ]
    neutral_tones = [
        pal["shadow"],
        pal["neutral_d"],
        pal["neutral"],
        pal["neutral_m"],
        pal["neutral_l"],
        pal["highlight"],
    ]

    for y in range(GRID):
        for x in range(GRID):
            h = float(height[y, x])
            hx = height[y, wrap(x + 1)] - height[y, wrap(x - 1)]
            hy = height[wrap(y + 1), x] - height[wrap(y - 1), x]
            shade = 0.38 + 0.52 * h - 0.38 * hx - 0.46 * hy
            shade = float(np.clip(shade, 0.0, 0.999))
            tones = cool_tones if family[y, x] == 0 else neutral_tones
            idx = shade * (len(tones) - 1)
            i0 = int(idx)
            i1 = min(i0 + 1, len(tones) - 1)
            frac = idx - i0
            img[y, x] = tones[i1] if frac > 0.40 + 0.12 * bayer(x, y) else tones[i0]
            if h < 0.26:
                img[y, x] = pal["void"] if bayer(x, y) == 0 else pal["shadow"]

    # Fine grainy speckles so the surface reads as rough rock, not smooth fill.
    for y in range(GRID):
        for x in range(GRID):
            n = hash2(x, y, 71) % 13
            if n == 0:
                img[y, x] = pal["speck_d"]
            elif n == 1:
                img[y, x] = pal["speck_l"]
            elif n == 2 and hash2(x, y, 73) % 2 == 0:
                img[y, x] = pal["slate_d"] if family[y, x] == 0 else pal["neutral_d"]

    pits = [
        (7, 11, 1),
        (25, 8, 2),
        (46, 6, 1),
        (59, 14, 1),
        (14, 23, 2),
        (33, 21, 1),
        (51, 27, 2),
        (3, 35, 1),
        (21, 38, 1),
        (39, 36, 2),
        (56, 41, 1),
        (11, 51, 2),
        (29, 54, 1),
        (47, 49, 2),
        (62, 53, 1),
        (18, 61, 1),
        (37, 4, 1),
        (8, 42, 1),
    ]
    for cx, cy, r in pits:
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy > r * r + (0 if r == 1 else 1):
                    continue
                if hash2(cx + dx, cy + dy, 83) % 5 == 0 and r > 1:
                    continue
                if dy < 0 or (dy == 0 and dx < 0):
                    color = pal["slate_l"] if hash2(cx, cy, 89) % 2 == 0 else pal["neutral_l"]
                elif dy > 0:
                    color = pal["pit"]
                else:
                    color = pal["shadow"]
                put(img, cx + dx, cy + dy, color)
        put(img, cx, cy, pal["void"])
        put(img, cx, cy + r, pal["pit"])

    # Two subtle organic diagonal micro-fractures. Paths wrap so tiling stays seamless.
    fractures = [
        [(5, 16), (6, 17), (7, 17), (8, 18), (9, 19), (10, 19), (11, 20), (12, 21), (13, 21)],
        [(41, 37), (42, 38), (43, 38), (44, 39), (45, 40), (46, 40), (47, 41), (48, 42), (49, 42), (50, 43)],
    ]
    for path in fractures:
        for i, (x, y) in enumerate(path):
            put(img, x, y, pal["crack"])
            if i % 3 == 1:
                put(img, x, y + 1, pal["shadow"])
            if i % 4 == 0:
                put(img, x + 1, y, pal["pit"])

    return img


# ---------------------------------------------------------------------------
# Wood — oak planks, staggered seams, grain, knots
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
