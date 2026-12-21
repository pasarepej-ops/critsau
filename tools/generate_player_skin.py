#!/usr/bin/env python3
"""Paint the 128x128 player atlas to match the dark voxel swordsman reference.

Island layout stays locked to tools/sculpt_player_meshes.py so existing UVs
keep landing on fully opaque pixels. Unity ignores this script because it
lives outside Assets/.
"""
from __future__ import annotations

import os

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIN_PATH = os.path.join(ROOT, "My project (1)", "Assets", "Resources", "Textures", "PlayerSkin128.png")

# Locked palette: charcoal voxel cloth, pale anime skin, silver hardware, antique gold.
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
LASH = (16, 17, 21, 255)
BROW = (34, 30, 28, 255)
MOUTH = (156, 112, 108, 255)

COAT0 = (14, 15, 19, 255)
COAT1 = (20, 22, 27, 255)
COAT2 = (30, 32, 38, 255)
COAT3 = (42, 45, 53, 255)
COAT_SEAM = (10, 11, 14, 255)
COAT_EDGE = (52, 56, 64, 255)

SHIRT0 = (22, 24, 29, 255)
SHIRT1 = (32, 34, 40, 255)
SHIRT2 = (44, 47, 54, 255)
SHIRT_RIB = (18, 19, 23, 255)

TROUSER0 = (16, 17, 21, 255)
TROUSER1 = (22, 23, 28, 255)
TROUSER2 = (32, 34, 40, 255)
TROUSER3 = (42, 45, 52, 255)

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
SAYA0 = (22, 20, 18, 255)
SAYA1 = (32, 28, 24, 255)
SAYA2 = (44, 38, 32, 255)
SAYA3 = (28, 26, 24, 255)


def put(img, x, y, color):
    if 0 <= x < 128 and 0 <= y < 128:
        img[y, x] = color


def fill(img, x, y, w, h, color):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            put(img, xx, yy, color)


def voxel_fill(img, x, y, w, h, colors, salt=0):
    """Blocky 1px voxel squares with quiet value shifts, not static noise."""
    n = len(colors)
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            i = (xx * 3 + yy * 5 + salt + ((xx + yy) & 1)) % n
            # Occasional darker crevice so panels read as voxel cloth.
            if ((xx + salt) % 5 == 0) and ((yy + salt) % 4 == 0):
                put(img, xx, yy, colors[0])
            else:
                put(img, xx, yy, colors[i])


def paint_face(img):
    # Top of head: pale scalp under hair, slight cool shade at the rim.
    voxel_fill(img, 12, 2, 10, 10, (SKIN1, SKIN0, SKIN2, SKIN1), 2)
    for x in range(12, 22):
        put(img, x, 2, SKIN2)
        put(img, x, 11, SKIN3)
    put(img, 16, 6, SKIN0)
    put(img, 17, 6, SKIN0)

    # Underside of jaw / neck.
    voxel_fill(img, 22, 2, 10, 10, (SKIN2, SKIN3, SKIN_COOL, SKIN2), 4)
    for x in range(22, 32):
        put(img, x, 2, SKIN3)
        put(img, x, 11, SKIN_COOL)

    # Side heads: hair at the back edge, pale cheek, jaw shade at the bottom.
    for ox, flip in ((2, False), (22, True)):
        voxel_fill(img, ox, 12, 10, 10, (SKIN1, SKIN0, SKIN2, SKIN1), ox)
        for y in range(12, 18):
            put(img, ox if not flip else ox + 9, y, HAIR1)
            put(img, ox + 1 if not flip else ox + 8, y, HAIR2 if y % 2 == 0 else HAIR1)
        for x in range(ox, ox + 10):
            put(img, x, 19, SKIN2)
            put(img, x, 20, SKIN3)
            put(img, x, 21, SKIN_COOL)
        # Ear hint
        put(img, ox + 4, 16, SKIN2)
        put(img, ox + 4, 17, SKIN_WARM)

    # Front face, 10x10. Sharp anime eyes, stoic mouth, bang shadow on the forehead.
    face = [
        [SKIN2, SKIN3, SKIN2, SKIN1, SKIN1, SKIN1, SKIN1, SKIN2, SKIN3, SKIN2],
        [SKIN1, SKIN1, SKIN0, SKIN0, SKIN0, SKIN0, SKIN0, SKIN0, SKIN1, SKIN1],
        [SKIN1, BROW, BROW, BROW, SKIN1, SKIN1, BROW, BROW, BROW, SKIN1],
        [SKIN1, LASH, LASH, LASH, SKIN1, SKIN1, LASH, LASH, LASH, SKIN1],
        [SKIN1, LASH, SCLERA, IRIS, SKIN1, SKIN1, IRIS, SCLERA, LASH, SKIN1],
        [SKIN2, SKIN2, IRIS, IRIS, SKIN1, SKIN1, IRIS, IRIS, SKIN2, SKIN2],
        [SKIN1, SKIN1, SKIN2, SKIN1, SKIN0, SKIN2, SKIN1, SKIN2, SKIN1, SKIN1],
        [SKIN1, SKIN1, SKIN1, SKIN2, SKIN3, SKIN3, SKIN2, SKIN1, SKIN1, SKIN1],
        [SKIN2, SKIN2, SKIN1, MOUTH, MOUTH, MOUTH, MOUTH, SKIN1, SKIN2, SKIN2],
        [SKIN3, SKIN_COOL, SKIN3, SKIN3, SKIN3, SKIN3, SKIN3, SKIN3, SKIN_COOL, SKIN3],
    ]
    for y, row in enumerate(face):
        for x, color in enumerate(row):
            put(img, 12 + x, 12 + y, color)
    # Iris highlight
    put(img, 15, 16, SCLERA)
    put(img, 18, 16, SCLERA)
    # Soft bang shadow across the forehead so the hairline stays warm, never chalk-white.
    for x in range(13, 21):
        put(img, x, 12, SKIN3)

    # Back of head: hair cap over pale neck.
    voxel_fill(img, 32, 12, 10, 10, (HAIR1, HAIR0, HAIR2, HAIR1), 7)
    for x in range(32, 42):
        put(img, x, 19, SKIN2)
        put(img, x, 20, SKIN3)
        put(img, x, 21, SKIN_COOL)


def paint_hair(img):
    voxel_fill(img, 56, 2, 10, 10, (HAIR1, HAIR0, HAIR2, HAIR3, HAIR1), 1)
    voxel_fill(img, 46, 12, 10, 10, (HAIR1, HAIR2, HAIR0, HAIR3, HAIR1), 3)
    voxel_fill(img, 8, 26, 20, 6, (HAIR1, HAIR0, HAIR2, HAIR1, HAIR3), 5)
    # Strand highlights stay charcoal, never pale.
    for x, y in ((58, 4), (61, 6), (49, 14), (53, 17), (12, 27), (20, 29)):
        put(img, x, y, HAIR3)


def paint_shirt_and_belt(img):
    voxel_fill(img, 2, 32, 6, 11, (SHIRT0, SHIRT1, SHIRT2, SHIRT_RIB), 2)
    voxel_fill(img, 24, 32, 10, 11, (SHIRT0, SHIRT1, SHIRT2, SHIRT_RIB), 4)

    # Front shirt: ribbed placket, pale V-neck, two silver clasps.
    voxel_fill(img, 8, 32, 10, 11, (SHIRT0, SHIRT1, SHIRT_RIB, SHIRT2), 1)
    for y in range(32, 38):
        put(img, 12, y, SKIN1)
        put(img, 13, y, SKIN0)
    put(img, 11, 33, SKIN2)
    put(img, 14, 33, SKIN2)
    put(img, 12, 35, SILVER)
    put(img, 13, 35, SILVER_HI)
    put(img, 12, 38, SILVER)
    put(img, 13, 38, SILVER_DK)
    for y in range(32, 43):
        put(img, 8, y, SHIRT_RIB)
        put(img, 17, y, SHIRT_RIB)
        if y % 2 == 0:
            put(img, 10, y, SHIRT2)
            put(img, 15, y, SHIRT2)

    # Belt band used by BELT / BUCKLE samples. Keep leather dark and the buckle crisp.
    for y, shade in ((43, BELT1), (44, BELT0), (45, BELT1)):
        for x in range(2, 34):
            put(img, x, y, BELT2 if (x + y) % 5 == 0 else shade)
    put(img, 11, 43, SILVER_MID)
    put(img, 12, 43, SILVER)
    put(img, 13, 43, SILVER_HI)
    put(img, 12, 44, SILVER_MID)
    put(img, 11, 44, BELT0)
    put(img, 13, 44, BELT0)


def paint_coat(img):
    voxel_fill(img, 52, 26, 20, 8, (COAT1, COAT0, COAT2, COAT3, COAT1), 2)

    def coat_panel(x, y, w, h, salt, lapel=False):
        voxel_fill(img, x, y, w, h, (COAT1, COAT0, COAT2, COAT1, COAT3), salt)
        # Vertical fold seams
        for xx in range(x + 2, x + w - 1, 3):
            for yy in range(y, y + h):
                put(img, xx, yy, COAT_SEAM if yy % 3 else COAT0)
        # Edge piping
        for yy in range(y, y + h):
            put(img, x, yy, COAT0)
            put(img, x + w - 1, yy, COAT2)
        if lapel:
            for yy in range(y, y + h):
                put(img, x + 1, yy, COAT3)
                put(img, x + w - 2, yy, COAT3)
            # Flush silver studs on the lapel columns
            for yy in (y + 3, y + 7, y + 11):
                if yy < y + h:
                    put(img, x + 1, yy, SILVER)
                    put(img, x + w - 2, yy, SILVER)

    coat_panel(40, 34, 8, 14, 3)
    coat_panel(48, 34, 12, 14, 1, lapel=True)
    coat_panel(68, 34, 12, 14, 5)
    coat_panel(84, 34, 10, 12, 4)
    coat_panel(102, 34, 22, 12, 6)
    # Extra opaque coat leftovers from the previous atlas footprint.
    voxel_fill(img, 40, 26, 12, 8, (COAT1, COAT0, COAT2, COAT1), 8)
    voxel_fill(img, 84, 26, 20, 8, (COAT1, COAT2, COAT0, COAT3), 9)
    voxel_fill(img, 84, 46, 40, 2, (COAT0, COAT1, COAT2, COAT1), 10)


def paint_arms(img):
    def sleeve(x, y, w, salt):
        voxel_fill(img, x, y, w, 9, (COAT1, COAT0, COAT2, COAT3, COAT1), salt)
        for xx in range(x + 2, x + w - 1, 3):
            for yy in range(y, y + 9):
                put(img, xx, yy, COAT_SEAM if yy % 2 == 0 else COAT0)
        # Dark cuff band + one silver stud
        for xx in range(x, x + w):
            put(img, xx, y + 9, COAT3)
        put(img, x + w // 2, y + 9, SILVER)
        # Thin pale wrist, then dark glove
        for xx in range(x, x + w):
            put(img, xx, y + 10, GLOVE0)
            put(img, xx, y + 11, SKIN1)
            put(img, xx, y + 12, GLOVE1)
            put(img, xx, y + 13, GLOVE2 if xx % 2 == 0 else GLOVE0)

    sleeve(2, 58, 16, 2)
    sleeve(24, 58, 16, 5)


def paint_legs(img):
    def leg(x, salt):
        voxel_fill(img, x, 59, 5, 8, (TROUSER1, TROUSER0, TROUSER2, TROUSER3, TROUSER1), salt)
        # Knee crease
        for xx in range(x, x + 5):
            put(img, xx, 63, TROUSER0)
            put(img, xx, 64, TROUSER2)
        # Boot cuff, leather body, sole. No silver in the leather band:
        # the single boot stud is a mesh voxel, not a texture stripe.
        for xx in range(x, x + 5):
            put(img, xx, 67, BOOT3)
            put(img, xx, 68, BOOT1)
            put(img, xx, 69, BOOT2 if xx == x + 2 else BOOT1)
            put(img, xx, 70, BOOT0)
            put(img, xx, 71, BOOT0)
            put(img, xx, 72, SOLE)
        put(img, x + 1, 68, BOOT2)
        put(img, x + 3, 69, BOOT0)

    # Wider painted footprint than the 5px UV island, matching the previous atlas.
    for x0, salt in ((48, 1), (74, 4)):
        voxel_fill(img, x0, 59, 16, 8, (TROUSER1, TROUSER0, TROUSER2, TROUSER1), salt)
        for xx in range(x0, x0 + 16):
            put(img, xx, 67, BOOT3)
            put(img, xx, 68, BOOT1)
            put(img, xx, 69, BOOT1)
            put(img, xx, 70, BOOT0)
    leg(53, 2)
    leg(79, 6)
    # Sole samples used by SOLE voxels.
    for x in range(53, 58):
        put(img, x, 72, SOLE)
        put(img, x, 73, SOLE)
    for x in range(79, 84):
        put(img, x, 72, SOLE)
        put(img, x, 73, SOLE)


def paint_katana(img):
    # Kashira / pommel cap
    for y in (82, 83):
        for x in range(2, 12):
            put(img, x, y, BRONZE if x in (2, 11) else GOLD_DK)
        put(img, 6, y, GOLD)
        put(img, 7, y, GOLD_HI)

    # Antique gold tsuba with a darker underside row
    for x in range(2, 12):
        put(img, x, 84, GOLD_DK if x in (2, 11) else GOLD)
        put(img, x, 85, GOLD_DK if x in (2, 11) else GOLD_HI)
    put(img, 6, 84, GOLD_HI)
    put(img, 7, 85, GOLD)

    # Black tsuka-ito with small silver diamond openings, not a full checker.
    for y in range(86, 93):
        for x in range(2, 12):
            put(img, x, y, WRAP1 if (x + y) % 2 == 0 else WRAP0)
        # Sparse diamond wrap openings
        if y % 2 == 0:
            put(img, 4, y, SILVER)
            put(img, 8, y, SILVER_HI)
        else:
            put(img, 6, y, SILVER)
            put(img, 10, y, SILVER_DK)

    # Charcoal saya with a quiet center ridge and antique tip.
    for y in range(93, 107):
        for x in range(2, 12):
            if x in (2, 11):
                put(img, x, y, SAYA0)
            elif x in (5, 6):
                put(img, x, y, SAYA2)
            else:
                put(img, x, y, SAYA1 if (y + x) % 3 else SAYA3)
    for x in range(2, 12):
        put(img, x, 107, BRONZE if x in (2, 3, 10, 11) else GOLD_DK)
    put(img, 6, 107, BRONZE)
    put(img, 7, 107, GOLD_DK)


def preserve_opaque_footprint(img, previous):
    """Keep every previously opaque pixel opaque so old UVs cannot punch holes."""
    fallback = COAT1
    for y in range(128):
        for x in range(128):
            was_opaque = previous is not None and int(previous[y, x, 3]) == 255
            now_opaque = int(img[y, x, 3]) == 255
            if was_opaque and not now_opaque:
                img[y, x] = fallback
            if now_opaque:
                img[y, x, 3] = 255


def main():
    previous = None
    if os.path.exists(SKIN_PATH):
        previous = np.array(Image.open(SKIN_PATH).convert("RGBA"))

    img = np.zeros((128, 128, 4), dtype=np.uint8)
    paint_face(img)
    paint_hair(img)
    paint_shirt_and_belt(img)
    paint_coat(img)
    paint_arms(img)
    paint_legs(img)
    paint_katana(img)
    preserve_opaque_footprint(img, previous)

    # Accent pixels the sculptor samples by coordinate must stay on-palette.
    put(img, 16, 18, SKIN1)          # PIX skin
    put(img, 12, 21, SKIN_COOL)      # PIX skin_shadow
    put(img, 50, 16, HAIR1)          # PIX hair
    put(img, 58, 6, HAIR3)           # PIX hair_hi
    put(img, 12, 38, SHIRT1)         # PIX shirt
    put(img, 12, 35, SILVER)         # PIX silver / shirt clasp
    put(img, 12, 43, SILVER)         # PIX buckle
    put(img, 10, 43, BELT1)          # PIX belt
    put(img, 8, 70, GLOVE1)          # PIX glove
    put(img, 8, 69, SKIN1)           # PIX wrist
    put(img, 8, 67, COAT3)           # PIX cuff
    put(img, 55, 63, TROUSER1)       # PIX trouser
    put(img, 55, 69, BOOT1)          # PIX boot — dark leather, never silver
    put(img, 54, 69, BOOT1)          # PIX boot_stud leather neighbor
    put(img, 55, 72, SOLE)           # PIX sole
    put(img, 6, 87, WRAP0)           # PIX tsuka
    put(img, 5, 85, GOLD_HI)         # PIX tsuka_wrap neighbor on tsuba
    put(img, 6, 84, GOLD)            # PIX gold
    put(img, 6, 100, SAYA1)          # PIX saya
    put(img, 6, 107, BRONZE)         # PIX saya_tip
    put(img, 6, 82, GOLD)            # PIX pommel

    Image.fromarray(img, "RGBA").save(SKIN_PATH)
    opaque = int(np.sum(img[:, :, 3] == 255))
    print(f"wrote {SKIN_PATH} opaque={opaque}")


if __name__ == "__main__":
    main()
