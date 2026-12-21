#!/usr/bin/env python3
"""Rebuild the player as a chunky semi-voxel swordsman from the 7-view turnaround.

The assembled figure is 58 voxels tall: large spiky hair, a 12-voxel anime face,
sloped shoulders, thick sleeves, and an A-line coat that flares to about twice
the waist. Unity ignores this script because it lives outside Assets/.
"""
from __future__ import annotations

import argparse
import math
import os

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Models", "Player")
SKIN_PATH = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Textures", "PlayerSkin128.png")
PREVIEW_DIR = "/tmp/player_previews"

VOX = 0.02
TEX = 128.0
PLAYER_WORLD_SCALE = 0.8
TARGET_WORLD_HEIGHT = 1.84

# Material ids
SKIN = 1
HAIR = 2
SHIRT = 3
COAT = 4
BELT = 5
BUCKLE = 6
SILVER = 7
GLOVE = 8
WRIST = 9
TROUSER = 10
BOOT = 11
SOLE = 12
TSUKA = 13
GOLD = 14
SAYA = 15
LINING = 16
COLLAR = 17

# Atlas islands (x, y, w, h), image Y grows downward.
UV = {
    "head_front": (8, 8, 16, 16),
    "head_right": (0, 8, 8, 16),
    "head_left": (24, 8, 8, 16),
    "head_back": (32, 8, 16, 16),
    "head_top": (8, 0, 16, 8),
    "head_bottom": (24, 0, 16, 8),
    "hair": (48, 8, 16, 16),
    "hair_top": (48, 0, 16, 8),
    "shirt_front": (8, 32, 16, 16),
    "shirt_side": (0, 32, 8, 16),
    "shirt_back": (24, 32, 16, 16),
    "coat_front": (58, 32, 16, 16),
    "coat_side": (48, 32, 10, 16),
    "coat_back": (74, 32, 16, 16),
    "coat_noise": (48, 24, 32, 8),
    "coat_tail_l": (90, 32, 12, 16),
    "coat_tail_r": (102, 32, 26, 16),
    "arm_r": (0, 56, 20, 16),
    "arm_l": (22, 56, 20, 16),
    "leg_r": (50, 56, 8, 16),
    "leg_l": (72, 56, 8, 16),
}

PIX = {
    "skin": (16, 16),
    "skin_shadow": (12, 22),
    "hair": (54, 14),
    "hair_hi": (56, 4),
    "shirt": (14, 40),
    "silver": (15, 38),
    "buckle": (22, 48),
    "belt": (10, 49),
    "coat": (64, 40),
    "glove": (8, 70),
    "wrist": (8, 69),
    "cuff": (8, 68),
    "trouser": (54, 60),
    "boot": (54, 68),
    "sole": (54, 71),
    "tsuka": (6, 88),
    "gold": (6, 82),
    "saya": (6, 100),
    "saya_tip": (6, 112),
    "pommel": (6, 80),
}

# Global voxel layout, y=0 at boot soles, +Z forward, +X character right.
HEIGHT = 60
NECK_Y = 42
FACE_Y0 = 43
FACE_Y1 = 51
HAIR_TOP = 59
WAIST_Y = 29
SHOULDER_Y = 41
HIP_Y = 29
SHOULDER_X = 11.0
HIP_X = 4.6

SKIN_RGBA = None


def load_skin_rgba():
    global SKIN_RGBA
    if SKIN_RGBA is None:
        SKIN_RGBA = np.array(Image.open(SKIN_PATH).convert("RGBA"))
    return SKIN_RGBA


def pixel_alpha(px, py):
    skin = load_skin_rgba()
    x = int(min(TEX - 1, max(0, px)))
    y = int(min(TEX - 1, max(0, py)))
    return int(skin[y, x, 3])


def clamp_island(px, py, island):
    x, y, w, h = island
    px = min(max(px, x), x + w - 1)
    py = min(max(py, y), y + h - 1)
    return px, py


def snap_opaque(px, py, island=None):
    px = int(round(px))
    py = int(round(py))
    if island is not None:
        px, py = clamp_island(px, py, island)
    if pixel_alpha(px, py) == 255:
        return px, py
    skin = load_skin_rgba()
    if island is None:
        x0, y0, x1, y1 = 0, 0, int(TEX) - 1, int(TEX) - 1
    else:
        ix, iy, iw, ih = island
        x0, y0, x1, y1 = ix, iy, ix + iw - 1, iy + ih - 1
    best = None
    best_d = 1e9
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if int(skin[y, x, 3]) != 255:
                continue
            d = (x - px) * (x - px) + (y - py) * (y - py)
            if d < best_d:
                best_d = d
                best = (x, y)
    return best if best is not None else PIX["coat"]


def px_uv(px, py):
    px, py = snap_opaque(px, py)
    return ((px + 0.5) / TEX, 1.0 - (py + 0.5) / TEX)


def pixel_luma(px, py):
    skin = load_skin_rgba()
    x = int(min(TEX - 1, max(0, px)))
    y = int(min(TEX - 1, max(0, py)))
    col = skin[y, x]
    return (int(col[0]) + int(col[1]) + int(col[2])) / 3.0


def dark_island_pixel(island, px, py, max_luma=70):
    px, py = snap_opaque(px, py, island)
    if pixel_luma(px, py) <= max_luma:
        return px, py
    ix, iy, iw, ih = island
    best = None
    best_d = 1e9
    skin = load_skin_rgba()
    for y in range(iy, iy + ih):
        for x in range(ix, ix + iw):
            if int(skin[y, x, 3]) != 255:
                continue
            if pixel_luma(x, y) > max_luma:
                continue
            d = (x - px) * (x - px) + (y - py) * (y - py)
            if d < best_d:
                best_d = d
                best = (x, y)
    return best if best is not None else PIX["boot"]


class VoxelGrid:
    def __init__(self):
        self.v = {}

    def set(self, x, y, z, mat, overwrite=True):
        key = (int(x), int(y), int(z))
        if overwrite or key not in self.v:
            self.v[key] = mat

    def get(self, x, y, z):
        return self.v.get((int(x), int(y), int(z)))

    def occupied(self, x, y, z):
        return (int(x), int(y), int(z)) in self.v

    def fill_box(self, x0, y0, z0, x1, y1, z1, mat, overwrite=True):
        xa, xb = sorted((int(math.floor(x0)), int(math.floor(x1))))
        ya, yb = sorted((int(math.floor(y0)), int(math.floor(y1))))
        za, zb = sorted((int(math.floor(z0)), int(math.floor(z1))))
        for y in range(ya, yb + 1):
            for z in range(za, zb + 1):
                for x in range(xa, xb + 1):
                    self.set(x, y, z, mat, overwrite)

    def fill_ellipsoid(self, cx, cy, cz, rx, ry, rz, mat, overwrite=True, cut=None):
        x0, x1 = int(math.floor(cx - rx - 1)), int(math.ceil(cx + rx + 1))
        y0, y1 = int(math.floor(cy - ry - 1)), int(math.ceil(cy + ry + 1))
        z0, z1 = int(math.floor(cz - rz - 1)), int(math.ceil(cz + rz + 1))
        rx = max(rx, 0.51)
        ry = max(ry, 0.51)
        rz = max(rz, 0.51)
        for y in range(y0, y1 + 1):
            for z in range(z0, z1 + 1):
                for x in range(x0, x1 + 1):
                    nx = (x + 0.5 - cx) / rx
                    ny = (y + 0.5 - cy) / ry
                    nz = (z + 0.5 - cz) / rz
                    if nx * nx + ny * ny + nz * nz <= 1.0:
                        if cut is None or cut(x, y, z):
                            self.set(x, y, z, mat, overwrite)

    def stamp_lock(self, points, r0, r1, mat):
        if len(points) < 2:
            return
        samples = []
        for i in range(len(points) - 1):
            ax, ay, az = points[i]
            bx, by, bz = points[i + 1]
            dist = math.sqrt((bx - ax) ** 2 + (by - ay) ** 2 + (bz - az) ** 2)
            steps = max(2, int(math.ceil(dist * 2.4)))
            for s in range(steps):
                t = s / float(steps)
                samples.append((ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t))
        samples.append(points[-1])
        last = max(1, len(samples) - 1)
        for i, (cx, cy, cz) in enumerate(samples):
            t = i / float(last)
            r = r0 + (r1 - r0) * (t * t)
            self.fill_ellipsoid(cx, cy, cz, r, r * 0.95, r, mat, overwrite=True)

    def bounds(self):
        xs = [p[0] for p in self.v]
        ys = [p[1] for p in self.v]
        zs = [p[2] for p in self.v]
        return min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)


FACES = (
    ((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
    ((-1, 0, 0), ((0, 0, 1), (0, 1, 1), (0, 1, 0), (0, 0, 0))),
    ((0, 1, 0), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))),
    ((0, -1, 0), ((0, 0, 1), (0, 0, 0), (1, 0, 0), (1, 0, 1))),
    ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
    ((0, 0, -1), ((1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0))),
)


def hash2(x, y, z, salt=0):
    n = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (salt * 2654435761)
    return n & 0x7FFFFFFF


def face_uvs(mat, nx, ny, nz, corners_vox, part, grid_bounds):
    xs = [c[0] for c in corners_vox]
    ys = [c[1] for c in corners_vox]
    zs = [c[2] for c in corners_vox]
    cx = sum(xs) / 4.0
    cy = sum(ys) / 4.0
    cz = sum(zs) / 4.0
    minx, miny, minz, maxx, maxy, maxz = grid_bounds

    def project_island(island, u_axis, v_axis, u_min, u_max, v_min, v_max, flip_u=False, dark_only=False):
        ix, iy, iw, ih = island
        uvs = []
        for x, y, z in corners_vox:
            pos = {"x": x, "y": y, "z": z}
            uu = 0.0 if u_max == u_min else (pos[u_axis] - u_min) / (u_max - u_min)
            vv = 0.0 if v_max == v_min else (pos[v_axis] - v_min) / (v_max - v_min)
            uu = min(1.0, max(0.0, uu))
            vv = min(1.0, max(0.0, vv))
            if flip_u:
                uu = 1.0 - uu
            px = ix + uu * (iw - 0.001)
            py = iy + (1.0 - vv) * (ih - 0.001)
            if dark_only:
                px, py = dark_island_pixel(island, px, py)
            else:
                px, py = snap_opaque(px, py, island)
            uvs.append(((px + 0.5) / TEX, 1.0 - (py + 0.5) / TEX))
        return uvs

    # Head mesh is authored with neck at local y=0. Map each front voxel onto
    # the 16x16 face island so the anime eyes stay crisp instead of smearing.
    if part == "head" and mat == SKIN and nz > 0:
        ix, iy, iw, ih = UV["head_front"]
        uvs = []
        for x, y, z in corners_vox:
            # Face window sits around x=-6..6, y=3..9.
            uu = (x + 6.0) / 12.0
            vv = (y - 2.0) / 7.0
            uu = min(1.0, max(0.0, uu))
            vv = min(1.0, max(0.0, vv))
            px = ix + uu * (iw - 0.001)
            py = iy + (1.0 - vv) * (ih - 0.001)
            px, py = snap_opaque(px, py, UV["head_front"])
            uvs.append(((px + 0.5) / TEX, 1.0 - (py + 0.5) / TEX))
        return uvs
    if part == "head" and mat == SKIN and nz < 0:
        return project_island(UV["head_back"], "x", "y", -9.0, 9.0, 0.0, 14.0, flip_u=False)
    if part == "head" and mat == SKIN and nx > 0:
        return project_island(UV["head_right"], "z", "y", -8.0, 8.0, 0.0, 14.0, flip_u=True)
    if part == "head" and mat == SKIN and nx < 0:
        return project_island(UV["head_left"], "z", "y", -8.0, 8.0, 0.0, 14.0, flip_u=False)
    if part == "head" and mat == SKIN and ny > 0:
        return project_island(UV["head_top"], "x", "z", -9.0, 9.0, -8.0, 8.0, flip_u=True)

    if mat == HAIR:
        island = UV["hair_top"] if ny > 0 else UV["hair"]
        px = island[0] + (int(cx) + int(cz) + 8) % island[2]
        py = island[1] + (int(cy) * 2 + int(cz) + 4) % island[3]
        px, py = dark_island_pixel(island, px, py, max_luma=52)
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == SKIN:
        u, v = px_uv(*PIX["skin"])
        return [(u, v)] * 4
    if mat == WRIST:
        u, v = px_uv(*PIX["wrist"])
        return [(u, v)] * 4
    if mat == BUCKLE:
        u, v = px_uv(*PIX["buckle"])
        return [(u, v)] * 4
    if mat == SILVER:
        u, v = px_uv(*PIX["silver"])
        return [(u, v)] * 4
    if mat == BELT:
        px = 4 + (int(cx) + 16) % 28
        py = 48 + (int(cz) + 8) % 3
        px, py = snap_opaque(px, py)
        if pixel_luma(px, py) > 90:
            px, py = PIX["belt"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4
    if mat == GLOVE:
        u, v = px_uv(*PIX["glove"])
        return [(u, v)] * 4
    if mat == SOLE:
        u, v = px_uv(*PIX["sole"])
        return [(u, v)] * 4
    if mat == TSUKA:
        return project_island((0, 84, 16, 10), "x", "y", minx, maxx + 1, miny, maxy + 1)
    if mat == SAYA:
        return project_island((0, 94, 16, 18), "x", "y", minx, maxx + 1, miny, maxy + 1)
    if mat == GOLD:
        island = (0, 80, 16, 2) if cy > 0.9 or cy < 0.15 else (0, 82, 16, 2)
        return project_island(island, "x", "y", minx, maxx + 1, miny, maxy + 1)

    if mat == SHIRT or mat == LINING:
        if nz > 0:
            return project_island(UV["shirt_front"], "x", "y", minx, maxx + 1, miny, maxy + 1, flip_u=True)
        if nz < 0:
            return project_island(UV["shirt_back"], "x", "y", minx, maxx + 1, miny, maxy + 1)
        island = UV["shirt_side"]
        px = island[0] + (int(cx) + int(cz) + 4) % island[2]
        py = island[1] + (int(cy) + 3) % island[3]
        px, py = snap_opaque(px, py, island)
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat in (COAT, COLLAR):
        if part.startswith("coat"):
            island = UV["coat_tail_l"] if "Left" in part or part.endswith("left") else (
                UV["coat_tail_r"] if "Right" in part or part.endswith("right") else UV["coat_back"]
            )
        elif part.startswith("arm"):
            island = UV["arm_r"] if "Right" in part or part.endswith("right") else UV["arm_l"]
        elif nz > 0:
            island = UV["coat_front"]
        elif nz < 0:
            island = UV["coat_back"]
        elif abs(nx) > 0:
            island = UV["coat_side"]
        else:
            island = UV["coat_noise"]
        return project_island(
            island,
            "x" if abs(nz) >= abs(nx) else "z",
            "y",
            minx,
            maxx + 1,
            miny,
            maxy + 1,
            flip_u=(nx > 0 or nz > 0),
            dark_only=True,
        )

    if mat == TROUSER:
        island = UV["leg_r"] if part.endswith("right") or part.endswith("Right") else UV["leg_l"]
        band = (island[0], island[1], island[2], 10)
        return project_island(band, "x", "y", minx, maxx + 1, miny, maxy + 1, dark_only=True)

    if mat == BOOT:
        island = UV["leg_r"] if "Right" in part or part.endswith("right") else UV["leg_l"]
        band = (island[0], island[1] + 10, island[2], 5)
        return project_island(band, "x", "y", minx, maxx + 1, miny, maxy + 1, dark_only=True)

    u, v = px_uv(*PIX["coat"])
    return [(u, v)] * 4


def extract_mesh(grid: VoxelGrid, part: str, origin_vox=(0.0, 0.0, 0.0)):
    ox, oy, oz = origin_vox
    bounds = grid.bounds()
    verts, norms, uvs, faces = [], [], [], []
    for (x, y, z), mat in grid.v.items():
        for (nx, ny, nz), corners in FACES:
            if grid.occupied(x + nx, y + ny, z + nz):
                continue
            corners_vox = [(x + cx, y + cy, z + cz) for cx, cy, cz in corners]
            face_uv = face_uvs(mat, nx, ny, nz, corners_vox, part, bounds)
            base = len(verts) + 1
            for i, (cx, cy, cz) in enumerate(corners_vox):
                verts.append(((cx - ox) * VOX, (cy - oy) * VOX, (cz - oz) * VOX))
                norms.append((float(nx), float(ny), float(nz)))
                uvs.append(face_uv[i])
            faces.append((base, base + 1, base + 2))
            faces.append((base, base + 2, base + 3))
    return verts, norms, uvs, faces


def write_obj(path, name, verts, norms, uvs, faces):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# Semi-voxel sculpted mesh: {name}\n")
        f.write(f"o {name}\n")
        for x, y, z in verts:
            f.write(f"v {x:.5f} {y:.5f} {z:.5f}\n")
        for u, v in uvs:
            f.write(f"vt {u:.6f} {v:.6f}\n")
        for x, y, z in norms:
            f.write(f"vn {x:.5f} {y:.5f} {z:.5f}\n")
        for a, b, c in faces:
            f.write(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}\n")


def sculpt_head():
    """Head local space: neck pivot at y=0, face toward +Z. Face is 14 voxels wide."""
    g = VoxelGrid()

    # Neck, jaw, and a deep anime skull.
    g.fill_box(-2, 0, -2, 2, 2, 3, SKIN)
    g.fill_box(-5, 1, -3, 5, 3, 5, SKIN)          # chin / lower face
    g.fill_box(-6, 3, -4, 6, 8, 6, SKIN)          # face block, 13-14 wide
    g.fill_box(-7, 5, -5, 7, 10, 5, SKIN)         # cranium with depth
    g.fill_box(-6, 8, -6, 6, 11, 3, SKIN)
    g.fill_box(-1, 4, 6, 1, 6, 7, SKIN)           # nose
    g.fill_box(-7, 4, 0, -6, 7, 3, SKIN)          # cheeks
    g.fill_box(6, 4, 0, 7, 7, 3, SKIN)

    # Solid hair shell covering crown, sides, and the entire back down to the collar.
    g.fill_box(-8, 6, -7, 8, 12, 2, HAIR)
    g.fill_box(-7, 2, -8, 7, 8, -3, HAIR)
    g.fill_box(-9, 5, -6, -7, 11, 2, HAIR)
    g.fill_box(7, 5, -6, 9, 11, 2, HAIR)
    g.fill_box(-8, 9, -5, 8, 13, 4, HAIR)

    # Bangs over the forehead, leaving brows and eyes fully visible.
    for x in range(-6, 7):
        drop = 9 if abs(x) <= 1 else (8 if abs(x) <= 4 else 7)
        g.fill_box(x, drop, 5, x, 11, 7, HAIR)
        if abs(x) in (2, 4, 6):
            g.set(x, drop - 1, 6, HAIR)

    # Side locks framing the face.
    g.fill_box(-8, 3, 1, -6, 8, 4, HAIR)
    g.fill_box(6, 3, 1, 8, 8, 4, HAIR)

    # Distinct radiating spikes with gaps, wider than the shoulders.
    spikes = [
        (0, 13, 0, 0, 17, -2, 1),
        (-2, 13, 0, -3, 17, -3, 1),
        (2, 13, 0, 3, 17, -3, 1),
        (-4, 12, -1, -6, 16, -3, 1),
        (4, 12, -1, 6, 16, -3, 1),
        (-6, 11, -1, -9, 14, -3, 1),
        (6, 11, -1, 9, 14, -3, 1),
        (-8, 9, 0, -11, 12, -2, 1),
        (8, 9, 0, 11, 12, -2, 1),
        (0, 13, -3, 0, 16, -7, 1),
        (-3, 12, -4, -4, 15, -8, 1),
        (3, 12, -4, 4, 15, -8, 1),
        (-6, 10, -4, -8, 13, -8, 1),
        (6, 10, -4, 8, 13, -8, 1),
        (0, 11, -6, 0, 13, -10, 1),
        (-3, 9, -6, -4, 11, -10, 1),
        (3, 9, -6, 4, 11, -10, 1),
        (-1, 14, 2, -1, 17, 0, 1),
        (1, 14, 2, 1, 17, 0, 1),
        (-5, 12, 2, -7, 15, 1, 1),
        (5, 12, 2, 7, 15, 1, 1),
        (0, 14, 3, 0, 16, 2, 1),
        (-9, 7, -2, -12, 10, -5, 1),
        (9, 7, -2, 12, 10, -5, 1),
        (-10, 9, 0, -12, 12, -2, 1),
        (10, 9, 0, 12, 12, -2, 1),
        (-2, 8, -7, -2, 10, -10, 1),
        (2, 8, -7, 2, 10, -10, 1),
    ]
    for x0, y0, z0, x1, y1, z1, r in spikes:
        steps = max(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), 1)
        for i in range(steps + 1):
            t = i / float(steps)
            x = int(round(x0 + (x1 - x0) * t))
            y = int(round(y0 + (y1 - y0) * t))
            z = int(round(z0 + (z1 - z0) * t))
            rad = 1 if t < 0.65 else 0
            for dy in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    for dz in range(-rad, rad + 1):
                        if abs(dx) + abs(dy) + abs(dz) <= rad + 1:
                            g.set(x + dx, y + dy, z + dz, HAIR)

    # Seal scalp skin, then carve a clean face window so eyes are never hair.
    for (x, y, z), mat in list(g.v.items()):
        if mat == SKIN and y >= 10:
            g.set(x, y, z, HAIR)
        if mat == SKIN and y >= 8 and z <= 2:
            g.set(x, y, z, HAIR)

    # Open face: forehead through chin, full front plane.
    for y in range(2, 9):
        for x in range(-6, 7):
            for z in range(4, 8):
                if g.occupied(x, y, z) or z >= 5:
                    g.set(x, y, z, SKIN)
    g.fill_box(-1, 4, 6, 1, 6, 7, SKIN)

    # Short bangs only on the forehead, never over the eyes.
    for x in range(-6, 7):
        drop = 9 if abs(x) <= 2 else 8
        g.fill_box(x, drop, 5, x, 11, 7, HAIR)
        if abs(x) in (1, 3, 5):
            g.set(x, drop - 1, 6, HAIR)

    return g, (0.0, 0.0, 0.0)


def sculpt_torso():
    """Torso local space: waist pivot at y=0, shoulders near y=12."""
    g = VoxelGrid()

    # Inner shirt with chunky depth.
    g.fill_box(-5, 0, -4, 5, 12, 4, SHIRT)
    g.fill_box(-6, 8, -4, 6, 12, 4, SHIRT)

    # Pale skin only at the neck / upper collarbone V.
    g.fill_box(0, 12, 4, 0, 13, 5, SKIN)
    g.fill_box(-2, 13, -2, 2, 15, 2, SKIN)

    # Two tiny silver chest clasps on the dark shirt.
    g.set(0, 6, 5, SILVER)
    g.set(0, 8, 5, SILVER)

    # Coat shell with sloped shoulders and an open front.
    for y in range(0, 13):
        half = 6 if y < 4 else (7 if y < 9 else 8)
        depth = 5 if y < 8 else 6
        for x in range(-half, half + 1):
            for z in range(-depth, depth + 1):
                edge = abs(x) == half or abs(z) == depth or y == 0
                if not edge and y < 12:
                    continue
                # Open front V so the dark shirt and small neck V read.
                if z >= depth - 1 and abs(x) <= (1 if y < 8 else 2) and y >= 6:
                    continue
                # Slope the outer shoulder instead of a flat shelf.
                if y >= 12 and abs(x) >= 6:
                    continue
                if y >= 11 and abs(x) >= 8:
                    continue
                g.set(x, y, z, COAT)

    # Lapels and silver studs.
    for y, xl, xr in ((5, -3, 3), (8, -4, 4), (11, -5, 5)):
        g.set(xl, y, 6, SILVER)
        g.set(xr, y, 6, SILVER)
    for y in range(4, 12):
        g.set(-3 - (y // 4), y, 6, COAT)
        g.set(3 + (y // 4), y, 6, COAT)

    # High standing collar that frames the neck without covering the chin.
    g.fill_box(-5, 12, -5, 5, 14, -3, COLLAR)
    g.fill_box(-5, 12, -5, -3, 14, 3, COLLAR)
    g.fill_box(3, 12, -5, 5, 14, 3, COLLAR)
    g.fill_box(-4, 12, 3, -2, 14, 4, COLLAR)
    g.fill_box(2, 12, 3, 4, 14, 4, COLLAR)

    # Belt, rectangular buckle, hip studs, back studs.
    g.fill_box(-7, 0, -6, 7, 2, 6, BELT)
    g.fill_box(-2, 0, 6, 2, 2, 7, BUCKLE)
    g.set(-2, 0, 7, SILVER)
    g.set(2, 0, 7, SILVER)
    g.set(-2, 2, 7, SILVER)
    g.set(2, 2, 7, SILVER)
    g.set(-1, 1, 7, BELT)
    g.set(0, 1, 7, BELT)
    g.set(1, 1, 7, BELT)
    for x in (-5, 5):
        g.set(x, 1, 6, SILVER)
        g.set(x, 1, -6, SILVER)
    g.set(-2, 1, -6, SILVER)
    g.set(2, 1, -6, SILVER)

    # Sloped shoulder caps that roll into the sleeves.
    g.fill_box(-10, 9, -4, -7, 12, 4, COAT)
    g.fill_box(7, 9, -4, 10, 12, 4, COAT)
    g.fill_box(-11, 8, -3, -8, 10, 3, COAT)
    g.fill_box(8, 8, -3, 11, 10, 3, COAT)

    return g, (0.0, 0.0, 0.0)


def sculpt_coat_back():
    g = VoxelGrid()
    hem = -20
    for y in range(hem, 1):
        t = (-y) / 20.0
        width = 6 + int(round(t * 9))  # waist 13, hem 31
        depth_back = -6 - int(round(t * 4))
        local_hem_base = hem + 1
        for x in range(-width, width + 1):
            if abs(x) <= 1 and y < -5:
                continue  # clean center back slit
            jag = (abs(x) * 2 + hash2(x, 0, 2, 4)) % 4
            if y < local_hem_base + jag - (2 if abs(x) > width - 2 else 0):
                continue
            fold = 1 if (x % 3 == 0) else 0
            for z in range(depth_back - fold, depth_back + 3):
                g.set(x, y, z, COAT)
        # Side wrap so the flare reads in left/right views.
        for s in (-1, 1):
            x = s * width
            for z in range(depth_back, 2):
                if y >= hem + 2 + (hash2(x, 0, z, 5) % 3):
                    g.set(x, y, z, COAT)
    return g, (0.0, 0.0, 0.0)


def sculpt_coat_side(sign):
    g = VoxelGrid()
    hem = -19
    for y in range(hem, 1):
        t = (-y) / 19.0
        x_inner = sign * 6
        x_outer = sign * (8 + int(round(t * 8)))
        xa, xb = sorted((x_inner, x_outer))
        z_front = 2
        z_back = -6 - int(round(t * 3))
        jag = 1 + (hash2(int(x_outer), 1, sign, 6) % 3)
        if y < hem + jag:
            continue
        for x in range(xa, xb + 1):
            local_hem = hem + ((abs(x) + hash2(x, 1, sign, 6)) % 4)
            if y < local_hem:
                continue
            for z in range(z_back, z_front + 1):
                if z >= z_front - 1 or z <= z_back + 1 or x in (xa, xb):
                    g.set(x, y, z, COAT)
    return g, (0.0, 0.0, 0.0)


def sculpt_arm(sign):
    """Shoulder pivot at origin. Thick sleeve, ~10 deg outward lean, bent elbow."""
    g = VoxelGrid()
    g.fill_box(-3, -2, -3, 3, 1, 3, COAT)
    for y in range(-13, 0):
        t = (-y) / 13.0
        cx = int(round(sign * (0.4 + t * 1.6)))
        g.fill_box(cx - 3, y, -3, cx + 3, y, 3, COAT)
    # Elbow step, then forearm angled slightly forward.
    for y in range(-23, -13):
        t = (-y - 13) / 10.0
        cx = int(round(sign * (2.0 + t * 0.4)))
        cz = int(round(0.4 + t * 2.0))
        g.fill_box(cx - 3, y, cz - 3, cx + 3, y, cz + 3, COAT)
    cuff_x = int(round(sign * 2.4))
    g.fill_box(cuff_x - 3, -24, 0, cuff_x + 3, -23, 5, COAT)
    g.set(cuff_x + sign * 3, -23, 3, SILVER)
    g.fill_box(cuff_x - 2, -26, 1, cuff_x + 2, -25, 4, WRIST)
    g.fill_box(cuff_x - 2, -29, 1, cuff_x + 2, -26, 5, GLOVE)
    g.fill_box(cuff_x - 1, -30, 2, cuff_x + 2, -28, 6, GLOVE)
    return g, (0.0, 0.0, 0.0)


def sculpt_leg(sign):
    g = VoxelGrid()
    # Hip pivot at y=0, sole at y=-HIP_Y so assembled feet sit on the ground plane.
    sole = -HIP_Y
    for y in range(sole + 9, 1):
        g.fill_box(-3, y, -3, 3, y, 3, TROUSER)
    # Ankle cuff and chunky boot with a forward toe.
    g.fill_box(-3, sole + 6, -3, 3, sole + 9, 4, BOOT)
    g.fill_box(-4, sole + 7, -3, 4, sole + 8, 4, BOOT)
    g.fill_box(-3, sole + 2, -3, 3, sole + 6, 5, BOOT)
    g.fill_box(-3, sole + 2, 5, 3, sole + 5, 8, BOOT)
    g.fill_box(-3, sole + 1, -3, 3, sole + 2, 8, BOOT)
    g.fill_box(-3, sole, -3, 3, sole + 1, 9, SOLE)
    g.set(0, sole + 5, 6, SILVER)
    return g, (0.0, 0.0, 0.0)


def sculpt_katana():
    g = VoxelGrid()
    # Hilt above the left shoulder, saya down to the right hip.
    start = np.array([-10.4, 22.0, -10.0])
    end = np.array([11.6, -12.4, -12.2])
    axis = end - start
    length = float(np.linalg.norm(axis))

    def stamp_segment(t0, t1, radius, mat):
        steps = max(2, int((t1 - t0) * length * 2.4))
        for i in range(steps + 1):
            t = t0 + (t1 - t0) * (i / float(steps))
            p = start + axis * t
            g.fill_ellipsoid(p[0], p[1], p[2], radius, radius, radius, mat)

    stamp_segment(0.00, 0.045, 1.35, GOLD)
    stamp_segment(0.045, 0.27, 1.15, TSUKA)
    stamp_segment(0.27, 0.325, 2.15, GOLD)
    stamp_segment(0.325, 0.36, 1.4, GOLD)
    stamp_segment(0.36, 0.97, 1.2, SAYA)
    stamp_segment(0.97, 1.00, 1.05, GOLD)
    return g, (0.0, 0.0, 0.0)


PARTS = {
    "PlayerHead": (sculpt_head, "head"),
    "PlayerTorso": (sculpt_torso, "torso"),
    "PlayerCoatBack": (sculpt_coat_back, "coatBack"),
    "PlayerCoatLeft": (lambda: sculpt_coat_side(-1), "coatLeft"),
    "PlayerCoatRight": (lambda: sculpt_coat_side(1), "coatRight"),
    "PlayerArmLeft": (lambda: sculpt_arm(-1), "armLeft"),
    "PlayerArmRight": (lambda: sculpt_arm(1), "armRight"),
    "PlayerLegLeft": (lambda: sculpt_leg(-1), "legLeft"),
    "PlayerLegRight": (lambda: sculpt_leg(1), "legRight"),
    "PlayerKatana": (sculpt_katana, "katana"),
}

# Local assembly before the uniform world-height fit.
# Hip/waist/neck values are in unfitted local units (voxels * VOX).
BASE_ASSEMBLY = {
    "PlayerTorso": {"pos": (0.0, HIP_Y * VOX, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerHead": {"pos": (0.0, NECK_Y * VOX, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerCoatBack": {"pos": (0.0, WAIST_Y * VOX, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerCoatLeft": {"pos": (0.0, WAIST_Y * VOX, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerCoatRight": {"pos": (0.0, WAIST_Y * VOX, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerArmLeft": {"pos": (-SHOULDER_X * VOX, SHOULDER_Y * VOX, 0.0), "rot": (0.0, 0.0, 10.0)},
    "PlayerArmRight": {"pos": (SHOULDER_X * VOX, SHOULDER_Y * VOX, 0.0), "rot": (0.0, 0.0, -10.0)},
    "PlayerLegLeft": {"pos": (-HIP_X * VOX, HIP_Y * VOX, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerLegRight": {"pos": (HIP_X * VOX, HIP_Y * VOX, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerKatana": {"pos": (0.0, HIP_Y * VOX, 0.0), "rot": (0.0, 0.0, 0.0)},
}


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


def fit_meshes_to_world_height(meshes):
    ymin, ymax = assembled_y_extents(meshes, BASE_ASSEMBLY)
    local_height = ymax - ymin
    world_height = local_height * PLAYER_WORLD_SCALE
    scale = TARGET_WORLD_HEIGHT / world_height
    fitted = {}
    for name, (verts, norms, uvs, faces) in meshes.items():
        scaled = [(x * scale, y * scale, z * scale) for x, y, z in verts]
        fitted[name] = (scaled, norms, uvs, faces)
    print(
        f"fit: local {local_height:.4f} world {world_height:.4f} "
        f"-> scale {scale:.6f} target world {TARGET_WORLD_HEIGHT:.2f}"
    )
    return fitted, scale


ASSEMBLY = dict(BASE_ASSEMBLY)


def assemble(meshes):
    tris = []
    for name, (verts, norms, uvs, faces) in meshes.items():
        xf = ASSEMBLY[name]
        r = rot_matrix(*xf["rot"])
        p = np.array(xf["pos"], dtype=np.float64)
        v = np.array(verts, dtype=np.float64)
        n = np.array(norms, dtype=np.float64)
        vt = np.array(uvs, dtype=np.float64)
        v = v @ r.T + p
        n = n @ r.T
        for a, b, c in faces:
            tris.append((v[a - 1], v[b - 1], v[c - 1], n[a - 1], vt[a - 1], vt[b - 1], vt[c - 1]))
    return tris


def render_view(tris, skin, eye, target, out_path, size=(720, 960), ortho=True):
    w, h = size
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (226, 228, 232)
    zbuf = np.full((h, w), 1e9, dtype=np.float64)

    eye = np.array(eye, dtype=np.float64)
    target = np.array(target, dtype=np.float64)
    forward = target - eye
    forward /= np.linalg.norm(forward)
    up = np.array([0.0, 1.0, 0.0])
    if abs(float(forward[1])) > 0.92:
        up = np.array([0.0, 0.0, -1.0 if forward[1] < 0 else 1.0])
    right = np.cross(forward, up)
    if np.linalg.norm(right) < 1e-6:
        right = np.array([1.0, 0.0, 0.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    up /= np.linalg.norm(up)

    light = np.array([0.35, 0.82, 0.45], dtype=np.float64)
    light /= np.linalg.norm(light)
    fill = np.array([-0.45, 0.25, 0.35], dtype=np.float64)
    fill /= np.linalg.norm(fill)
    skin_px = np.array(skin, dtype=np.uint8)

    # Orthographic framing sized to the character.
    ortho_h = 2.55
    ortho_w = ortho_h * (w / float(h))

    def project(p):
        rel = p - eye
        cx = np.dot(rel, right)
        cy = np.dot(rel, up)
        cz = np.dot(rel, forward)
        if cz <= 0.05:
            return None
        if ortho:
            sx = (cx / ortho_w + 0.5) * (w - 1)
            sy = (0.5 - cy / ortho_h) * (h - 1)
            return sx, sy, cz
        fov = 28.0
        aspect = w / float(h)
        f = 1.0 / math.tan(math.radians(fov) * 0.5)
        ndc_x = (cx * f / aspect) / cz
        ndc_y = (cy * f) / cz
        sx = (ndc_x * 0.5 + 0.5) * (w - 1)
        sy = (1.0 - (ndc_y * 0.5 + 0.5)) * (h - 1)
        return sx, sy, cz

    for v0, v1, v2, n, uv0, uv1, uv2 in tris:
        p0 = project(v0)
        p1 = project(v1)
        p2 = project(v2)
        if p0 is None or p1 is None or p2 is None:
            continue
        xs = [p0[0], p1[0], p2[0]]
        ys = [p0[1], p1[1], p2[1]]
        minx = max(0, int(math.floor(min(xs))))
        maxx = min(w - 1, int(math.ceil(max(xs))))
        miny = max(0, int(math.floor(min(ys))))
        maxy = min(h - 1, int(math.ceil(max(ys))))
        if minx > maxx or miny > maxy:
            continue
        area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1])
        if abs(area) < 1e-8:
            continue
        ndotl = max(0.0, float(np.dot(n, light)))
        ndotf = max(0.0, float(np.dot(n, fill)))
        shade = 0.34 + 0.52 * ndotl + 0.18 * ndotf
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
                tx = int(min(TEX - 1, max(0, math.floor(u * TEX))))
                ty = int(min(TEX - 1, max(0, math.floor((1.0 - v) * TEX))))
                col = skin_px[ty, tx]
                if col[3] < 16:
                    continue
                zbuf[y, x] = z
                img[y, x, 0] = min(255, int(col[0] * shade))
                img[y, x, 1] = min(255, int(col[1] * shade))
                img[y, x, 2] = min(255, int(col[2] * shade))

    Image.fromarray(img, "RGB").save(out_path)
    print("wrote", out_path)


def render_previews(meshes):
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    skin = Image.open(SKIN_PATH).convert("RGBA")
    tris = assemble(meshes)
    ys = [v[1] for tri in tris for v in tri[:3]]
    cy = 0.5 * (min(ys) + max(ys))
    views = {
        "01_front": ((0.0, cy, 4.2), (0.0, cy, 0.0), (640, 860)),
        "02_left": ((-4.2, cy, 0.0), (0.0, cy, 0.0), (640, 860)),
        "03_back": ((0.0, cy, -4.2), (0.0, cy, 0.0), (640, 860)),
        "04_right": ((4.2, cy, 0.0), (0.0, cy, 0.0), (640, 860)),
        "05_top": ((0.0, cy + 3.4, 0.02), (0.0, cy, 0.0), (640, 640)),
        "06_bottom": ((0.0, cy - 3.4, 0.02), (0.0, cy, 0.0), (640, 640)),
        "07_three_quarter_back": ((-2.8, cy + 0.55, -3.4), (0.0, cy, 0.0), (640, 860)),
        "head_front": ((0.0, cy + 0.62, 2.0), (0.0, cy + 0.58, 0.0), (520, 520)),
    }
    for name, (eye, target, size) in views.items():
        ortho = name != "07_three_quarter_back" and name != "head_front"
        render_view(tris, skin, eye, target, os.path.join(PREVIEW_DIR, f"{name}.png"), size=size, ortho=ortho)

    # 7-view composite matching the approved sheets.
    tiles = [
        Image.open(os.path.join(PREVIEW_DIR, "01_front.png")).resize((280, 376)),
        Image.open(os.path.join(PREVIEW_DIR, "02_left.png")).resize((280, 376)),
        Image.open(os.path.join(PREVIEW_DIR, "03_back.png")).resize((280, 376)),
        Image.open(os.path.join(PREVIEW_DIR, "04_right.png")).resize((280, 376)),
    ]
    sheet1 = Image.new("RGB", (1120, 400), (226, 228, 232))
    for i, tile in enumerate(tiles):
        sheet1.paste(tile, (i * 280, 8))
    sheet1.save(os.path.join(PREVIEW_DIR, "turnaround_4views.png"))

    tiles2 = [
        Image.open(os.path.join(PREVIEW_DIR, "05_top.png")).resize((300, 300)),
        Image.open(os.path.join(PREVIEW_DIR, "06_bottom.png")).resize((300, 300)),
        Image.open(os.path.join(PREVIEW_DIR, "07_three_quarter_back.png")).resize((260, 350)),
    ]
    sheet2 = Image.new("RGB", (900, 370), (226, 228, 232))
    sheet2.paste(tiles2[0], (10, 30))
    sheet2.paste(tiles2[1], (320, 30))
    sheet2.paste(tiles2[2], (630, 10))
    sheet2.save(os.path.join(PREVIEW_DIR, "turnaround_top_bottom.png"))
    print("wrote composite sheets")


def write_fit_constants(scale):
    path = os.path.join(ROOT, "tools", "player_fit_constants.txt")
    hip = HIP_Y * VOX * scale
    waist = WAIST_Y * VOX * scale
    shoulder_y = SHOULDER_Y * VOX * scale
    neck = NECK_Y * VOX * scale
    shoulder_x = SHOULDER_X * VOX * scale
    hip_x = HIP_X * VOX * scale
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"FitScale {scale:.6f}\n")
        f.write(f"HipY {hip:.6f}\n")
        f.write(f"WaistY {waist:.6f}\n")
        f.write(f"ShoulderY {shoulder_y:.6f}\n")
        f.write(f"NeckY {neck:.6f}\n")
        f.write(f"ShoulderX {shoulder_x:.6f}\n")
        f.write(f"HipX {hip_x:.6f}\n")
        f.write("ArmZ 10.0\n")
    print("wrote", path)


def build_all():
    os.makedirs(OUT_DIR, exist_ok=True)
    raw = {}
    for name, (fn, part) in PARTS.items():
        grid, origin = fn()
        verts, norms, uvs, faces = extract_mesh(grid, part, origin)
        raw[name] = (verts, norms, uvs, faces)
        print(f"{name}: voxels={len(grid.v)} verts={len(verts)} tris={len(faces)} bounds={grid.bounds()}")

    meshes, scale = fit_meshes_to_world_height(raw)
    for name, (verts, norms, uvs, faces) in meshes.items():
        write_obj(os.path.join(OUT_DIR, name + ".obj"), name, verts, norms, uvs, faces)

    global ASSEMBLY
    ASSEMBLY = {}
    for name, xf in BASE_ASSEMBLY.items():
        px, py, pz = xf["pos"]
        ASSEMBLY[name] = {"pos": (px * scale, py * scale, pz * scale), "rot": xf["rot"]}
    ymin, ymax = assembled_y_extents(meshes, ASSEMBLY)
    print(f"fitted local height {ymax - ymin:.4f} world {(ymax - ymin) * PLAYER_WORLD_SCALE:.4f}")
    write_fit_constants(scale)
    return meshes, scale


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    meshes, _ = build_all()
    if args.preview:
        render_previews(meshes)


if __name__ == "__main__":
    main()
