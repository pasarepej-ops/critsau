#!/usr/bin/env python3
"""Offline semi-voxel sculptor for the player character meshes.

Builds watertight, face-culled Wavefront OBJ assets with per-face normals and
UVs mapped onto Assets/Resources/Textures/PlayerSkin128.png.

Unity ignores this script because it lives outside Assets/.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import os
from collections import defaultdict

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Models", "Player")
SKIN_PATH = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Textures", "PlayerSkin128.png")
PREVIEW_DIR = "/tmp/player_previews"

VOX = 0.02
TEX = 128.0

# World fit: blocks are 1x1x1, the player transform is scaled to 0.8.
# Target a rest height of 1.84 world blocks, strictly under 2.0.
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

# Atlas islands in pixel space (x, y, w, h), image Y grows downward.
UV = {
    "head_front": (12, 12, 10, 10),
    "head_right": (2, 12, 10, 10),
    "head_left": (22, 12, 10, 10),
    "head_back": (32, 12, 10, 10),
    "head_top": (12, 2, 10, 10),
    "head_bottom": (22, 2, 10, 10),
    "hair": (46, 12, 10, 10),
    "hair_top": (56, 2, 10, 10),
    "hair_noise": (8, 26, 20, 6),
    "shirt_front": (8, 32, 10, 14),
    "shirt_side": (2, 32, 6, 14),
    "shirt_back": (24, 32, 10, 14),
    "coat_front": (48, 34, 12, 14),
    "coat_side": (40, 34, 8, 14),
    "coat_back": (68, 34, 12, 14),
    "coat_noise": (52, 26, 20, 8),
    "coat_tail_l": (84, 34, 10, 12),
    "coat_tail_r": (102, 34, 22, 12),
    "arm_r": (6, 58, 4, 14),
    "arm_l": (28, 58, 4, 14),
    "leg_r": (53, 59, 5, 14),
    "leg_l": (79, 59, 5, 14),
    "katana": (2, 82, 10, 26),
}

# Known accent pixels (center samples).
PIX = {
    "skin": (16, 18),
    "skin_shadow": (12, 21),
    "hair": (50, 16),
    "hair_hi": (58, 6),
    "shirt": (12, 38),
    "shirt_v": (12, 32),
    "silver": (12, 35),
    "buckle": (12, 43),
    "belt": (10, 43),
    "coat": (50, 40),
    "coat_lapel": (51, 37),
    "coat_dark": (42, 40),
    "glove": (8, 70),
    "wrist": (8, 69),
    "cuff": (8, 67),
    "trouser": (55, 63),
    "boot": (55, 69),
    "boot_stud": (54, 69),
    "sole": (55, 72),
    "tsuka": (6, 87),
    "tsuka_wrap": (5, 85),
    "gold": (6, 84),
    "saya": (6, 100),
    "saya_tip": (6, 107),
    "pommel": (6, 82),
}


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


def snap_opaque(px, py, island=None):
    """Keep UV samples on fully opaque atlas pixels."""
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
    if best is None:
        # Fall back to a known opaque coat pixel rather than a transparent hole.
        return PIX["coat"]
    return best


def px_uv(px, py):
    px, py = snap_opaque(px, py)
    return ((px + 0.5) / TEX, 1.0 - (py + 0.5) / TEX)


def clamp_island(px, py, island):
    x, y, w, h = island
    px = min(max(px, x), x + w - 1)
    py = min(max(py, y), y + h - 1)
    return px, py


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

    def fill_cylinder_y(self, cx, cz, y0, y1, rx, rz, mat, overwrite=True):
        ya, yb = sorted((int(math.floor(y0)), int(math.floor(y1))))
        for y in range(ya, yb + 1):
            self.fill_ellipsoid(cx, y + 0.5, cz, rx, 0.6, rz, mat, overwrite)

    def stamp_lock(self, points, r0, r1, mat):
        """Stamp a thick tapered hair lock along a polyline of voxel centers."""
        if len(points) < 2:
            return
        samples = []
        for i in range(len(points) - 1):
            ax, ay, az = points[i]
            bx, by, bz = points[i + 1]
            dist = math.sqrt((bx - ax) ** 2 + (by - ay) ** 2 + (bz - az) ** 2)
            steps = max(2, int(math.ceil(dist * 2.2)))
            for s in range(steps):
                t = s / float(steps)
                samples.append((ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t))
        samples.append(points[-1])
        last = max(1, len(samples) - 1)
        for i, (cx, cy, cz) in enumerate(samples):
            t = i / float(last)
            # Keep the lock chunky through the first half, then taper to a crisp tip.
            ease = t * t
            r = r0 + (r1 - r0) * ease
            self.fill_ellipsoid(cx, cy, cz, r, r * 0.92, r, mat, overwrite=True)

    def bounds(self):
        xs = [p[0] for p in self.v]
        ys = [p[1] for p in self.v]
        zs = [p[2] for p in self.v]
        return min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)


# Face axes: outward normal, and corner offsets in right-handed CCW order when
# viewed from outside. Unity's OBJ importer negates X and converts winding, so
# the file itself must keep this outward CCW order.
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


def pick_pixel(island, x, y, z, salt=0):
    ix, iy, iw, ih = island
    h = hash2(x, y, z, salt)
    px = ix + (h % iw)
    py = iy + ((h // 7) % ih)
    return px, py


def face_uvs(mat, nx, ny, nz, corners_vox, part, grid_bounds):
    """Return 4 UV pairs for a voxel face."""
    xs = [c[0] for c in corners_vox]
    ys = [c[1] for c in corners_vox]
    zs = [c[2] for c in corners_vox]
    cx = sum(xs) / 4.0
    cy = sum(ys) / 4.0
    cz = sum(zs) / 4.0
    minx, miny, minz, maxx, maxy, maxz = grid_bounds

    def project_island(island, u_axis, v_axis, u_min, u_max, v_min, v_max, flip_u=False):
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
            px, py = snap_opaque(px, py, island)
            uvs.append(((px + 0.5) / TEX, 1.0 - (py + 0.5) / TEX))
        return uvs

    # Head face projection so eyes/mouth land on the sculpted front.
    if part == "head" and mat == SKIN and nz > 0:
        # Tight face window so eyes/mouth stay readable on the sculpted front.
        return project_island(UV["head_front"], "x", "y", -6.5, 6.5, 5.0, 17.5, flip_u=True)
    if part == "head" and mat == SKIN and nz < 0:
        return project_island(UV["head_back"], "x", "y", -7.0, 7.0, 4.0, 20.0, flip_u=False)
    if part == "head" and mat == SKIN and nx > 0:
        return project_island(UV["head_right"], "z", "y", -7.0, 7.0, 4.0, 20.0, flip_u=True)
    if part == "head" and mat == SKIN and nx < 0:
        return project_island(UV["head_left"], "z", "y", -7.0, 7.0, 4.0, 20.0, flip_u=False)
    if part == "head" and mat == SKIN and ny > 0:
        return project_island(UV["head_top"], "x", "z", -7.0, 7.0, -7.0, 7.0, flip_u=True)

    if mat == HAIR:
        island = UV["hair_top"] if ny > 0 else UV["hair"]
        px, py = pick_pixel(island, int(cx), int(cy), int(cz), 3)
        px, py = snap_opaque(px, py, island)
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == SKIN:
        px, py = PIX["skin"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == WRIST:
        px, py = PIX["wrist"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == BUCKLE:
        px, py = PIX["buckle"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == SILVER:
        px, py = PIX["silver"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == GOLD:
        px, py = PIX["gold"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == BELT:
        px, py = PIX["belt"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == GLOVE:
        px, py = PIX["glove"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == SOLE:
        px, py = PIX["sole"]
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == TSUKA:
        # Diamond wrap: alternate silver / dark along the hilt.
        wrap = (int(cy) + int(cx) + int(cz)) & 1
        px, py = PIX["tsuka_wrap"] if wrap else PIX["tsuka"]
        if wrap:
            px, py = 5, 85
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == SAYA:
        island = (2, 93, 10, 14)
        px, py = pick_pixel(island, int(cx), int(cy), int(cz), 4)
        px, py = snap_opaque(px, py, island)
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == SHIRT or mat == LINING:
        if nz > 0:
            return project_island(UV["shirt_front"], "x", "y", minx, maxx + 1, miny, maxy + 1, flip_u=True)
        if nz < 0:
            return project_island(UV["shirt_back"], "x", "y", minx, maxx + 1, miny, maxy + 1, flip_u=False)
        island = UV["shirt_side"]
        px, py = pick_pixel(island, int(cx), int(cy), int(cz), 5)
        px, py = snap_opaque(px, py, island)
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat in (COAT, COLLAR):
        # coat_front has a transparent open-jacket gap. Solid sculpted cloth
        # must sample opaque fabric only; the opening is geometry, not alpha.
        island = UV["coat_noise"]
        px, py = pick_pixel(island, int(cx), int(cy), int(cz), 6)
        if int(cx) % 3 == 0:
            px, py = pick_pixel(UV["coat_side"], int(cx), int(cy), int(cz), 8)
            px, py = snap_opaque(px, py, UV["coat_side"])
        else:
            px, py = snap_opaque(px, py, island)
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == TROUSER:
        island = UV["leg_r"] if part.endswith("right") or part.endswith("Right") else UV["leg_l"]
        # Keep to the upper trouser band of the island.
        band = (island[0], island[1], island[2], 8)
        px, py = pick_pixel(band, int(cx), int(cy), int(cz), 2)
        px, py = snap_opaque(px, py, band)
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    if mat == BOOT:
        island = UV["leg_r"] if "Right" in part or part.endswith("right") else UV["leg_l"]
        band = (island[0], island[1] + 9, island[2], 4)
        px, py = pick_pixel(band, int(cx), int(cy), int(cz), 1)
        if nz > 0 and (int(cy) % 3 == 0):
            px, py = PIX["boot_stud"]
        px, py = snap_opaque(px, py, island)
        u, v = px_uv(px, py)
        return [(u, v)] * 4

    px, py = PIX["coat"]
    u, v = px_uv(px, py)
    return [(u, v)] * 4


def extract_mesh(grid: VoxelGrid, part: str, origin_vox=(0.0, 0.0, 0.0)):
    """Face-culled mesh. origin_vox is subtracted so the pivot sits at local 0."""
    ox, oy, oz = origin_vox
    bounds = grid.bounds()
    verts = []
    norms = []
    uvs = []
    faces = []

    neigh = {
        (1, 0, 0): True,
        (-1, 0, 0): True,
        (0, 1, 0): True,
        (0, -1, 0): True,
        (0, 0, 1): True,
        (0, 0, -1): True,
    }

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


def guid_for(rel_path):
    return hashlib.md5(("critsau-player-" + rel_path).encode("utf-8")).hexdigest()


FOLDER_META = """fileFormatVersion: 2
guid: {guid}
folderAsset: yes
DefaultImporter:
  externalObjects: {{}}
  userData: 
  assetBundleName: 
  assetBundleVariant: 
"""

MODEL_META = """fileFormatVersion: 2
guid: {guid}
ModelImporter:
  serializedVersion: 22200
  internalIDToNameTable: []
  externalObjects: {{}}
  materials:
    materialImportMode: 2
    materialName: 0
    materialSearch: 1
    materialLocation: 1
  animations:
    legacyGenerateAnimations: 4
    bakeSimulation: 0
    resampleCurves: 1
    optimizeGameObjects: 0
    removeConstantScaleCurves: 0
    motionNodeName: 
    animationImportErrors: 
    animationImportWarnings: 
    animationRetargetingWarnings: 
    animationDoRetargetingWarnings: 0
    importAnimatedCustomProperties: 0
    importConstraints: 0
    animationCompression: 1
    animationRotationError: 0.5
    animationPositionError: 0.5
    animationScaleError: 0.5
    animationWrapMode: 0
    extraExposedTransformPaths: []
    extraUserProperties: []
    clipAnimations: []
    isReadable: 1
  meshes:
    lODScreenPercentages: []
    globalScale: 1
    meshCompression: 0
    addColliders: 0
    useSRGBMaterialColor: 1
    sortHierarchyByName: 1
    importPhysicalCameras: 1
    importVisibility: 1
    importBlendShapes: 1
    importCameras: 1
    importLights: 1
    nodeNameCollisionStrategy: 1
    fileIdsGeneration: 2
    swapUVChannels: 0
    generateSecondaryUV: 0
    useFileUnits: 1
    keepQuads: 0
    weldVertices: 0
    bakeAxisConversion: 0
    preserveHierarchy: 0
    skinWeightsMode: 0
    maxBonesPerVertex: 4
    minBoneWeight: 0.001
    optimizeBones: 1
    meshOptimizationFlags: -1
    indexFormat: 0
    secondaryUVAngleDistortion: 8
    secondaryUVAreaDistortion: 15.000001
    secondaryUVHardAngle: 88
    secondaryUVMarginMethod: 1
    secondaryUVMinLightmapResolution: 40
    secondaryUVMinObjectScale: 1
    secondaryUVPackMargin: 4
    useFileScale: 1
    strictVertexDataChecks: 0
  tangentSpace:
    normalSmoothAngle: 0
    normalImportMode: 0
    tangentImportMode: 3
    normalCalculationMode: 4
    legacyComputeAllNormalsFromSmoothingGroupsWhenMeshHasBlendShapes: 0
    blendShapeNormalImportMode: 1
    normalSmoothingSource: 0
  referencedClips: []
  importAnimation: 0
  humanDescription:
    serializedVersion: 3
    human: []
    skeleton: []
    armTwist: 0.5
    foreArmTwist: 0.5
    upperLegTwist: 0.5
    legTwist: 0.5
    armStretch: 0.05
    legStretch: 0.05
    feetSpacing: 0
    globalScale: 1
    rootMotionBoneName: 
    hasTranslationDoF: 0
    hasExtraRoot: 0
    skeletonHasParents: 1
  lastHumanDescriptionAvatarSource: {{instanceID: 0}}
  autoGenerateAvatarMappingIfUnspecified: 1
  animationType: 0
  humanoidOversampling: 1
  avatarSetup: 0
  addHumanoidExtraRootOnlyWhenUsingAvatar: 1
  importBlendShapeDeformPercent: 1
  remapMaterialsIfMaterialImportModeIsNone: 0
  additionalBone: 0
  userData: 
  assetBundleName: 
  assetBundleVariant: 
"""


def write_meta(path, contents):
    with open(path, "w", encoding="utf-8") as f:
        f.write(contents)


def sculpt_head():
    g = VoxelGrid()
    # Neck
    g.fill_cylinder_y(0.0, 0.1, 0, 5, 2.7, 2.5, SKIN)
    # Jaw / chin taper — narrower at the chin, fuller at the cheeks.
    for y in range(4, 10):
        t = (y - 4) / 6.0
        rx = 3.6 + t * 2.6
        rz = 4.0 + t * 2.2
        cz = 0.8 + (1.0 - t) * 0.9
        g.fill_ellipsoid(0.0, y + 0.5, cz, rx, 0.8, rz, SKIN)
    # Cranium, slightly taller than wide.
    g.fill_ellipsoid(0.0, 13.6, 0.0, 6.8, 7.6, 6.6, SKIN)
    g.fill_ellipsoid(-4.2, 10.4, 2.2, 2.2, 2.5, 2.3, SKIN)
    g.fill_ellipsoid(4.2, 10.4, 2.2, 2.2, 2.5, 2.3, SKIN)
    g.fill_ellipsoid(0.0, 5.2, 4.6, 1.8, 1.5, 1.6, SKIN)
    # Small nose bridge so the profile is not a flat slab.
    g.fill_ellipsoid(0.0, 10.6, 6.4, 1.1, 1.6, 1.1, SKIN)

    def hair_cut(x, y, z):
        # Leave the face opening clear so bangs and sideburns frame the cheeks.
        if z >= 3.2 and 6 <= y <= 15 and abs(x) <= 5.2:
            return False
        return True

    # Compact crown so the swept locks stay readable instead of melting together.
    g.fill_ellipsoid(0.0, 15.0, -1.2, 7.4, 6.6, 6.8, HAIR, overwrite=True, cut=hair_cut)
    g.fill_ellipsoid(0.0, 16.2, -4.8, 6.6, 5.4, 5.0, HAIR)
    g.fill_ellipsoid(0.0, 18.8, -2.6, 5.8, 3.4, 4.6, HAIR)

    # Downward-angled bangs that frame the forehead and leave the eyes open.
    bangs = [
        [(-4.4, 17.6, 4.6), (-4.8, 16.2, 5.8), (-4.6, 15.0, 6.2)],
        [(-2.2, 18.2, 5.2), (-2.4, 16.6, 6.4), (-2.1, 15.2, 6.6)],
        [(0.0, 18.6, 5.4), (0.0, 16.8, 6.6), (0.0, 15.4, 6.7)],
        [(2.2, 18.2, 5.2), (2.4, 16.6, 6.4), (2.1, 15.2, 6.6)],
        [(4.4, 17.6, 4.6), (4.8, 16.2, 5.8), (4.6, 15.0, 6.2)],
    ]
    for lock in bangs:
        g.stamp_lock(lock, 1.7, 0.75, HAIR)

    # Neat sideburns framing the cheeks.
    g.stamp_lock([(-6.4, 15.2, 1.4), (-6.6, 12.4, 2.2), (-6.3, 9.4, 2.4)], 1.55, 0.8, HAIR)
    g.stamp_lock([(6.4, 15.2, 1.4), (6.6, 12.4, 2.2), (6.3, 9.4, 2.4)], 1.55, 0.8, HAIR)

    # Thick swept-back crown and side locks. Bases are 3-4 voxels wide and
    # taper to a 1-2 voxel tip. Direction is backward (-Z) and slightly up.
    locks = [
        [(0.0, 20.6, -0.6), (0.0, 22.0, -4.8), (0.0, 22.4, -9.2), (0.0, 21.6, -13.0)],
        [(-2.8, 20.2, -0.8), (-3.4, 21.6, -5.0), (-3.8, 21.8, -9.4), (-3.6, 21.0, -12.8)],
        [(2.8, 20.2, -0.8), (3.4, 21.6, -5.0), (3.8, 21.8, -9.4), (3.6, 21.0, -12.8)],
        [(-5.2, 18.8, -1.2), (-6.2, 19.8, -5.2), (-6.8, 19.8, -9.2), (-6.6, 19.0, -12.2)],
        [(5.2, 18.8, -1.2), (6.2, 19.8, -5.2), (6.8, 19.8, -9.2), (6.6, 19.0, -12.2)],
        [(-7.2, 16.6, -1.0), (-8.2, 17.2, -4.8), (-8.6, 16.8, -8.4), (-8.2, 16.0, -11.0)],
        [(7.2, 16.6, -1.0), (8.2, 17.2, -4.8), (8.6, 16.8, -8.4), (8.2, 16.0, -11.0)],
        [(0.0, 18.6, -5.4), (0.0, 19.4, -9.2), (0.0, 19.0, -12.6), (0.0, 18.2, -15.0)],
        [(-3.0, 17.8, -5.6), (-3.6, 18.4, -9.4), (-3.8, 17.8, -12.6), (-3.6, 17.0, -14.6)],
        [(3.0, 17.8, -5.6), (3.6, 18.4, -9.4), (3.8, 17.8, -12.6), (3.6, 17.0, -14.6)],
        [(-5.6, 16.2, -5.2), (-6.4, 16.4, -8.8), (-6.6, 15.6, -11.6), (-6.2, 14.8, -13.4)],
        [(5.6, 16.2, -5.2), (6.4, 16.4, -8.8), (6.6, 15.6, -11.6), (6.2, 14.8, -13.4)],
        [(-1.5, 21.2, 0.2), (-1.8, 22.6, -3.8), (-2.0, 22.8, -8.0), (-1.8, 22.0, -11.2)],
        [(1.5, 21.2, 0.2), (1.8, 22.6, -3.8), (2.0, 22.8, -8.0), (1.8, 22.0, -11.2)],
    ]
    for lock in locks:
        g.stamp_lock(lock, 1.75, 0.7, HAIR)

    return g, (0.0, 0.0, 0.0)


def sculpt_torso():
    g = VoxelGrid()
    # Slim V-taper inner shirt / body, pivot at waist (y=0). Taller anime torso.
    for y in range(0, 33):
        t = y / 32.0
        rx = 5.6 + t * 3.6  # waist -> shoulders
        rz = 3.7 + t * 1.4
        g.fill_ellipsoid(0.0, y + 0.5, 0.0, rx, 0.7, rz, SHIRT)

    # Open V-neck: carve a V of shirt and paint pale chest.
    for y in range(20, 33):
        half = max(0, (y - 20) // 2)
        for x in range(-half, half + 1):
            for z in range(3, 8):
                if g.occupied(x, y, z) and g.get(x, y, z) == SHIRT:
                    if abs(x) <= max(0, half - 1) and z >= 4:
                        g.set(x, y, z, SKIN)
                    else:
                        g.set(x, y, z, SHIRT)
    g.fill_cylinder_y(0.0, 0.1, 31, 37, 2.7, 2.5, SKIN)

    for y in (22, 26, 30):
        g.set(0, y, 5, SILVER)
        g.set(0, y, 6, SILVER)

    # Tailored coat shell, slightly larger than the shirt, open at the front V.
    for y in range(1, 33):
        t = y / 32.0
        rx = 6.5 + t * 4.0
        rz = 4.5 + t * 1.6
        for z in range(int(-rz) - 1, int(rz) + 2):
            for x in range(int(-rx) - 1, int(rx) + 2):
                nx = x / max(rx, 0.1)
                nz = z / max(rz, 0.1)
                if nx * nx + nz * nz <= 1.05:
                    inner = ((x / max(rx - 1.25, 0.1)) ** 2 + (z / max(rz - 1.15, 0.1)) ** 2) < 1.0
                    if inner and y < 31:
                        continue
                    if z > 2 and abs(x) < (1.0 + (y - 1) * 0.13) and y > 8:
                        continue
                    g.set(x, y, z, COAT)

    # Sculpted lapels folding outward.
    for y in range(13, 32):
        t = (y - 13) / 19.0
        x_l = -2 - int(t * 4.2)
        x_r = 2 + int(t * 4.2)
        z = 5 + int(t * 1.3)
        g.fill_box(x_l - 1, y, z, x_l + 1, y, z + 1, COAT)
        g.fill_box(x_r - 1, y, z, x_r + 1, y, z + 1, COAT)
        if y in (17, 23, 29):
            g.set(x_l, y, z + 1, SILVER)
            g.set(x_r, y, z + 1, SILVER)

    # High popped collar wrapping back and sides of the neck.
    for y in range(31, 41):
        rise = y - 31
        for a in range(0, 360, 7):
            rad = math.radians(a)
            if 58 < a < 122:
                continue
            rx = 5.0 + rise * 0.16
            rz = 4.4 + rise * 0.24
            x = int(round(math.cos(rad) * rx))
            z = int(round(math.sin(rad) * rz)) - 1
            g.set(x, y, z, COLLAR)
            g.set(x, y, z - 1, COLLAR)
            if rise > 2:
                g.set(int(round(math.cos(rad) * (rx + 0.9))), y, int(round(math.sin(rad) * (rz + 0.9))) - 1, COLLAR)
    g.fill_box(-6, 34, 1, -3.5, 41, 4, COLLAR)
    g.fill_box(3.5, 34, 1, 6, 41, 4, COLLAR)
    g.fill_box(-5, 38, -7, 5, 42, -3, COLLAR)

    # Raised 3D waist belt.
    for y in range(0, 3):
        g.fill_ellipsoid(0.0, y + 0.5, 0.0, 7.3, 0.7, 5.3, BELT)
    g.fill_box(-2, 0, 5, 2, 2, 7, BUCKLE)
    g.set(0, 1, 7, SILVER)
    for x in (-5, -3, 3, 5):
        g.set(x, 1, 5, SILVER)
        g.set(x, 1, -5, SILVER)

    g.fill_ellipsoid(-8.6, 30.4, 0.0, 2.3, 2.2, 3.2, COAT)
    g.fill_ellipsoid(8.6, 30.4, 0.0, 2.3, 2.2, 3.2, COAT)

    return g, (0.0, 0.0, 0.0)


def sculpt_coat_back():
    g = VoxelGrid()
    # Pivot at waist, hangs downward (negative Y).
    for y in range(-42, 1):
        t = (-y) / 42.0
        width = 7.6 + t * 8.2
        depth_back = -5.0 - t * 3.6
        for x in range(int(-width), int(width) + 1):
            fold = 1.3 * math.sin(x * 0.78)
            z0 = int(depth_back + fold)
            z1 = z0 + 2
            local_hem = -42 + ((abs(x) * 3 + hash2(x, 0, 2, 4)) % 6) - (3 if abs(x) > width - 2 else 0)
            if y < local_hem:
                continue
            for z in range(z0, z1 + 1):
                g.set(x, y, z, COAT)
        for s in (-1, 1):
            x = int(s * width)
            for z in range(int(depth_back), 2):
                local_hem = -40 + (hash2(x, 0, z, 5) % 5)
                if y >= local_hem:
                    g.set(x, y, z, COAT)
                    g.set(x - s, y, z, COAT)
    return g, (0.0, 0.0, 0.0)


def sculpt_coat_side(sign):
    g = VoxelGrid()
    # sign -1 left, +1 right. Flare outward away from the legs.
    for y in range(-41, 1):
        t = (-y) / 41.0
        x_inner = sign * (5.6 + t * 1.4)
        x_outer = sign * (8.4 + t * 9.2)
        xa, xb = sorted((int(x_inner), int(x_outer)))
        z_front = 3.2 + t * 2.4
        z_back = -4.8 - t * 3.4
        for x in range(xa, xb + 1):
            fold = 0.9 * math.sin((x * sign) * 0.9 + y * 0.05)
            local_hem = -41 + ((abs(x) + hash2(x, 1, sign, 6)) % 6)
            if y < local_hem:
                continue
            for z in range(int(z_back + fold), int(z_front) + 1):
                # hollow-ish coat panel, 2 voxels thick on the outer shell
                if z > z_front - 2 or z < z_back + 2 or x in (xa, xb, xa + 1, xb - 1):
                    g.set(x, y, z, COAT)
    return g, (0.0, 0.0, 0.0)


def sculpt_arm(sign):
    g = VoxelGrid()
    # Pivot at shoulder. Arm hangs down (-Y). sign -1 left, +1 right.
    # Slight outward rest pose.
    for y in range(-18, 1):
        t = (-y) / 18.0
        cx = sign * (0.2 + t * 0.7)
        cz = 0.15 + t * 0.25
        rx = 1.85 - t * 0.22
        rz = 1.8 - t * 0.18
        g.fill_ellipsoid(cx, y + 0.5, cz, rx, 0.72, rz, COAT)
    # Elbow bend
    for y in range(-31, -17):
        t = (-y - 18) / 13.0
        cx = sign * (0.9 + t * 0.25)
        cz = 0.45 + t * 1.7
        rx = 1.65 - t * 0.18
        rz = 1.6 - t * 0.15
        g.fill_ellipsoid(cx, y + 0.5, cz, rx, 0.72, rz, COAT)
    g.fill_ellipsoid(sign * 1.1, -31.4, 2.1, 2.05, 1.35, 2.0, COAT)
    g.set(int(sign * 1.1) + sign * 2, -31, 2, SILVER)
    g.set(int(sign * 1.1), -31, 4, SILVER)
    g.set(int(sign * 1.1) - sign, -31, 2, SILVER)
    g.fill_ellipsoid(sign * 1.1, -33.0, 2.2, 1.45, 0.7, 1.4, WRIST)
    g.fill_ellipsoid(sign * 1.1, -35.2, 2.4, 1.55, 1.8, 1.5, GLOVE)
    g.fill_ellipsoid(sign * 1.1, -37.0, 2.9, 1.25, 1.2, 1.4, GLOVE)
    g.fill_ellipsoid(sign * 0.15, -35.4, 3.2, 0.85, 1.15, 0.95, GLOVE)
    return g, (0.0, 0.0, 0.0)


def sculpt_leg(sign):
    g = VoxelGrid()
    # Pivot at hip, hangs down. Feet near y=-39 voxels (~0.78).
    for y in range(-30, 1):
        t = (-y) / 30.0
        cx = sign * 0.15
        rx = 2.25 - t * 0.35
        rz = 2.15 - t * 0.28
        g.fill_ellipsoid(cx, y + 0.5, 0.0, rx, 0.72, rz, TROUSER)
    for y in range(-40, -29):
        rx = 2.35 + (0.28 if y > -33 else 0.08)
        rz = 2.4
        g.fill_ellipsoid(sign * 0.15, y + 0.5, 0.35, rx, 0.72, rz, BOOT)
    g.fill_ellipsoid(sign * 0.15, -30.2, 0.35, 2.7, 1.05, 2.7, BOOT)
    g.fill_box(int(sign * 0.15) - 2, -43, -2, int(sign * 0.15) + 2, -40, 4, BOOT)
    g.fill_ellipsoid(sign * 0.15, -41.4, 3.8, 2.2, 1.5, 2.6, BOOT)
    g.fill_ellipsoid(sign * 0.15, -41.6, 5.8, 1.9, 1.2, 1.8, BOOT)
    g.fill_box(int(sign * 0.15) - 2, -44, -2, int(sign * 0.15) + 2, -43, 7, SOLE)
    g.set(int(sign * 0.15), -36, 3, SILVER)
    g.set(int(sign * 0.15), -39, 4, SILVER)
    return g, (0.0, 0.0, 0.0)


def sculpt_katana():
    g = VoxelGrid()
    # Built already in torso/motion space: diagonal from left-shoulder hilt to right-hip saya.
    # Hilt above left shoulder (-X, high Y, back -Z), saya down behind right hip (+X).
    # Parametrize along the blade axis.
    start = np.array([-13.5, 54.0, -8.0])  # pommel / hilt top, above left shoulder
    end = np.array([12.5, -2.0, -11.0])    # saya tip behind right hip
    axis = end - start
    length = float(np.linalg.norm(axis))
    direction = axis / length

    def stamp_segment(t0, t1, radius, mat, ox=0.0, oy=0.0):
        steps = max(2, int((t1 - t0) * length * 2))
        for i in range(steps + 1):
            t = t0 + (t1 - t0) * (i / float(steps))
            p = start + axis * t
            g.fill_ellipsoid(p[0] + ox, p[1] + oy, p[2], radius, radius, radius, mat)

    # Pommel at the high left-shoulder end.
    stamp_segment(0.00, 0.05, 1.7, TSUKA)
    # Wrapped hilt running down to the guard.
    stamp_segment(0.05, 0.28, 1.45, TSUKA)
    # Gold tsuba sits at the base of the wrap, above the left shoulder.
    stamp_segment(0.28, 0.325, 2.85, GOLD)
    # Dark saya continues from the guard down to the right hip.
    stamp_segment(0.325, 1.00, 1.55, SAYA)
    stamp_segment(0.97, 1.00, 1.15, SAYA)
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


BASE_ASSEMBLY = {
    "PlayerTorso": {"pos": (0.0, -0.12, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerHead": {"pos": (0.0, 0.50, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerCoatBack": {"pos": (0.0, -0.10, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerCoatLeft": {"pos": (0.0, -0.10, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerCoatRight": {"pos": (0.0, -0.10, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerArmLeft": {"pos": (-0.24, 0.48, 0.0), "rot": (0.0, 0.0, 10.0)},
    "PlayerArmRight": {"pos": (0.24, 0.48, 0.0), "rot": (0.0, 0.0, -10.0)},
    "PlayerLegLeft": {"pos": (-0.085, -0.12, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerLegRight": {"pos": (0.085, -0.12, 0.0), "rot": (0.0, 0.0, 0.0)},
    "PlayerKatana": {"pos": (0.0, -0.12, 0.0), "rot": (0.0, 0.0, 0.0)},
}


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


def build_all():
    os.makedirs(OUT_DIR, exist_ok=True)
    models_dir = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Models")
    write_meta(models_dir + ".meta", FOLDER_META.format(guid=guid_for("Assets/Resources/Models")))
    write_meta(os.path.join(models_dir, "Player.meta"), FOLDER_META.format(guid=guid_for("Assets/Resources/Models/Player")))

    stats = {}
    raw = {}
    for name, (fn, part) in PARTS.items():
        grid, origin = fn()
        verts, norms, uvs, faces = extract_mesh(grid, part, origin)
        raw[name] = (verts, norms, uvs, faces)
        stats[name] = {
            "voxels": len(grid.v),
            "verts": len(verts),
            "tris": len(faces),
            "bounds": grid.bounds(),
        }
        print(f"{name}: voxels={len(grid.v)} verts={len(verts)} tris={len(faces)} bounds={grid.bounds()}")

    meshes, scale = fit_meshes_to_world_height(raw)
    for name, (verts, norms, uvs, faces) in meshes.items():
        path = os.path.join(OUT_DIR, name + ".obj")
        write_obj(path, name, verts, norms, uvs, faces)
        write_meta(path + ".meta", MODEL_META.format(guid=guid_for("Assets/Resources/Models/Player/" + name + ".obj")))

    global ASSEMBLY
    ASSEMBLY = {}
    for name, xf in BASE_ASSEMBLY.items():
        px, py, pz = xf["pos"]
        ASSEMBLY[name] = {"pos": (px * scale, py * scale, pz * scale), "rot": xf["rot"]}
    ymin, ymax = assembled_y_extents(meshes, ASSEMBLY)
    print(f"fitted local height {ymax - ymin:.4f} world {(ymax - ymin) * PLAYER_WORLD_SCALE:.4f}")
    return meshes, stats


# --- Preview renderer -------------------------------------------------------

# Filled by build_all() after the uniform world-height fit.
ASSEMBLY = dict(BASE_ASSEMBLY)


def rot_matrix(rx, ry, rz):
    ax, ay, az = [math.radians(a) for a in (rx, ry, rz)]
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    rxm = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    rym = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rzm = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return rzm @ rym @ rxm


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


def render_view(tris, skin, eye, target, out_path, size=(720, 960)):
    w, h = size
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (232, 234, 238)
    zbuf = np.full((h, w), 1e9, dtype=np.float64)

    eye = np.array(eye, dtype=np.float64)
    target = np.array(target, dtype=np.float64)
    forward = target - eye
    forward /= np.linalg.norm(forward)
    up = np.array([0.0, 1.0, 0.0])
    right = np.cross(forward, up)
    if np.linalg.norm(right) < 1e-6:
        right = np.array([1.0, 0.0, 0.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    up /= np.linalg.norm(up)

    fov = 28.0
    aspect = w / float(h)
    f = 1.0 / math.tan(math.radians(fov) * 0.5)
    light = np.array([0.35, 0.82, 0.45], dtype=np.float64)
    light /= np.linalg.norm(light)
    fill = np.array([-0.45, 0.25, 0.35], dtype=np.float64)
    fill /= np.linalg.norm(fill)

    skin_px = np.array(skin, dtype=np.uint8)

    def project(p):
        rel = p - eye
        cx = np.dot(rel, right)
        cy = np.dot(rel, up)
        cz = np.dot(rel, forward)
        if cz <= 0.05:
            return None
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
        shade = 0.32 + 0.55 * ndotl + 0.18 * ndotf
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
    views = {
        "front": ((0.0, 0.15, 3.4), (0.0, 0.05, 0.0)),
        "three_quarter": ((2.3, 0.35, 2.6), (0.0, 0.05, 0.0)),
        "side": ((3.4, 0.15, 0.0), (0.0, 0.05, 0.0)),
        "back": ((0.0, 0.15, -3.4), (0.0, 0.05, 0.0)),
    }
    for name, (eye, target) in views.items():
        render_view(tris, skin, eye, target, os.path.join(PREVIEW_DIR, f"{name}.png"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    meshes, _ = build_all()
    if args.preview:
        render_previews(meshes)


if __name__ == "__main__":
    main()
