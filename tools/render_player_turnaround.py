#!/usr/bin/env python3
"""Render a 7-view composite of the assembled player OBJ meshes."""
from __future__ import annotations

import math
import os
import struct
import subprocess

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OBJ_DIR = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Models", "Player")
SKIN_PATH = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Textures", "PlayerSkin128.png")
FIT_PATH = os.path.join(ROOT, "tools", "player_fit_constants.txt")
OUT_DIR = "/tmp/player_previews"
RASTER_SRC = "/tmp/raster_player.c"
RASTER_BIN = "/tmp/raster_player"


def read_fit():
    vals = {}
    with open(FIT_PATH, encoding="utf-8") as f:
        for line in f:
            k, v = line.split()
            vals[k] = float(v)
    return vals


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


def rot_matrix(rx, ry, rz):
    ax, ay, az = [math.radians(a) for a in (rx, ry, rz)]
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    rxm = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    rym = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rzm = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return rzm @ rym @ rxm


def assemble_tris(fit):
    assembly = {
        "PlayerTorso": ((0.0, fit["HipY"], 0.0), (0.0, 0.0, 0.0)),
        "PlayerHead": ((0.0, fit["NeckY"], 0.0), (0.0, 0.0, 0.0)),
        "PlayerCoatBack": ((0.0, fit["WaistY"], 0.0), (0.0, 0.0, 0.0)),
        "PlayerCoatLeft": ((0.0, fit["WaistY"], 0.0), (0.0, 0.0, 0.0)),
        "PlayerCoatRight": ((0.0, fit["WaistY"], 0.0), (0.0, 0.0, 0.0)),
        "PlayerArmLeft": ((-fit["ShoulderX"], fit["ShoulderY"], 0.0), (0.0, 0.0, 10.0)),
        "PlayerArmRight": ((fit["ShoulderX"], fit["ShoulderY"], 0.0), (0.0, 0.0, -10.0)),
        "PlayerLegLeft": ((-fit["HipX"], fit["HipY"], 0.0), (0.0, 0.0, 0.0)),
        "PlayerLegRight": ((fit["HipX"], fit["HipY"], 0.0), (0.0, 0.0, 0.0)),
        "PlayerKatana": ((0.0, fit["HipY"], 0.0), (0.0, 0.0, 0.0)),
    }
    tris = []
    ymin, ymax = 1e9, -1e9
    for name, (pos, rot) in assembly.items():
        verts, uvs, norms, faces = parse_obj(os.path.join(OBJ_DIR, name + ".obj"))
        r = rot_matrix(*rot)
        v = verts @ r.T + np.array(pos)
        n = norms @ r.T
        ymin = min(ymin, float(v[:, 1].min()))
        ymax = max(ymax, float(v[:, 1].max()))
        for face in faces:
            i0, t0, n0 = face[0]
            i1, t1, n1 = face[1]
            i2, t2, n2 = face[2]
            tris.append((v[i0], v[i1], v[i2], uvs[t0], uvs[t1], uvs[t2], n[n0]))
    return tris, ymin, ymax


def write_tris(path, tris):
    with open(path, "wb") as f:
        f.write(struct.pack("<i", len(tris)))
        for a, b, c, ua, ub, uc, n in tris:
            for p, uv in ((a, ua), (b, ub), (c, uc)):
                f.write(struct.pack("<5f", float(p[0]), float(p[1]), float(p[2]), float(uv[0]), float(uv[1])))
            f.write(struct.pack("<3f", float(n[0]), float(n[1]), float(n[2])))


def ensure_raster():
    subprocess.check_call(["gcc", "-O2", "-o", RASTER_BIN, RASTER_SRC, "-lm"])


def render_view(tris_path, skin_rgba, eye, target, out_png, size, ortho_h=2.55):
    ppm = out_png + ".ppm"
    cmd = [
        RASTER_BIN, tris_path, skin_rgba, str(size[0]), str(size[1]), ppm,
        str(eye[0]), str(eye[1]), str(eye[2]),
        str(target[0]), str(target[1]), str(target[2]),
        str(ortho_h),
    ]
    subprocess.check_call(cmd)
    Image.open(ppm).save(out_png)
    os.remove(ppm)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    ensure_raster()
    fit = read_fit()
    tris, ymin, ymax = assemble_tris(fit)
    cy = 0.5 * (ymin + ymax)
    print(f"tris={len(tris)} y=[{ymin:.3f},{ymax:.3f}]")

    tris_path = os.path.join(OUT_DIR, "assembled.tris")
    write_tris(tris_path, tris)
    skin = np.array(Image.open(SKIN_PATH).convert("RGBA"))
    skin_rgba = os.path.join(OUT_DIR, "skin.rgba")
    skin.tofile(skin_rgba)

    views = {
        "01_front": ((0.0, cy, 4.4), (0.0, cy, 0.0), (560, 760)),
        "02_left": ((-4.4, cy, 0.0), (0.0, cy, 0.0), (560, 760)),
        "03_back": ((0.0, cy, -4.4), (0.0, cy, 0.0), (560, 760)),
        "04_right": ((4.4, cy, 0.0), (0.0, cy, 0.0), (560, 760)),
        "05_top": ((0.0, cy + 3.6, 0.02), (0.0, cy, 0.0), (560, 560)),
        "06_bottom": ((0.0, cy - 3.6, 0.02), (0.0, cy, 0.0), (560, 560)),
        "07_three_quarter_back": ((-2.9, cy + 0.55, -3.5), (0.0, cy, 0.0), (560, 760)),
        "head_front": ((0.0, ymax - 0.28, 2.1), (0.0, ymax - 0.38, 0.0), (480, 480)),
    }
    ortho = {
        "05_top": 1.55,
        "06_bottom": 1.55,
        "head_front": 0.95,
    }
    for name, (eye, target, size) in views.items():
        out = os.path.join(OUT_DIR, name + ".png")
        render_view(tris_path, skin_rgba, eye, target, out, size, ortho.get(name, 2.55))
        print("wrote", out)

    sheet1 = Image.new("RGB", (1120, 780), (226, 228, 232))
    for i, name in enumerate(("01_front", "02_left", "03_back", "04_right")):
        tile = Image.open(os.path.join(OUT_DIR, name + ".png")).resize((270, 366))
        sheet1.paste(tile, (10 + i * 278, 20))
    sheet1.save(os.path.join(OUT_DIR, "turnaround_4views.png"))

    sheet2 = Image.new("RGB", (1120, 580), (226, 228, 232))
    sheet2.paste(Image.open(os.path.join(OUT_DIR, "05_top.png")).resize((300, 300)), (20, 40))
    sheet2.paste(Image.open(os.path.join(OUT_DIR, "06_bottom.png")).resize((300, 300)), (340, 40))
    sheet2.paste(Image.open(os.path.join(OUT_DIR, "07_three_quarter_back.png")).resize((300, 407)), (680, 20))
    sheet2.save(os.path.join(OUT_DIR, "turnaround_top_bottom.png"))
    print("wrote composites")


if __name__ == "__main__":
    main()
