#!/usr/bin/env python3
"""Verify sculpted player OBJ winding, opaque UVs, katana layout, and height."""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OBJ_DIR = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Models", "Player")
SKIN_PATH = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Textures", "PlayerSkin128.png")

PLAYER_POS_Y = 1.0
PLAYER_SCALE = 0.8
FIT = None  # filled from assembled height if needed; assembly uses PlayerVisual constants.

PARTS = [
    "PlayerHead",
    "PlayerTorso",
    "PlayerCoatBack",
    "PlayerCoatLeft",
    "PlayerCoatRight",
    "PlayerArmLeft",
    "PlayerArmRight",
    "PlayerLegLeft",
    "PlayerLegRight",
    "PlayerKatana",
]

# Expected opaque accent colors sampled from PlayerSkin128.png.
EXPECTED = {
    "hair": (22, 23, 27),
    "skin": None,  # checked as warm mid tones below
    "coat": None,
    "buckle": (168, 172, 180),
    "boot": (20, 21, 25),
    "gold": (194, 162, 74),
}


def parse_obj(path):
    verts, uvs, norms, faces = [], [], [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("vt "):
                uvs.append([float(x) for x in line.split()[1:3]])
            elif line.startswith("vn "):
                norms.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("f "):
                faces.append([tuple(int(i) - 1 for i in tok.split("/")) for tok in line.split()[1:]])
    return (
        np.array(verts, dtype=np.float64),
        np.array(uvs, dtype=np.float64),
        np.array(norms, dtype=np.float64),
        faces,
    )


def uv_pixel(u, v, skin):
    tx = int(min(127, max(0, math.floor(u * 128.0))))
    ty = int(min(127, max(0, math.floor((1.0 - v) * 128.0))))
    return tx, ty, skin[ty, tx]


def rot_matrix(rx, ry, rz):
    ax, ay, az = [math.radians(a) for a in (rx, ry, rz)]
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    rxm = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    rym = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rzm = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return rzm @ rym @ rxm


def read_fit_scale():
    path = os.path.join(ROOT, "My project (1)", "Assets", "PlayerVisual.cs")
    with open(path, encoding="utf-8") as f:
        for line in f:
            if "const float FitScale" in line:
                return float(line.split("=")[1].split("f")[0].strip())
    raise RuntimeError("FitScale not found in PlayerVisual.cs")


def main():
    skin = np.array(Image.open(SKIN_PATH).convert("RGBA"))
    errors = []
    total_faces = 0
    total_uv = 0

    meshes = {}
    for name in PARTS:
        verts, uvs, norms, faces = parse_obj(os.path.join(OBJ_DIR, name + ".obj"))
        meshes[name] = (verts, uvs, norms, faces)
        if len(faces) == 0:
            errors.append(f"{name}: no faces")
            continue

        inward = 0
        degen = 0
        for face in faces:
            i0, t0, n0 = face[0]
            i1, t1, n1 = face[1]
            i2, t2, n2 = face[2]
            geom = np.cross(verts[i1] - verts[i0], verts[i2] - verts[i0])
            glen = float(np.linalg.norm(geom))
            if glen < 1e-12:
                degen += 1
                continue
            geom /= glen
            vn = norms[n0]
            if float(np.dot(geom, vn)) <= 0.0:
                inward += 1
        total_faces += len(faces)
        if degen:
            errors.append(f"{name}: {degen} degenerate faces")
        if inward:
            errors.append(f"{name}: {inward}/{len(faces)} faces are not outward CCW")

        bad_uv = 0
        samples = 0
        colors = []
        for face in faces:
            pts = [uvs[t] for _, t, _ in face]
            cu = sum(p[0] for p in pts) / 3.0
            cv = sum(p[1] for p in pts) / 3.0
            pts.append([cu, cv])
            for u, v in pts:
                samples += 1
                tx, ty, col = uv_pixel(u, v, skin)
                colors.append(col)
                if int(col[3]) != 255:
                    bad_uv += 1
        total_uv += samples
        if bad_uv:
            errors.append(f"{name}: {bad_uv}/{samples} UV samples hit alpha < 255")

        print(
            f"{name}: faces={len(faces)} inward={inward} degen={degen} "
            f"uv_samples={samples} transparent_uv={bad_uv}"
        )

    # Color sanity on key parts.
    def part_colors(name):
        verts, uvs, norms, faces = meshes[name]
        cols = []
        for face in faces:
            u, v = uvs[face[0][1]]
            cols.append(uv_pixel(u, v, skin)[2][:3])
        return np.array(cols, dtype=np.int32)

    head_cols = part_colors("PlayerHead")
    hair_hits = np.sum(np.all(np.abs(head_cols - np.array([22, 23, 27])) <= 8, axis=1))
    skin_hits = np.sum((head_cols[:, 0] > 140) & (head_cols[:, 1] > 100) & (head_cols[:, 2] > 80))
    if hair_hits < 50:
        errors.append(f"PlayerHead: too few hair-colored samples ({hair_hits})")
    if skin_hits < 20:
        errors.append(f"PlayerHead: too few skin/face-colored samples ({skin_hits})")
    # Palette atlas: every sampled head UV must stay opaque. Pale pixels are allowed
    # on the face, but hair faces themselves must not sample studio gray.
    hverts, huvs, hnorms, hfaces = meshes["PlayerHead"]
    pale_hair = 0
    for face in hfaces:
        n = hnorms[face[0][2]]
        u, v = huvs[face[0][1]]
        col = uv_pixel(u, v, skin)[2]
        if n[1] > 0.5 and int(col[0]) + int(col[1]) + int(col[2]) > 420:
            pale_hair += 1
    if pale_hair:
        errors.append(f"PlayerHead: {pale_hair} upward hair faces sample pale pixels")

    torso_cols = part_colors("PlayerTorso")
    coat_hits = np.sum((torso_cols[:, 0] < 50) & (torso_cols[:, 1] < 55) & (torso_cols[:, 2] < 60))
    # Belt buckle and metal studs use the atlas silver pixel (196, 202, 210).
    buckle_hits = np.sum(
        (torso_cols[:, 0] > 150)
        & (torso_cols[:, 1] > 150)
        & (torso_cols[:, 2] > 150)
        & (np.abs(torso_cols[:, 0] - torso_cols[:, 2]) < 40)
    )
    if coat_hits < 50:
        errors.append(f"PlayerTorso: too few coat-colored samples ({coat_hits})")
    if buckle_hits < 4:
        errors.append(f"PlayerTorso: buckle/silver color missing ({buckle_hits})")

    for leg in ("PlayerLegLeft", "PlayerLegRight"):
        cols = part_colors(leg)
        boot_hits = np.sum((cols[:, 0] < 40) & (cols[:, 1] < 42) & (cols[:, 2] < 48))
        if boot_hits < 20:
            errors.append(f"{leg}: too few boot-colored samples ({boot_hits})")
        bright_boot = np.sum((cols[:, 0] > 140) & (cols[:, 1] > 140) & (cols[:, 2] > 140))
        if bright_boot > 36:
            errors.append(f"{leg}: boot has bright zebra/stripe samples ({bright_boot})")

    kverts, kuvs, knorms, kfaces = meshes["PlayerKatana"]
    gold = []
    wrap = []
    saya = []
    for face in kfaces:
        u, v = kuvs[face[0][1]]
        col = uv_pixel(u, v, skin)[2]
        c = kverts[[face[0][0], face[1][0], face[2][0]]].mean(axis=0)
        if col[0] > 150 and col[1] > 100 and col[2] < 100:
            gold.append(c)
        elif col[0] > 160 and col[1] > 160 and col[2] > 160:
            wrap.append(c)
        elif col[0] < 80 and col[1] < 70:
            saya.append(c)
    if not gold:
        errors.append("PlayerKatana: gold tsuba samples missing")
    else:
        gold = np.array(gold)
        wrap = np.array(wrap) if wrap else np.zeros((0, 3))
        saya = np.array(saya) if saya else np.zeros((0, 3))
        gold_y = float(np.median(gold[:, 1]))
        gold_x = float(np.median(gold[:, 0]))
        print(f"katana gold median xyz=({gold_x:.3f},{gold_y:.3f},{float(np.median(gold[:, 2])):.3f}) n={len(gold)}")
        if wrap.size:
            wrap_y = float(np.median(wrap[:, 1]))
            print(f"katana wrap median y={wrap_y:.3f} n={len(wrap)}")
            if gold_y > wrap_y:
                errors.append("PlayerKatana: gold guard is above the wrapped hilt")
            if wrap_y - gold_y > 0.28:
                errors.append("PlayerKatana: gold guard is too far from the hilt base")
        if saya.size:
            saya_y = float(np.median(saya[:, 1]))
            print(f"katana saya median y={saya_y:.3f} n={len(saya)}")
            if gold_y < saya_y:
                errors.append("PlayerKatana: gold guard is down on the saya instead of at the hilt")
        if gold_x > 0.05:
            errors.append("PlayerKatana: gold guard is not on the left-shoulder side")
        if float(gold[:, 1].min()) < 0.35:
            errors.append("PlayerKatana: gold faces extend down the scabbard")

    # Height: boots on y=0, assembled world height ~1.84 and strictly under 2.
    def read_const(name):
        path = os.path.join(ROOT, "My project (1)", "Assets", "PlayerVisual.cs")
        with open(path, encoding="utf-8") as f:
            for line in f:
                if f"const float {name}" in line:
                    return float(line.split("=")[1].split("f")[0].strip())
        raise RuntimeError(name + " not found in PlayerVisual.cs")

    fit = read_fit_scale()
    hip_y = read_const("HipY")
    waist_y = read_const("WaistY")
    neck_y = read_const("NeckY")
    shoulder_y = read_const("ShoulderY")
    left_shoulder_x = read_const("LeftShoulderX")
    right_shoulder_x = read_const("RightShoulderX")
    left_hip_x = read_const("LeftHipX")
    right_hip_x = read_const("RightHipX")
    assembly = {
        "PlayerTorso": ((0.0, hip_y, 0.0), (0.0, 0.0, 0.0)),
        "PlayerHead": ((0.0, neck_y, 0.0), (0.0, 0.0, 0.0)),
        "PlayerCoatBack": ((0.0, waist_y, 0.0), (0.0, 0.0, 0.0)),
        "PlayerCoatLeft": ((0.0, waist_y, 0.0), (0.0, 0.0, 0.0)),
        "PlayerCoatRight": ((0.0, waist_y, 0.0), (0.0, 0.0, 0.0)),
        "PlayerArmLeft": ((-left_shoulder_x, shoulder_y, 0.0), (0.0, 0.0, 6.0)),
        "PlayerArmRight": ((right_shoulder_x, shoulder_y, 0.0), (0.0, 0.0, -6.0)),
        "PlayerLegLeft": ((-left_hip_x, hip_y, 0.0), (0.0, 0.0, 0.0)),
        "PlayerLegRight": ((right_hip_x, hip_y, 0.0), (0.0, 0.0, 0.0)),
        "PlayerKatana": ((0.0, hip_y, 0.0), (0.0, 0.0, 0.0)),
    }
    ymin, ymax = 1e9, -1e9
    for name, (pos, rot) in assembly.items():
        v = meshes[name][0] @ rot_matrix(*rot).T + np.array(pos)
        ymin = min(ymin, float(v[:, 1].min()))
        ymax = max(ymax, float(v[:, 1].max()))
    local_height = ymax - ymin
    world_height = local_height * PLAYER_SCALE
    desired_feet_local = (0.0 - PLAYER_POS_Y) / PLAYER_SCALE
    root_shift = desired_feet_local - ymin
    feet_world = PLAYER_POS_Y + PLAYER_SCALE * (ymin + root_shift)
    top_world = PLAYER_POS_Y + PLAYER_SCALE * (ymax + root_shift)
    print(f"fit scale: {fit:.6f}")
    print(f"world height: {world_height:.4f}")
    print(f"feet world y: {feet_world:.4f}")
    print(f"top world y:  {top_world:.4f}")
    if not (1.80 <= world_height <= 1.88):
        errors.append(f"world height {world_height:.4f} is not ~1.84")
    if world_height >= 2.0 or top_world >= 2.0:
        errors.append(f"height exceeds 2.0 blocks (world={world_height:.4f} top={top_world:.4f})")
    if abs(feet_world) > 1e-3:
        errors.append(f"boot soles are not on y=0 (feet={feet_world:.4f})")

    # The chin, mouth, and lower face must live on PlayerHead. A torso face
    # above the neck pivot is the split that hinged the jaw open in crouch.
    def is_skin_col(col):
        return int(col[0]) > 140 and int(col[1]) > 100 and int(col[2]) > 80 and int(col[0]) > int(col[2])

    torso_face_skin = 0
    torso_above_neck = 0
    tverts, tuvs, tnorms, tfaces = meshes["PlayerTorso"]
    for face in tfaces:
        cy = float(tverts[[face[0][0], face[1][0], face[2][0]], 1].mean())
        if cy > neck_y + 0.002:
            torso_above_neck += 1
        n = tnorms[face[0][2]]
        if n[2] > 0.5 and cy > neck_y - 0.01:
            col = uv_pixel(float(tuvs[face[0][1]][0]), float(tuvs[face[0][1]][1]), skin)[2]
            if is_skin_col(col):
                torso_face_skin += 1
    if torso_above_neck:
        errors.append(f"PlayerTorso still has {torso_above_neck} faces above NeckY {neck_y:.5f}")
    if torso_face_skin:
        errors.append(f"PlayerTorso still carries {torso_face_skin} skin faces at the chin/face")
    if float(tverts[:, 1].max()) > neck_y + 0.002:
        errors.append(
            f"PlayerTorso max Y {float(tverts[:, 1].max()):.5f} rises above the neck pivot {neck_y:.5f}"
        )

    head_chin_skin = 0
    hverts, huvs, hnorms, hfaces = meshes["PlayerHead"]
    for face in hfaces:
        n = hnorms[face[0][2]]
        if n[2] <= 0.5:
            continue
        cy = float(hverts[[face[0][0], face[1][0], face[2][0]], 1].mean()) + neck_y
        if neck_y - 0.01 <= cy <= neck_y + 0.08:
            col = uv_pixel(float(huvs[face[0][1]][0]), float(huvs[face[0][1]][1]), skin)[2]
            if is_skin_col(col):
                head_chin_skin += 1
    print(f"head chin/lower-face skin faces: {head_chin_skin}")
    print(f"torso faces above NeckY: {torso_above_neck}")
    if head_chin_skin < 8:
        errors.append(f"PlayerHead is missing the chin/lower face ({head_chin_skin} skin faces)")
    if float(hverts[:, 1].min()) > -0.01:
        errors.append("PlayerHead has no neck plug below the chin pivot")

    print(f"total faces={total_faces} uv_samples={total_uv}")
    if errors:
        print("FAILED:")
        for e in errors:
            print(" -", e)
        return 1
    print("player mesh verification passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
