#!/usr/bin/env python3
"""Paint a fully opaque 128x128 atlas for the rebuilt voxel swordsman.

The face island is 16x16 so a 12-voxel-wide anime face can keep crisp
sclera, iris, lash, and a tiny mouth. Unity ignores this script because it
lives outside Assets/.
"""
from __future__ import annotations

import os

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIN_PATH = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Textures", "PlayerSkin128.png")

HAIR0 = (14, 15, 18, 255)
HAIR1 = (22, 23, 27, 255)
HAIR2 = (30, 32, 38, 255)
HAIR3 = (40, 43, 50, 255)

SKIN0 = (236, 220, 204, 255)
SKIN1 = (222, 204, 186, 255)
SKIN2 = (204, 182, 164, 255)
SKIN3 = (184, 160, 144, 255)
SKIN_COOL = (176, 164, 156, 255)
SKIN_WARM = (196, 154, 140, 255)
SCLERA = (242, 244, 248, 255)
IRIS = (28, 30, 36, 255)
IRIS_HI = (70, 78, 92, 255)
LASH = (16, 17, 21, 255)
BROW = (34, 30, 28, 255)
MOUTH = (156, 112, 108, 255)

COAT0 = (14, 15, 19, 255)
COAT1 = (20, 22, 27, 255)
COAT2 = (30, 32, 38, 255)
COAT3 = (42, 45, 53, 255)
COAT_SEAM = (10, 11, 14, 255)

SHIRT0 = (18, 19, 23, 255)
SHIRT1 = (26, 28, 33, 255)
SHIRT2 = (36, 38, 45, 255)

TROUSER0 = (16, 17, 21, 255)
TROUSER1 = (22, 23, 28, 255)
TROUSER2 = (32, 34, 40, 255)

BOOT0 = (12, 13, 16, 255)
BOOT1 = (18, 19, 23, 255)
BOOT2 = (26, 28, 33, 255)
BOOT3 = (36, 38, 44, 255)
SOLE = (14, 15, 18, 255)

GLOVE0 = (16, 17, 20, 255)
GLOVE1 = (22, 23, 27, 255)
GLOVE2 = (30, 32, 37, 255)

BELT0 = (28, 22, 18, 255)
BELT1 = (42, 32, 26, 255)
BELT2 = (62, 48, 38, 255)

SILVER = (196, 202, 210, 255)
SILVER_HI = (220, 224, 230, 255)
SILVER_DK = (148, 154, 164, 255)
SILVER_MID = (168, 174, 184, 255)

GOLD = (194, 162, 74, 255)
GOLD_HI = (220, 190, 96, 255)
GOLD_DK = (148, 118, 48, 255)
BRONZE = (138, 110, 44, 255)

WRAP0 = (18, 19, 23, 255)
WRAP1 = (26, 27, 32, 255)
SAYA0 = (36, 28, 22, 255)
SAYA1 = (58, 44, 32, 255)
SAYA2 = (78, 58, 40, 255)


def put(img, x, y, color):
    if 0 <= x < 128 and 0 <= y < 128:
        img[y, x] = color


def fill(img, x, y, w, h, color):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            put(img, xx, yy, color)


def voxel_fill(img, x, y, w, h, colors, salt=0):
    n = len(colors)
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            i = (xx * 3 + yy * 5 + salt + ((xx + yy) & 1)) % n
            if ((xx + salt) % 5 == 0) and ((yy + salt) % 4 == 0):
                put(img, xx, yy, colors[0])
            else:
                put(img, xx, yy, colors[i])


def paint_face(img):
    # 16x16 front face at (8, 8). Crisp anime eyes for a 12-voxel-wide face.
    ox, oy = 8, 8
    face = []
    for y in range(16):
        row = []
        for x in range(16):
            row.append(SKIN1)
        face.append(row)

    # Forehead under bangs, slightly shaded.
    for x in range(16):
        face[0][x] = SKIN3
        face[1][x] = SKIN2
        face[2][x] = SKIN1

    # Brows.
    for x in (3, 4, 5, 6):
        face[3][x] = BROW
    for x in (9, 10, 11, 12):
        face[3][x] = BROW

    # Upper lash line.
    for x in (3, 4, 5, 6):
        face[4][x] = LASH
    for x in (9, 10, 11, 12):
        face[4][x] = LASH

    # Eyes: white sclera, dark iris, tiny highlight. Never a sunglasses blob.
    # Larger readable eyes: 4px wide, white sclera, dark iris, lash already above.
    for row, iris_col in ((5, 5), (6, 5)):
        face[row][3] = LASH
        face[row][4] = SCLERA
        face[row][5] = IRIS
        face[row][6] = IRIS
        face[row][9] = IRIS
        face[row][10] = IRIS
        face[row][11] = SCLERA
        face[row][12] = LASH
    face[5][6] = SCLERA
    face[5][9] = SCLERA
    face[7][4] = SKIN2
    face[7][5] = IRIS
    face[7][6] = SKIN1
    face[7][9] = SKIN1
    face[7][10] = IRIS
    face[7][11] = SKIN2

    # Nose hint and cheeks.
    face[8][7] = SKIN0
    face[8][8] = SKIN2
    face[9][7] = SKIN2
    face[9][8] = SKIN3
    for x in range(16):
        if face[8][x] == SKIN1:
            face[8][x] = SKIN0 if 5 <= x <= 10 else SKIN1
        if face[9][x] == SKIN1:
            face[9][x] = SKIN2 if x in (2, 13) else SKIN1

    # Tiny mouth.
    face[11][6] = SKIN2
    face[11][7] = MOUTH
    face[11][8] = MOUTH
    face[11][9] = SKIN2

    # Chin / jaw shade.
    for x in range(16):
        face[13][x] = SKIN2
        face[14][x] = SKIN3
        face[15][x] = SKIN_COOL
    face[12][2] = SKIN2
    face[12][13] = SKIN2

    for y in range(16):
        for x in range(16):
            put(img, ox + x, oy + y, face[y][x])

    # Side / back / top / bottom head islands.
    voxel_fill(img, 8, 0, 16, 8, (SKIN1, SKIN0, SKIN2, SKIN1), 2)  # top
    voxel_fill(img, 24, 0, 16, 8, (SKIN2, SKIN3, SKIN_COOL, SKIN2), 4)  # bottom
    for ox, flip in ((0, False), (24, True)):
        voxel_fill(img, ox, 8, 8, 16, (SKIN1, SKIN0, SKIN2, SKIN1), ox + 3)
        for y in range(8, 18):
            put(img, ox if not flip else ox + 7, y, HAIR1)
            put(img, ox + 1 if not flip else ox + 6, y, HAIR2)
        for x in range(ox, ox + 8):
            put(img, x, 21, SKIN2)
            put(img, x, 22, SKIN3)
            put(img, x, 23, SKIN_COOL)
        put(img, ox + 3, 16, SKIN_WARM)
    voxel_fill(img, 32, 8, 16, 16, (HAIR1, HAIR0, HAIR2, HAIR1), 7)
    for x in range(32, 48):
        put(img, x, 21, SKIN2)
        put(img, x, 22, SKIN3)
        put(img, x, 23, SKIN_COOL)


def paint_hair(img):
    voxel_fill(img, 48, 0, 16, 8, (HAIR1, HAIR0, HAIR2, HAIR3, HAIR1), 1)
    voxel_fill(img, 48, 8, 16, 16, (HAIR1, HAIR2, HAIR0, HAIR3, HAIR1), 3)
    voxel_fill(img, 64, 8, 16, 16, (HAIR1, HAIR0, HAIR2, HAIR1, HAIR3), 5)
    for x, y in ((52, 3), (58, 5), (51, 12), (56, 16), (70, 11), (74, 18)):
        put(img, x, y, HAIR3)


def paint_shirt_and_belt(img):
    voxel_fill(img, 0, 32, 8, 16, (SHIRT0, SHIRT1, SHIRT2, SHIRT0), 2)
    voxel_fill(img, 24, 32, 16, 16, (SHIRT0, SHIRT1, SHIRT2, SHIRT0), 4)

    # Front shirt: dark charcoal with a short pale V only at the collar.
    voxel_fill(img, 8, 32, 16, 16, (SHIRT0, SHIRT1, SHIRT0, SHIRT2), 1)
    for y in range(32, 36):
        put(img, 15, y, SKIN1)
        put(img, 16, y, SKIN0)
    put(img, 14, 33, SKIN2)
    put(img, 17, 33, SKIN2)
    # Two tiny silver chest clasps.
    put(img, 15, 38, SILVER)
    put(img, 16, 38, SILVER_HI)
    put(img, 15, 42, SILVER)
    put(img, 16, 42, SILVER_DK)

    # Belt band.
    for y, shade in ((48, BELT1), (49, BELT0), (50, BELT1), (51, BELT2)):
        for x in range(0, 48):
            put(img, x, y, BELT2 if (x + y) % 5 == 0 else shade)
    # Rectangular silver buckle with dark center.
    for x in range(20, 26):
        put(img, x, 48, SILVER)
        put(img, x, 51, SILVER_DK)
    put(img, 20, 49, SILVER)
    put(img, 25, 49, SILVER)
    put(img, 20, 50, SILVER_MID)
    put(img, 25, 50, SILVER_MID)
    put(img, 22, 49, BELT0)
    put(img, 23, 49, BELT0)
    put(img, 22, 50, BELT0)
    put(img, 23, 50, BELT0)


def paint_coat(img):
    def coat_panel(x, y, w, h, salt, lapel=False):
        voxel_fill(img, x, y, w, h, (COAT1, COAT0, COAT2, COAT1, COAT3), salt)
        for xx in range(x + 2, x + w - 1, 3):
            for yy in range(y, y + h):
                put(img, xx, yy, COAT_SEAM if yy % 3 else COAT0)
        for yy in range(y, y + h):
            put(img, x, yy, COAT0)
            put(img, x + w - 1, yy, COAT2)
        if lapel:
            for yy in range(y, y + h):
                put(img, x + 1, yy, COAT3)
                put(img, x + w - 2, yy, COAT3)
            for yy in (y + 3, y + 7, y + 11):
                if yy < y + h:
                    put(img, x + 1, yy, SILVER)
                    put(img, x + w - 2, yy, SILVER)

    coat_panel(48, 32, 10, 16, 3)
    coat_panel(58, 32, 16, 16, 1, lapel=True)
    coat_panel(74, 32, 16, 16, 5)
    coat_panel(90, 32, 12, 16, 4)
    coat_panel(102, 32, 26, 16, 6)
    voxel_fill(img, 48, 24, 32, 8, (COAT1, COAT0, COAT2, COAT1, COAT3), 8)
    voxel_fill(img, 80, 24, 48, 8, (COAT1, COAT2, COAT0, COAT3), 9)
    voxel_fill(img, 90, 48, 38, 4, (COAT0, COAT1, COAT2, COAT1), 10)


def paint_arms(img):
    def sleeve(x, y, w, salt):
        voxel_fill(img, x, y, w, 12, (COAT1, COAT0, COAT2, COAT3, COAT1), salt)
        for xx in range(x + 2, x + w - 1, 3):
            for yy in range(y, y + 12):
                put(img, xx, yy, COAT_SEAM if yy % 2 == 0 else COAT0)
        for xx in range(x, x + w):
            put(img, xx, y + 12, COAT3)
        put(img, x + w // 2, y + 12, SILVER)
        for xx in range(x, x + w):
            put(img, xx, y + 13, GLOVE0)
            put(img, xx, y + 14, GLOVE1)
            put(img, xx, y + 15, GLOVE2 if xx % 2 == 0 else GLOVE0)

    sleeve(0, 56, 20, 2)
    sleeve(22, 56, 20, 5)


def paint_legs(img):
    def leg(x, salt):
        voxel_fill(img, x, 56, 8, 10, (TROUSER1, TROUSER0, TROUSER2, TROUSER1), salt)
        for xx in range(x, x + 8):
            put(img, xx, 62, TROUSER0)
            put(img, xx, 66, BOOT3)
            put(img, xx, 67, BOOT1)
            put(img, xx, 68, BOOT2 if xx == x + 3 else BOOT1)
            put(img, xx, 69, BOOT0)
            put(img, xx, 70, BOOT0)
            put(img, xx, 71, SOLE)

    voxel_fill(img, 44, 56, 20, 10, (TROUSER1, TROUSER0, TROUSER2, TROUSER1), 1)
    voxel_fill(img, 66, 56, 20, 10, (TROUSER1, TROUSER0, TROUSER2, TROUSER1), 4)
    for xx in range(44, 86):
        put(img, xx, 66, BOOT3)
        put(img, xx, 67, BOOT1)
        put(img, xx, 68, BOOT1)
        put(img, xx, 69, BOOT0)
        put(img, xx, 70, BOOT0)
        put(img, xx, 71, SOLE)
    leg(50, 2)
    leg(72, 6)


def paint_katana(img):
    for y in (80, 81):
        for x in range(0, 16):
            put(img, x, y, BRONZE if x in (0, 15) else GOLD_DK)
        put(img, 7, y, GOLD)
        put(img, 8, y, GOLD_HI)

    for x in range(0, 16):
        put(img, x, 82, GOLD_DK if x in (0, 15) else GOLD)
        put(img, x, 83, GOLD_DK if x in (0, 15) else GOLD_HI)
    put(img, 7, 82, GOLD_HI)
    put(img, 8, 83, GOLD)

    for y in range(84, 94):
        for x in range(0, 16):
            put(img, x, y, WRAP1 if (x + y) % 2 == 0 else WRAP0)
        if y % 2 == 0:
            put(img, 3, y, SILVER)
            put(img, 8, y, SILVER_HI)
            put(img, 12, y, SILVER_DK)
        else:
            put(img, 5, y, SILVER)
            put(img, 10, y, SILVER)
            put(img, 14, y, SILVER_HI)

    for y in range(94, 112):
        for x in range(0, 16):
            if x in (0, 15):
                put(img, x, y, SAYA0)
            elif x in (7, 8):
                put(img, x, y, SAYA2)
            else:
                put(img, x, y, SAYA1 if (y + x) % 3 else SAYA0)
    for x in range(0, 16):
        put(img, x, 112, BRONZE if x in (0, 1, 14, 15) else GOLD_DK)
    put(img, 7, 112, BRONZE)
    put(img, 8, 112, GOLD_DK)


def main():
    img = np.zeros((128, 128, 4), dtype=np.uint8)
    # Fill the whole atlas opaque so every UV sample stays solid.
    img[:, :] = COAT1
    paint_face(img)
    paint_hair(img)
    paint_shirt_and_belt(img)
    paint_coat(img)
    paint_arms(img)
    paint_legs(img)
    paint_katana(img)

    # Locked sample pixels used by the sculptor.
    put(img, 16, 16, SKIN1)
    put(img, 12, 22, SKIN_COOL)
    put(img, 54, 14, HAIR1)
    put(img, 56, 4, HAIR3)
    put(img, 14, 40, SHIRT1)
    put(img, 15, 38, SILVER)
    put(img, 22, 48, SILVER)
    put(img, 10, 49, BELT1)
    put(img, 8, 70, GLOVE1)
    put(img, 8, 69, GLOVE0)
    put(img, 8, 68, COAT3)
    put(img, 54, 60, TROUSER1)
    put(img, 54, 68, BOOT1)
    put(img, 54, 71, SOLE)
    put(img, 6, 88, WRAP0)
    put(img, 6, 82, GOLD)
    put(img, 6, 100, SAYA1)
    put(img, 6, 112, BRONZE)
    put(img, 6, 80, GOLD)

    img[:, :, 3] = 255
    Image.fromarray(img, "RGBA").save(SKIN_PATH)
    print(f"wrote {SKIN_PATH} opaque={int(np.sum(img[:, :, 3] == 255))}")


if __name__ == "__main__":
    main()
