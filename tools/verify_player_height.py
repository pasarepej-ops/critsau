#!/usr/bin/env python3
"""Verify the assembled player fits under 2 world blocks with boots on y=0."""
from __future__ import annotations

import math
import os

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OBJ_DIR = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Models", "Player")

PLAYER_POS_Y = 1.0
PLAYER_SCALE = 0.8


def read_const(name):
    path = os.path.join(ROOT, "My project (1)", "Assets", "PlayerVisual.cs")
    with open(path, encoding="utf-8") as f:
        for line in f:
            if f"const float {name}" in line:
                return float(line.split("=")[1].split("f")[0].strip())
    raise RuntimeError(name + " not found in PlayerVisual.cs")


FIT = read_const("FitScale")
HIP_Y = read_const("HipY")
WAIST_Y = read_const("WaistY")
NECK_Y = read_const("NeckY")
SHOULDER_Y = read_const("ShoulderY")
LEFT_SHOULDER_X = read_const("LeftShoulderX")
RIGHT_SHOULDER_X = read_const("RightShoulderX")
LEFT_HIP_X = read_const("LeftHipX")
RIGHT_HIP_X = read_const("RightHipX")
EYE_ABOVE_NECK = read_const("EyeAboveNeck")
ASSEMBLY = {
    "PlayerTorso": ((0.0, HIP_Y, 0.0), (0.0, 0.0, 0.0)),
    "PlayerHead": ((0.0, NECK_Y, 0.0), (0.0, 0.0, 0.0)),
    "PlayerCoatBack": ((0.0, WAIST_Y, 0.0), (0.0, 0.0, 0.0)),
    "PlayerCoatLeft": ((0.0, WAIST_Y, 0.0), (0.0, 0.0, 0.0)),
    "PlayerCoatRight": ((0.0, WAIST_Y, 0.0), (0.0, 0.0, 0.0)),
    "PlayerArmLeft": ((-LEFT_SHOULDER_X, SHOULDER_Y, 0.0), (0.0, 0.0, 6.0)),
    "PlayerArmRight": ((RIGHT_SHOULDER_X, SHOULDER_Y, 0.0), (0.0, 0.0, -6.0)),
    "PlayerLegLeft": ((-LEFT_HIP_X, HIP_Y, 0.0), (0.0, 0.0, 0.0)),
    "PlayerLegRight": ((RIGHT_HIP_X, HIP_Y, 0.0), (0.0, 0.0, 0.0)),
    "PlayerKatana": ((0.0, HIP_Y, 0.0), (0.0, 0.0, 0.0)),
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


def load_verts(name):
    verts = []
    with open(os.path.join(OBJ_DIR, name + ".obj"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
    return np.array(verts, dtype=np.float64)


def main():
    ymin, ymax = 1e9, -1e9
    eye_local = None
    for name, (pos, rot) in ASSEMBLY.items():
        v = load_verts(name)
        v = v @ rot_matrix(*rot).T + np.array(pos)
        ymin = min(ymin, float(v[:, 1].min()))
        ymax = max(ymax, float(v[:, 1].max()))
        if name == "PlayerHead":
            # Eye band sits a little above the neck pivot on the sculpted face.
            eye_local = pos[1] + EYE_ABOVE_NECK

    local_height = ymax - ymin
    world_height = local_height * PLAYER_SCALE
    desired_feet_local = (0.0 - PLAYER_POS_Y) / PLAYER_SCALE
    root_shift = desired_feet_local - ymin
    feet_world = PLAYER_POS_Y + PLAYER_SCALE * (ymin + root_shift)
    top_world = PLAYER_POS_Y + PLAYER_SCALE * (ymax + root_shift)
    eye_world = PLAYER_POS_Y + PLAYER_SCALE * (eye_local + root_shift)
    eye_local_player = eye_local + root_shift

    print(f"local height: {local_height:.4f}")
    print(f"world height: {world_height:.4f}")
    print(f"feet world y: {feet_world:.4f}")
    print(f"top world y:  {top_world:.4f}")
    print(f"eye local y:  {eye_local_player:.4f}")
    print(f"eye world y:  {eye_world:.4f}")

    assert world_height < 2.0, world_height
    assert abs(world_height - 1.84) < 5e-4, world_height
    assert abs(feet_world) < 1e-4, feet_world
    assert top_world < 2.0, top_world
    assert 1.40 <= eye_world <= 1.70, eye_world

    # Gameplay capsule must also clear a 2-block doorway, including skin.
    scene_path = os.path.join(ROOT, "My project (1)", "Assets", "Scenes", "SampleScene.unity")
    cc_height = None
    cc_skin = None
    with open(scene_path, encoding="utf-8") as f:
        in_cc = False
        for line in f:
            if line.startswith("CharacterController:"):
                in_cc = True
                continue
            if in_cc:
                if line.startswith("  m_Height:"):
                    cc_height = float(line.split(":")[1].strip())
                elif line.startswith("  m_SkinWidth:"):
                    cc_skin = float(line.split(":")[1].strip())
                elif line.startswith("---"):
                    break
    if cc_height is None or cc_skin is None:
        raise RuntimeError("CharacterController height/skin not found in SampleScene.unity")

    collider_world = cc_height * PLAYER_SCALE
    skin_world = cc_skin * PLAYER_SCALE
    collider_top = collider_world + skin_world
    print(f"collider local height: {cc_height:.4f}")
    print(f"collider world height: {collider_world:.4f}")
    print(f"collider skin world:   {skin_world:.4f}")
    print(f"collider top + skin:   {collider_top:.4f}")
    print(f"2-block clearance:     {2.0 - max(top_world, collider_top):.4f}")

    assert collider_world < 2.0, collider_world
    assert collider_top < 1.95, collider_top
    assert collider_world + 1e-4 >= world_height - 0.02, (collider_world, world_height)
    assert 2.0 - top_world >= 0.12, top_world
    assert 2.0 - collider_top >= 0.04, collider_top
    print("height check passed")


if __name__ == "__main__":
    main()
