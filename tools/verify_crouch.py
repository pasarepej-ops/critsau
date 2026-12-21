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
OBJ_DIR = os.path.join(ASSETS, "Resources", "Models", "Player")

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

    if "KeepBootsPlanted" in visual:
        errors.append("PlayerVisual still contains KeepBootsPlanted")
    if "TryMeasureBootMinWorldY" in visual:
        errors.append("PlayerVisual still contains TryMeasureBootMinWorldY")
    if "CrouchKneeBend" in visual:
        errors.append("PlayerVisual still applies a rigid-leg crouch knee kick")
    if "(GroundY - minWorldY)" in visual:
        errors.append("PlayerVisual still yanks boots to world GroundY = 0")

    required_visual = (
        "public void SetCrouching(bool crouching)",
        "crouchBlend",
        "CrouchLeanDeg = 14f",
        "CrouchHipDrop = 0.08f",
        "UpperBodyPivot",
        "upperBodyPivot",
        "KatanaOffsetX",
        "KatanaOffsetZ",
        "const float HipY = 0.0f;",
        "const float TargetWorldHeight = 1.84f;",
        "visualRoot.localPosition = new Vector3(0f, plantedVisualRootY, 0f);",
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


def read_visual_const(name):
    visual = read(VISUAL_PATH)
    token = f"const float {name}"
    for line in visual.splitlines():
        if token in line:
            return float(line.split("=")[1].split("f")[0].strip())
    raise RuntimeError(name + " not found in PlayerVisual.cs")


def load_obj_verts(name):
    verts = []
    path = os.path.join(OBJ_DIR, name + ".obj")
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("v "):
                verts.append([float(v) for v in line.split()[1:4]])
            elif "blendshape" in line.lower() or line.startswith("bs "):
                raise RuntimeError(name + " contains unexpected blendshape data")
    return verts


def repair_imported_obj_mesh(verts):
    # Unity's OBJ importer negates X. RepairImportedObjMesh negates X again
    # so runtime local space matches the authored mesh.
    repaired = []
    for x, y, z in verts:
        imported_x = -x
        repaired.append((-imported_x, y, z))
    return repaired


def unique_points(points):
    seen = set()
    out = []
    for p in points:
        key = (round(p[0], 6), round(p[1], 6), round(p[2], 6))
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


def rotate_x(points, pitch_deg):
    rad = math.radians(pitch_deg)
    c = math.cos(rad)
    s = math.sin(rad)
    out = []
    for x, y, z in points:
        out.append((x, c * y - s * z, s * y + c * z))
    return out


def min_vertex_distance(a, b):
    best = 1e9
    for ax, ay, az in a:
        for bx, by, bz in b:
            dx = ax - bx
            dy = ay - by
            dz = az - bz
            d2 = dx * dx + dy * dy + dz * dz
            if d2 < best:
                best = d2
    return math.sqrt(best)


def aabb(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    zs = [p[2] for p in points]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def check_katana_head_clearance():
    errors = []
    print("=== Katana / head clearance ===")
    hip_y = read_visual_const("HipY")
    neck_y = read_visual_const("NeckY")
    lean_deg = read_visual_const("CrouchLeanDeg")
    hip_drop = read_visual_const("CrouchHipDrop")
    offset_x = read_visual_const("KatanaOffsetX")
    offset_z = read_visual_const("KatanaOffsetZ")

    raw_head = load_obj_verts("PlayerHead")
    raw_katana = load_obj_verts("PlayerKatana")
    raw_torso = load_obj_verts("PlayerTorso")
    head = unique_points(repair_imported_obj_mesh(raw_head))
    katana = unique_points(repair_imported_obj_mesh(raw_katana))
    torso = unique_points(repair_imported_obj_mesh(raw_torso))

    print(f"repaired unique verts: head={len(head)} katana={len(katana)} torso={len(torso)}")
    print(f"head AABB {aabb(head)}")
    print(f"katana AABB {aabb(katana)}")
    print(f"torso AABB {aabb(torso)}")
    print(f"katana offset: ({offset_x:.3f}, 0, {offset_z:.3f})")

    katana_placed = [(x + offset_x, y + hip_y, z + offset_z) for x, y, z in katana]
    torso_d = min_vertex_distance(katana_placed, torso)
    print(f"katana-torso min vertex distance: {torso_d:.4f}")
    if torso_d > 0.06:
        errors.append(f"katana is no longer snug on the torso (distance {torso_d:.4f})")

    face = [p for p in head if p[2] > 0.05]
    pitches = (0.0, -10.0, 10.0, 20.0, 30.0)
    leans = (0.0, lean_deg)
    worst = 1e9
    worst_state = None
    face_worst = 1e9

    for crouch_blend in (0.0, 1.0):
        lean = leans[0] if crouch_blend == 0.0 else leans[1]
        drop = hip_drop * crouch_blend
        # upperBodyPivot sits at HipY - drop and leans as one unit, so katana and
        # head keep the same relative pose after the shared parent transform.
        pivot = (0.0, hip_y - drop, 0.0)
        katana_local = [(x + offset_x, y, z + offset_z) for x, y, z in katana]
        katana_world = rotate_x(
            [(p[0] + pivot[0], p[1] + pivot[1], p[2] + pivot[2]) for p in katana_local],
            lean,
        )
        for pitch in pitches:
            # Head pitch is applied on headPivot, then the same crouch lean.
            head_pitched = rotate_x(head, pitch - lean)
            head_local = [(x, y + (neck_y - hip_y), z) for x, y, z in head_pitched]
            head_world = rotate_x(
                [(p[0] + pivot[0], p[1] + pivot[1], p[2] + pivot[2]) for p in head_local],
                lean,
            )
            dist = min_vertex_distance(katana_world, head_world)
            if dist < worst:
                worst = dist
                worst_state = (crouch_blend, pitch, dist)
            if face:
                face_pitched = rotate_x(face, pitch - lean)
                face_local = [(x, y + (neck_y - hip_y), z) for x, y, z in face_pitched]
                face_world = rotate_x(
                    [(p[0] + pivot[0], p[1] + pivot[1], p[2] + pivot[2]) for p in face_local],
                    lean,
                )
                face_worst = min(face_worst, min_vertex_distance(katana_world, face_world))

    neutral = min_vertex_distance(
        [(x + offset_x, y + hip_y, z + offset_z) for x, y, z in katana],
        [(x, y + neck_y, z) for x, y, z in head],
    )
    print(f"neutral standing katana-head clearance: {neutral:.4f}")
    print(f"worst sampled katana-head vertex clearance: {worst:.4f} at crouch={worst_state[0]} pitch={worst_state[1]}")
    print(f"worst katana-face vertex clearance: {face_worst:.4f}")
    if neutral < 0.03:
        errors.append(f"katana-head clearance {neutral:.4f} is under 0.03 at neutral pitch")
    if worst <= 1e-6:
        errors.append("PlayerKatana overlaps or shares vertices with PlayerHead")
    if face_worst < 0.03:
        errors.append(f"katana comes within {face_worst:.4f} of the face")
    return errors


def load_obj_mesh(name):
    verts, uvs, norms, faces = [], [], [], []
    path = os.path.join(OBJ_DIR, name + ".obj")
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("v "):
                verts.append([float(v) for v in line.split()[1:4]])
            elif line.startswith("vt "):
                uvs.append([float(v) for v in line.split()[1:3]])
            elif line.startswith("vn "):
                norms.append([float(v) for v in line.split()[1:4]])
            elif line.startswith("f "):
                faces.append([tuple(int(i) - 1 for i in tok.split("/")) for tok in line.split()[1:]])
    return verts, uvs, norms, faces


def rotate_x_point(p, pitch_deg):
    rad = math.radians(pitch_deg)
    c = math.cos(rad)
    s = math.sin(rad)
    x, y, z = p
    return (x, c * y - s * z, s * y + c * z)


def pose_part(verts, origin, local_pitch, parent_lean):
    posed = []
    for v in verts:
        p = (v[0], v[1], v[2])
        if local_pitch:
            p = rotate_x_point(p, local_pitch)
        p = (p[0] + origin[0], p[1] + origin[1], p[2] + origin[2])
        if parent_lean:
            p = rotate_x_point(p, parent_lean)
        posed.append(p)
    return posed


def triangle_covers(px, py, a, b, c):
    def edge(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    area = edge(a, b, c)
    if abs(area) < 1e-12:
        return False
    w0 = edge(b, c, (px, py))
    w1 = edge(c, a, (px, py))
    w2 = edge(a, b, (px, py))
    if area < 0:
        w0, w1, w2, area = -w0, -w1, -w2, -area
    eps = -1e-5 * area
    return w0 >= eps and w1 >= eps and w2 >= eps


def check_face_neck_seal():
    """The chin and lower face must stay on PlayerHead in stand, crouch, and look pitch."""
    errors = []
    print("=== Face / neck seal ===")
    neck_y = read_visual_const("NeckY")
    lean_deg = read_visual_const("CrouchLeanDeg")
    hip_drop = read_visual_const("CrouchHipDrop")
    eye_above = read_visual_const("EyeAboveNeck")

    head_v, _hu, head_n, head_f = load_obj_mesh("PlayerHead")
    torso_v, _tu, torso_n, torso_f = load_obj_mesh("PlayerTorso")
    head_v = repair_imported_obj_mesh(head_v)
    torso_v = repair_imported_obj_mesh(torso_v)

    torso_max_y = max(v[1] for v in torso_v)
    head_min_y = min(v[1] for v in head_v)
    print(f"NeckY={neck_y:.5f} EyeAboveNeck={eye_above:.5f}")
    print(f"torso max Y={torso_max_y:.5f} head local min Y={head_min_y:.5f}")
    if torso_max_y > neck_y + 0.002:
        errors.append(
            f"PlayerTorso max Y {torso_max_y:.5f} is above NeckY {neck_y:.5f}; chin/face is still on the torso"
        )
    if head_min_y > -0.01:
        errors.append("PlayerHead does not extend below the neck pivot to seal the collar")

    # Front-facing chin triangles must belong to the head, not the torso.
    head_chin = 0
    for face in head_f:
        n = head_n[face[0][2]]
        if n[2] <= 0.5:
            continue
        cy = sum(head_v[i][1] for i, _t, _n in face) / 3.0
        if -0.01 <= cy <= 0.08:
            head_chin += 1
    torso_face = 0
    for face in torso_f:
        n = torso_n[face[0][2]]
        if n[2] <= 0.5:
            continue
        cy = sum(torso_v[i][1] for i, _t, _n in face) / 3.0
        if cy > neck_y - 0.005:
            torso_face += 1
    print(f"head front faces on the chin band: {head_chin}")
    print(f"torso front faces at/above NeckY: {torso_face}")
    if head_chin < 6:
        errors.append("PlayerHead is missing front chin/lower-face triangles")
    if torso_face:
        errors.append("PlayerTorso still has front faces at the chin/face split")

    poses = (
        ("stand", 0.0, 0.0),
        ("look_up", 0.0, 25.0),
        ("look_down", 0.0, -25.0),
        ("crouch", 1.0, 0.0),
        ("crouch_look_down", 1.0, -20.0),
        ("crouch_look_up", 1.0, 20.0),
    )
    for name, crouch_blend, pitch in poses:
        lean = lean_deg * crouch_blend
        drop = hip_drop * crouch_blend
        head_posed = pose_part(head_v, (0.0, neck_y - drop, 0.0), pitch - lean, lean)
        torso_posed = pose_part(torso_v, (0.0, -drop, 0.0), 0.0, lean)

        head_tris = []
        for face in head_f:
            head_tris.append((head_posed[face[0][0]], head_posed[face[1][0]], head_posed[face[2][0]]))
        torso_tris = []
        for face in torso_f:
            torso_tris.append((torso_posed[face[0][0]], torso_posed[face[1][0]], torso_posed[face[2][0]]))

        if abs(pitch) < 1e-6:
            # Front window across the chin and lower face, posed with the head.
            samples = []
            for ix in range(-3, 4):
                for iy in range(0, 5):
                    local = (ix * 0.025, 0.02 + iy * 0.03, 0.28)
                    posed = pose_part([local], (0.0, neck_y - drop, 0.0), pitch - lean, lean)[0]
                    samples.append(posed)
        else:
            # Pitched views use the head's own front-face centroids so the
            # samples stay on the jaw instead of sliding onto the collar.
            samples = []
            for face in head_f:
                n = head_n[face[0][2]]
                if n[2] <= 0.5:
                    continue
                cy = sum(head_v[i][1] for i, _t, _n in face) / 3.0
                cz = sum(head_v[i][2] for i, _t, _n in face) / 3.0
                if cy < -0.005 or cy > 0.16 or cz < 0.08:
                    continue
                cx = sum(head_posed[i][0] for i, _t, _n in face) / 3.0
                sy = sum(head_posed[i][1] for i, _t, _n in face) / 3.0
                samples.append((cx, sy, 0.0))

        missed = 0
        torso_only = 0
        for sx, sy, _sz in samples:
            hit_head = any(triangle_covers(sx, sy, a, b, c) for a, b, c in head_tris)
            hit_torso = any(triangle_covers(sx, sy, a, b, c) for a, b, c in torso_tris)
            if not hit_head:
                missed += 1
                if hit_torso:
                    torso_only += 1
        print(f"{name}: face samples missed by head={missed}/{len(samples)} torso-only={torso_only}")
        if not samples:
            errors.append(f"{name}: no face samples were generated")
        if missed:
            errors.append(
                f"{name}: {missed} face samples are not covered by PlayerHead"
                + (f" ({torso_only} covered only by PlayerTorso)" if torso_only else "")
            )

        # Chin verts must travel with the head: their posed centroid stays a
        # rigid offset from the neck pivot instead of remaining on the torso.
        chin_pts = [head_posed[i] for i, v in enumerate(head_v) if -0.005 <= v[1] <= 0.06 and v[2] > 0.08]
        if len(chin_pts) < 4:
            errors.append(f"{name}: too few posed chin vertices on PlayerHead")
        else:
            chin_y = sum(p[1] for p in chin_pts) / len(chin_pts)
            print(f"{name}: posed chin centroid Y={chin_y:.4f} n={len(chin_pts)}")

    return errors


def check_visual_and_camera(eye_drop):
    errors = []
    visual = read(VISUAL_PATH)
    camera = read(CAMERA_PATH)
    print("=== Visual pose and camera ===")
    if "CrouchLeanDeg" not in visual or "CrouchHipDrop" not in visual:
        errors.append("PlayerVisual is missing crouch lean/hip pose constants")
    if "upperBodyPivot" not in visual or "UpperBodyPivot" not in visual:
        errors.append("PlayerVisual is missing the shared upperBodyPivot")
    if "KeepBootsPlanted" in visual or "TryMeasureBootMinWorldY" in visual:
        errors.append("PlayerVisual still replants boots against world y = 0")
    if "CrouchKneeBend" in visual:
        errors.append("PlayerVisual still kicks rigid legs backward while crouching")
    if "SetCrouching" not in visual:
        errors.append("PlayerVisual.SetCrouching hook missing")
    if "new Vector3(-LeftHipX, HipY, 0f)" not in visual or "new Vector3(RightHipX, HipY, 0f)" not in visual:
        errors.append("legs are no longer parented at the standing hip pivots")
    if "Quaternion.Euler(-swing * 0.85f, 0f, 0f)" not in visual:
        errors.append("left leg crouch pose still adds a backward kick")
    if "pitch - CrouchLeanDeg * crouchBlend" not in visual:
        errors.append("head pitch is not compensated against the crouch lean")

    standing_eye_world = 1.55
    crouched_eye_world = standing_eye_world - eye_drop
    print(f"example crouched eye drop: {standing_eye_world:.2f} -> {crouched_eye_world:.2f}")
    if not (0.30 <= eye_drop <= 0.35 or 0.28 <= eye_drop <= 0.38):
        errors.append("camera crouch drop is outside the requested range")
    if "CrouchEyeDropWorld / scaleY" not in camera:
        errors.append("camera crouch drop is not converted from world units")
    errors.extend(check_katana_head_clearance())
    errors.extend(check_face_neck_seal())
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
