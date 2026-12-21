#!/usr/bin/env python3
"""Verify BlockPlacer snaps 1x1x1 cubes onto the y=0 plane and block faces."""
from __future__ import annotations

import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PLACER_PATH = os.path.join(ROOT, "My project (1)", "Assets", "BlockPlacer.cs")


def snap_to_integer(value):
    return math.floor(value + 0.5)


def snap_to_half(value):
    return math.floor(value) + 0.5


def dominant_step(normal):
    ax, ay, az = abs(normal[0]), abs(normal[1]), abs(normal[2])
    if ax >= ay and ax >= az:
        return (math.copysign(1.0, normal[0]) if normal[0] != 0.0 else 0.0, 0.0, 0.0)
    if ay >= ax and ay >= az:
        return (0.0, math.copysign(1.0, normal[1]) if normal[1] != 0.0 else 0.0, 0.0)
    return (0.0, 0.0, math.copysign(1.0, normal[2]) if normal[2] != 0.0 else 0.0)


def get_place_position(hit_point, hit_normal, block_center=None):
    if block_center is not None:
        step = dominant_step(hit_normal)
        place = (
            block_center[0] + step[0],
            block_center[1] + step[1],
            block_center[2] + step[2],
        )
    else:
        place = (
            hit_point[0] + hit_normal[0] * 0.5,
            hit_point[1] + hit_normal[1] * 0.5,
            hit_point[2] + hit_normal[2] * 0.5,
        )
    return (snap_to_integer(place[0]), snap_to_half(place[1]), snap_to_integer(place[2]))


def almost(a, b, eps=1e-6):
    return abs(a - b) <= eps


def check_source():
    with open(PLACER_PATH, encoding="utf-8") as f:
        src = f.read()
    errors = []
    if "Mathf.Round(placePos.y)" in src:
        errors.append("BlockPlacer still rounds Y with Mathf.Round")
    if "SnapToHalf(placePos.y)" not in src:
        errors.append("BlockPlacer.GetPlacePosition does not snap Y with SnapToHalf")
    if "return Mathf.Floor(value) + 0.5f;" not in src:
        errors.append("SnapToHalf is not Floor(value) + 0.5")
    if "hit.collider.bounds.center" not in src:
        errors.append("Block face placement does not step from the hit block center")
    return errors


def main():
    errors = check_source()

    print("=== Plane stack at y=0 ===")
    stacked = []
    hit_point = (2.3, 0.0, -1.7)
    hit_normal = (0.0, 1.0, 0.0)
    center = None
    for i, expected_y in enumerate((0.5, 1.5, 2.5), start=1):
        pos = get_place_position(hit_point, hit_normal, center)
        lo, hi = pos[1] - 0.5, pos[1] + 0.5
        stacked.append((pos, lo, hi))
        print(f"block {i}: center={pos} span_y=[{lo:.1f}, {hi:.1f}]")
        if not almost(pos[1], expected_y):
            errors.append(f"plane stack block {i} center y {pos[1]} != {expected_y}")
        if not almost(lo, expected_y - 0.5) or not almost(hi, expected_y + 0.5):
            errors.append(f"plane stack block {i} Y bounds [{lo}, {hi}]")
        if not almost(pos[0], 2.0) or not almost(pos[2], -2.0):
            errors.append(f"plane stack block {i} XZ {pos[0], pos[2]} != (2, -2)")
        # Next click is the top face of the block just placed.
        center = pos
        hit_point = (pos[0], pos[1] + 0.5, pos[2])
        hit_normal = (0.0, 1.0, 0.0)

    if stacked:
        ceiling_bottom = stacked[2][1]
        gap = ceiling_bottom - 0.0
        print(f"2-block doorway gap above plane: {gap:.2f}")
        if not almost(gap, 2.0):
            errors.append(f"doorway gap {gap} != 2.0")

    print("=== Top / bottom / side faces ===")
    faces = (
        ("top", (0.0, 1.0, 0.0), lambda c: (c[0], c[1] + 1.0, c[2])),
        ("bottom", (0.0, -1.0, 0.0), lambda c: (c[0], c[1] - 1.0, c[2])),
        ("+x", (1.0, 0.0, 0.0), lambda c: (c[0] + 1.0, c[1], c[2])),
        ("-x", (-1.0, 0.0, 0.0), lambda c: (c[0] - 1.0, c[1], c[2])),
        ("+z", (0.0, 0.0, 1.0), lambda c: (c[0], c[1], c[2] + 1.0)),
        ("-z", (0.0, 0.0, -1.0), lambda c: (c[0], c[1], c[2] - 1.0)),
    )
    # Side-face hit Y values include exact edges and tiny float overshoot.
    side_offsets = (-0.5, -0.5 + 1e-5, -0.49, 0.0, 0.49, 0.5 - 1e-5, 0.5, 0.5 + 1e-5, -0.5 - 1e-5)
    float_deltas = (-1e-4, -1e-5, -1e-6, 0.0, 1e-6, 1e-5, 1e-4)

    for cy in (0.5, 1.5, 2.5):
        center = (3.0, cy, -4.0)
        for name, normal, expected_fn in faces:
            expected = expected_fn(center)
            expected = (
                snap_to_integer(expected[0]),
                snap_to_half(expected[1]),
                snap_to_integer(expected[2]),
            )
            hit_points = []
            if name in ("top", "bottom"):
                face_y = cy + (0.5 if name == "top" else -0.5)
                for dx in (-0.49, 0.0, 0.49):
                    for dz in (-0.49, 0.0, 0.49):
                        for d in float_deltas:
                            hit_points.append((center[0] + dx, face_y + d, center[2] + dz))
            else:
                if name in ("+x", "-x"):
                    face = (center[0] + (0.5 if name == "+x" else -0.5), center[2])
                    for oy in side_offsets:
                        for d in float_deltas:
                            hit_points.append((face[0] + d, cy + oy, face[1]))
                else:
                    face = (center[0], center[2] + (0.5 if name == "+z" else -0.5))
                    for oy in side_offsets:
                        for d in float_deltas:
                            hit_points.append((face[0], cy + oy, face[1] + d))

            for hp in hit_points:
                got = get_place_position(hp, normal, center)
                if not (
                    almost(got[0], expected[0])
                    and almost(got[1], expected[1])
                    and almost(got[2], expected[2])
                ):
                    errors.append(
                        f"center {center} {name} hit {hp} -> {got}, expected {expected}"
                    )
                    break
            else:
                print(f"center y={cy:.1f} {name:6} -> {expected} ({len(hit_points)} hits)")

        # Naive hit.point + normal * 0.5 then Floor+0.5 still has to land on
        # n+0.5 for interior top/bottom/side hits used while building.
        for name, normal, expected_fn in faces:
            expected_y = snap_to_half(expected_fn(center)[1])
            if name == "top":
                hp_y = cy + 0.5
            elif name == "bottom":
                hp_y = cy - 0.5
            else:
                hp_y = cy
            naive_y = snap_to_half(hp_y + normal[1] * 0.5)
            if not almost(naive_y, expected_y):
                errors.append(
                    f"naive Floor snap center {cy} {name} -> {naive_y}, expected {expected_y}"
                )

    print("=== Naive Floor side-edge drift (documents why face snaps use block center) ===")
    for cy, edge_y in ((0.5, 1.0), (1.5, 2.0), (2.5, 3.0)):
        naive = snap_to_half(edge_y + 0.0 * 0.5)
        print(f"side edge y={edge_y:.1f} naive Floor snap -> {naive:.1f} (hit block center {cy:.1f})")

    if errors:
        print("FAILED:")
        for e in errors:
            print(" -", e)
        return 1
    print("block placement verification passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
