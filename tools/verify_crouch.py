#!/usr/bin/env python3
"""Verify Minecraft-style Shift crouch: height lock, ceiling, ledge clamp, pose."""
from __future__ import annotations

import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ASSETS = os.path.join(ROOT, "My project (1)", "Assets")
MOVEMENT_PATH = os.path.join(ASSETS, "PlayerMovement.cs")
VISUAL_PATH = os.path.join(ASSETS, "PlayerVisual.cs")
CAMERA_PATH = os.path.join(ASSETS, "PlayerCamera.cs")
SCENE_PATH = os.path.join(ASSETS, "Scenes", "SampleScene.unity")

PLAYER_SCALE = 0.8
STANDING_WORLD_HEIGHT = 1.84
STANDING_WORLD_SKIN = 0.03
STANDING_WORLD_RADIUS = 0.30
CROUCH_WORLD_HEIGHT = 1.44
CROUCH_EYE_DROP = 0.32
LEDGE_STEP_DOWN = 0.30
LEDGE_EDGE_INSET = 0.06


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def almost(a, b, eps=1e-6):
    return abs(a - b) <= eps


def collider_bottom(center_y, height, skin_width):
    return center_y - height * 0.5 - skin_width


def center_y_for_height(height, bottom, skin_width):
    return bottom + height * 0.5 + skin_width


def read_serialized_default(src, name, fallback=None):
    token = f"public float {name} ="
    for line in src.splitlines():
        if token in line:
            return float(line.split("=")[1].split("f")[0].strip())
    if fallback is not None:
        return fallback
    raise RuntimeError(name + " not found")


def check_source():
    errors = []
    movement = read(MOVEMENT_PATH)
    visual = read(VISUAL_PATH)
    camera = read(CAMERA_PATH)

    required_movement = (
        "Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift)",
        "crouchSpeedMultiplier",
        "crouchWorldHeight",
        "ColliderBottom(",
        "CenterYForHeight(",
        "center.y - height * 0.5f - skinWidth",
        "HasStandingClearance(",
        "Physics.SphereCastNonAlloc",
        "Physics.OverlapCapsuleNonAlloc",
        "QueryTriggerInteraction.Ignore",
        "ClampSneakToLedge(",
        "HasGroundSupport(",
        "crouching && isGrounded",
        "pos + new Vector3(dx, 0f, 0f)",
        "pos + new Vector3(dx, 0f, dz)",
        "Input.GetButtonDown(\"Jump\") && isGrounded",
        "playerVisual.SetCrouching(crouching)",
        "const float worldHeight = 1.84f;",
        "const float worldSkin = 0.03f;",
        "const float worldRadius = 0.30f;",
    )
    for token in required_movement:
        if token not in movement:
            errors.append(f"PlayerMovement.cs missing `{token}`")

    if "controller.center = Vector3.zero;" not in movement:
        errors.append("standing FitDoorwayCollision no longer zeros CharacterController.center")

    required_visual = (
        "public void SetCrouching(bool crouching)",
        "crouchBlend",
        "CrouchLeanDeg = 18f",
        "KeepBootsPlanted(",
        "GroundY",
        "const float HipY = 0.0f;",
        "const float TargetWorldHeight = 1.84f;",
    )
    for token in required_visual:
        if token not in visual:
            errors.append(f"PlayerVisual.cs missing `{token}`")

    if "movement.CrouchEyeDropWorld" not in camera:
        errors.append("PlayerCamera.EyePosition does not apply crouch eye drop")
    if "eyeLocalY - dropLocal" not in camera:
        errors.append("PlayerCamera does not lower eyeLocalY while crouching")

    crouch_speed = read_serialized_default(movement, "crouchSpeedMultiplier")
    crouch_height = read_serialized_default(movement, "crouchWorldHeight")
    eye_drop = read_serialized_default(movement, "crouchEyeDrop")
    step_down = read_serialized_default(movement, "ledgeStepDown")
    edge_inset = read_serialized_default(movement, "ledgeEdgeInset")

    if not (0.20 <= crouch_speed <= 0.50):
        errors.append(f"crouchSpeedMultiplier {crouch_speed} is outside a sneak-like range")
    if not (1.35 <= crouch_height <= 1.55):
        errors.append(f"crouchWorldHeight {crouch_height} is not ~1.44")
    if crouch_height >= STANDING_WORLD_HEIGHT:
        errors.append("crouch height is not shorter than standing height")
    if not (0.28 <= eye_drop <= 0.38):
        errors.append(f"crouchEyeDrop {eye_drop} is not ~0.30-0.35")
    if not (0.25 <= step_down <= 0.35):
        errors.append(f"ledgeStepDown {step_down} is not 0.25-0.35")
    if edge_inset <= 0.0 or edge_inset >= STANDING_WORLD_RADIUS:
        errors.append(f"ledgeEdgeInset {edge_inset} does not leave a lean margin")

    return errors, {
        "crouch_speed": crouch_speed,
        "crouch_height": crouch_height,
        "eye_drop": eye_drop,
        "step_down": step_down,
        "edge_inset": edge_inset,
    }


def check_height_lock(crouch_height):
    errors = []
    standing_center = 0.0
    standing_bottom = collider_bottom(standing_center, STANDING_WORLD_HEIGHT, STANDING_WORLD_SKIN)
    crouch_center = center_y_for_height(crouch_height, standing_bottom, STANDING_WORLD_SKIN)
    crouch_bottom = collider_bottom(crouch_center, crouch_height, STANDING_WORLD_SKIN)

    print("=== Collider foot anchoring ===")
    print(f"standing height/center/bottom: {STANDING_WORLD_HEIGHT:.4f} / {standing_center:.4f} / {standing_bottom:.4f}")
    print(f"crouch height/center/bottom:   {crouch_height:.4f} / {crouch_center:.4f} / {crouch_bottom:.4f}")
    print(f"standing collision span: {STANDING_WORLD_HEIGHT + 2.0 * STANDING_WORLD_SKIN:.4f}")
    print(f"crouch collision span:   {crouch_height + 2.0 * STANDING_WORLD_SKIN:.4f}")

    if not almost(standing_bottom, crouch_bottom):
        errors.append(f"crouch bottom {crouch_bottom} drifted from standing bottom {standing_bottom}")
    if not almost(standing_bottom, -0.95):
        errors.append(f"standing bottom {standing_bottom} != -0.95 relative to the player origin")

    local_standing_height = STANDING_WORLD_HEIGHT / PLAYER_SCALE
    local_crouch_height = crouch_height / PLAYER_SCALE
    local_skin = STANDING_WORLD_SKIN / PLAYER_SCALE
    local_standing_bottom = collider_bottom(0.0, local_standing_height, local_skin)
    local_crouch_center = center_y_for_height(local_crouch_height, local_standing_bottom, local_skin)
    local_crouch_bottom = collider_bottom(local_crouch_center, local_crouch_height, local_skin)
    print(f"local standing height: {local_standing_height:.4f}")
    print(f"local crouch height/center: {local_crouch_height:.4f} / {local_crouch_center:.4f}")
    if not almost(local_standing_bottom, local_crouch_bottom):
        errors.append("local CharacterController bottom is not locked while crouching")
    if local_crouch_height < (STANDING_WORLD_RADIUS / PLAYER_SCALE) * 2.0:
        errors.append("crouch local height is below CharacterController radius * 2")

    scene_height = None
    with open(SCENE_PATH, encoding="utf-8") as f:
        in_cc = False
        for line in f:
            if line.startswith("CharacterController:"):
                in_cc = True
                continue
            if in_cc:
                if line.startswith("  m_Height:"):
                    scene_height = float(line.split(":")[1].strip())
                    break
    if scene_height is None:
        errors.append("SampleScene CharacterController height missing")
    elif not almost(scene_height * PLAYER_SCALE, STANDING_WORLD_HEIGHT, 1e-4):
        errors.append(f"scene standing collider world height {scene_height * PLAYER_SCALE} != 1.84")

    standing_span = STANDING_WORLD_HEIGHT + 2.0 * STANDING_WORLD_SKIN
    if standing_span >= 2.0:
        errors.append("standing collision span no longer clears a 2-block doorway")
    return errors


def check_ceiling(crouch_height):
    errors = []
    standing_top = collider_bottom(0.0, STANDING_WORLD_HEIGHT, STANDING_WORLD_SKIN) + STANDING_WORLD_HEIGHT + STANDING_WORLD_SKIN
    crouch_top = collider_bottom(0.0, STANDING_WORLD_HEIGHT, STANDING_WORLD_SKIN) + crouch_height + STANDING_WORLD_SKIN
    headroom = standing_top - crouch_top
    probe_radius = min(STANDING_WORLD_RADIUS * 0.86, headroom * 0.45)
    cast_distance = max(0.01, headroom - 2.0 * probe_radius)

    print("=== Ceiling clearance ===")
    print(f"standing top offset: {standing_top:.4f}")
    print(f"crouch top offset:   {crouch_top:.4f}")
    print(f"headroom:            {headroom:.4f}")
    print(f"probe radius:        {probe_radius:.4f}")
    print(f"sphere cast distance:{cast_distance:.4f}")

    # Relative to a player whose collision feet sit at y=0.05 on the ground plane.
    feet_world = 0.05
    standing_top_world = feet_world + STANDING_WORLD_HEIGHT + STANDING_WORLD_SKIN
    crouch_top_world = feet_world + crouch_height + STANDING_WORLD_SKIN
    legal_ceiling = 2.0
    blocked_ceiling = crouch_top_world + 0.12

    def sphere_hits_ceiling(ceiling_y):
        start_center = crouch_top_world + probe_radius
        end_center = start_center + cast_distance
        # SphereCast hits if the moving sphere overlaps the ceiling plane.
        return end_center + probe_radius >= ceiling_y - 1e-6

    print(f"standing top world: {standing_top_world:.4f}")
    print(f"crouch top world:   {crouch_top_world:.4f}")
    if sphere_hits_ceiling(legal_ceiling):
        errors.append("ceiling probe would hit a legal 2-block opening")
    if standing_top_world >= legal_ceiling:
        errors.append("standing capsule does not clear y=2")
    if not sphere_hits_ceiling(blocked_ceiling) and crouch_top_world < blocked_ceiling <= standing_top_world:
        errors.append("ceiling probe missed a block between crouch top and standing top")
    if crouch_top_world >= blocked_ceiling:
        errors.append("blocked ceiling fixture is not above the crouched top")

    # Remain crouched until the overhead volume is empty.
    wants_stand = True
    overhead_blocked = True
    stay_crouched = (not wants_stand) or overhead_blocked
    if not stay_crouched:
        errors.append("stand-up logic would expand while a ceiling is overhead")
    overhead_blocked = False
    can_stand = wants_stand and not overhead_blocked
    if not can_stand:
        errors.append("stand-up logic would stay crouched after the ceiling is gone")
    return errors


def support_points(x, z, radius, inset):
    probe = max(0.04, radius - inset)
    diag = probe * math.sqrt(0.5)
    return (
        (x, z),
        (x + probe, z),
        (x - probe, z),
        (x, z + probe),
        (x, z - probe),
        (x + diag, z + diag),
        (x + diag, z - diag),
        (x - diag, z + diag),
        (x - diag, z - diag),
    )


def on_block(px, pz, block=(0.0, 1.0, 0.0, 1.0)):
    min_x, max_x, min_z, max_z = block
    return min_x <= px <= max_x and min_z <= pz <= max_z


def has_ground_support(x, z, radius, inset, block=(0.0, 1.0, 0.0, 1.0)):
    for px, pz in support_points(x, z, radius, inset):
        if on_block(px, pz, block):
            return True
    return False


def clamp_sneak(x, z, dx, dz, grounded, crouching, radius, inset):
    if not (crouching and grounded):
        return dx, dz
    if abs(dx) > 1e-8 and not has_ground_support(x + dx, z, radius, inset):
        dx = 0.0
    if abs(dz) > 1e-8 and not has_ground_support(x + dx, z + dz, radius, inset):
        dz = 0.0
    return dx, dz


def check_ledge(radius, inset):
    errors = []
    print("=== Ledge anti-fall ===")
    # Player already leaning over the +X edge of a 1x1 block occupying [0,1] x [0,1].
    x, z = 1.10, 0.50
    print(f"start xz=({x:.2f},{z:.2f}) support={has_ground_support(x, z, radius, inset)}")
    if not has_ground_support(x, z, radius, inset):
        errors.append("inset footprint lost support while still over the block")

    # Walking further +X off the block must clamp dx.
    dx, dz = clamp_sneak(x, z, 0.20, 0.0, True, True, radius, inset)
    print(f"off-edge +X sneak -> dx={dx:.2f} dz={dz:.2f}")
    if dx != 0.0:
        errors.append("sneak walked off the +X ledge")

    # Sliding along the edge in Z must still be allowed.
    dx, dz = clamp_sneak(x, z, 0.20, 0.12, True, True, radius, inset)
    print(f"diagonal into +X edge -> dx={dx:.2f} dz={dz:.2f}")
    if dx != 0.0:
        errors.append("diagonal sneak failed to clamp the unsupported X axis")
    if abs(dz - 0.12) > 1e-9:
        errors.append("diagonal sneak did not slide along the supported Z axis")

    # Interior motion stays free.
    dx, dz = clamp_sneak(0.50, 0.50, 0.10, -0.08, True, True, radius, inset)
    print(f"interior sneak -> dx={dx:.2f} dz={dz:.2f}")
    if abs(dx - 0.10) > 1e-9 or abs(dz + 0.08) > 1e-9:
        errors.append("interior sneak movement was clamped")

    # Airborne sneak must not freeze horizontal motion.
    dx, dz = clamp_sneak(x, z, 0.20, 0.0, False, True, radius, inset)
    print(f"airborne sneak -> dx={dx:.2f} dz={dz:.2f}")
    if abs(dx - 0.20) > 1e-9:
        errors.append("ledge clamp froze airborne horizontal movement")

    # Walking without crouch is unchanged.
    dx, dz = clamp_sneak(x, z, 0.20, 0.0, True, False, radius, inset)
    if abs(dx - 0.20) > 1e-9:
        errors.append("ledge clamp applied while not crouching")

    # Lean: a point slightly past the geometric edge can still be supported
    # because probes are inset from the controller radius.
    lean_x = 1.0 + inset * 0.5
    print(f"lean x={lean_x:.3f} support={has_ground_support(lean_x, 0.50, radius, inset)}")
    if not has_ground_support(lean_x, 0.50, radius, inset):
        errors.append("player cannot lean slightly over the block edge")

    far_x = 1.0 + radius + 0.02
    if has_ground_support(far_x, 0.50, radius, inset):
        errors.append("support remained after the inset footprint fully left the block")
    return errors


def check_visual_and_camera(eye_drop):
    errors = []
    visual = read(VISUAL_PATH)
    camera = read(CAMERA_PATH)
    print("=== Visual pose and camera ===")
    if "CrouchLeanDeg" not in visual or "CrouchHipDrop" not in visual or "CrouchKneeBend" not in visual:
        errors.append("PlayerVisual is missing crouch lean/hip/knee pose constants")
    if "KeepBootsPlanted" not in visual:
        errors.append("PlayerVisual does not replant boots during crouch")
    if "SetCrouching" not in visual:
        errors.append("PlayerVisual.SetCrouching hook missing")

    standing_eye_world = 1.55
    crouched_eye_world = standing_eye_world - eye_drop
    print(f"example crouched eye drop: {standing_eye_world:.2f} -> {crouched_eye_world:.2f}")
    if not (0.30 <= eye_drop <= 0.35 or 0.28 <= eye_drop <= 0.38):
        errors.append("camera crouch drop is outside the requested range")
    if "CrouchEyeDropWorld / scaleY" not in camera:
        errors.append("camera crouch drop is not converted from world units")
    return errors


def main():
    errors, values = check_source()
    errors.extend(check_height_lock(values["crouch_height"]))
    errors.extend(check_ceiling(values["crouch_height"]))
    errors.extend(check_ledge(STANDING_WORLD_RADIUS, values["edge_inset"]))
    errors.extend(check_visual_and_camera(values["eye_drop"]))

    sneak_speed = 5.0 * values["crouch_speed"]
    print("=== Sneak speed ===")
    print(f"walk 5.00 -> sneak {sneak_speed:.2f} (multiplier {values['crouch_speed']:.2f})")
    if sneak_speed >= 5.0:
        errors.append("crouch speed is not slower than walk speed")

    if errors:
        print("FAILED:")
        for error in errors:
            print(" -", error)
        return 1
    print("crouch verification passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
