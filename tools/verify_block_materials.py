#!/usr/bin/env python3
"""Verify block textures, URP Opaque materials, and ground tiling."""
from __future__ import annotations

import os
import re
import sys

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ASSETS = os.path.join(ROOT, "My project (1)", "Assets")
SCENE_PATH = os.path.join(ASSETS, "Scenes", "SampleScene.unity")
TEXTURE_DIR = os.path.join(ASSETS, "Textures")

TEXTURES = {
    "Dirt.png": {
        "guid": "14fa452e14d84132a334490e9f722326",
        "min_unique": 8,
    },
    "Stone.png": {
        "guid": "7faff070059247c18bb4113df14f4aa9",
        "min_unique": 8,
    },
    "Wood.png": {
        "guid": "71fb9468d44f48ccbb6be4bc0f028476",
        "min_unique": 8,
    },
}

BLOCK_MATERIALS = {
    "Dirt.mat": {
        "guid": "9dad8f4a011998247abaddafe827425e",
        "texture_guid": TEXTURES["Dirt.png"]["guid"],
        "scale": (1.0, 1.0),
        "base_color": (1.0, 1.0, 1.0, 1.0),
        "color": (1.0, 1.0, 1.0, 1.0),
        "smoothness": 0.15,
        "metallic": 0.0,
    },
    "Stone.mat": {
        "guid": "ac8993be850958b43b977782b297469a",
        "texture_guid": TEXTURES["Stone.png"]["guid"],
        "scale": (1.0, 1.0),
        "base_color": (1.0, 1.0, 1.0, 1.0),
        "color": (1.0, 1.0, 1.0, 1.0),
        "smoothness": 0.25,
        "metallic": 0.0,
    },
    "Wood.mat": {
        "guid": "b15d03a2b18cf3d46b16acced0afb78f",
        "texture_guid": TEXTURES["Wood.png"]["guid"],
        "scale": (1.0, 1.0),
        "base_color": (1.0, 1.0, 1.0, 1.0),
        "color": (1.0, 1.0, 1.0, 1.0),
        "smoothness": 0.2,
        "metallic": 0.0,
    },
    "Ground.mat": {
        "guid": "3e74565451f44de187f661dda4c0af24",
        "texture_guid": TEXTURES["Dirt.png"]["guid"],
        "scale": (200.0, 200.0),
        "base_color": (1.0, 1.0, 1.0, 1.0),
        "color": (1.0, 1.0, 1.0, 1.0),
        "smoothness": 0.15,
        "metallic": 0.0,
    },
}

BLOCK_PREFABS = {
    "DirtBlock.prefab": "9dad8f4a011998247abaddafe827425e",
    "StoneBlock.prefab": "ac8993be850958b43b977782b297469a",
    "WoodBlock.prefab": "b15d03a2b18cf3d46b16acced0afb78f",
}

FLOAT_RE = re.compile(r"^\s+- (_[A-Za-z0-9]+):\s+([-+0-9.eE]+)\s*$")
COLOR_RE = re.compile(
    r"^\s+- (_[A-Za-z0-9]+):\s+\{r:\s*([-+0-9.eE]+),\s*g:\s*([-+0-9.eE]+),"
    r"\s*b:\s*([-+0-9.eE]+),\s*a:\s*([-+0-9.eE]+)\}\s*$"
)
GUID_RE = re.compile(r"guid:\s*([0-9a-fA-F]+)")
TEX_RE = re.compile(
    r"m_Texture:\s+\{fileID:\s*(\d+),\s*guid:\s*([0-9a-fA-F]+),\s*type:\s*(\d+)\}"
)
SCALE_RE = re.compile(r"m_Scale:\s+\{x:\s*([-+0-9.eE]+),\s*y:\s*([-+0-9.eE]+)\}")
META_GUID_RE = re.compile(r"^guid:\s*([0-9a-f]{32})\s*$", re.M)


def almost(a, b, eps=1e-6):
    return abs(a - b) <= eps


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def parse_material(path):
    text = read_text(path)
    floats = {}
    colors = {}
    keywords = []
    disabled_passes = []
    render_type = None
    custom_queue = None
    tex_envs = {}
    in_keywords = False
    in_disabled = False
    in_tags = False
    current_tex = None

    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("  m_ValidKeywords:"):
            in_keywords = True
            in_disabled = False
            in_tags = False
            if line.endswith("[]"):
                in_keywords = False
            continue
        if line.startswith("  disabledShaderPasses:"):
            in_disabled = True
            in_keywords = False
            in_tags = False
            if line.endswith("[]"):
                in_disabled = False
            continue
        if line.startswith("  stringTagMap:"):
            in_tags = True
            in_keywords = False
            in_disabled = False
            if line.endswith("{}"):
                in_tags = False
            continue
        if line.startswith("  m_") or line.startswith("  stringTagMap"):
            if not line.startswith("  m_ValidKeywords") and not line.startswith("  m_InvalidKeywords"):
                in_keywords = False
            if not line.startswith("  disabledShaderPasses"):
                in_disabled = False
        if in_keywords:
            if line.startswith("  - "):
                keywords.append(line[4:].strip())
                continue
            in_keywords = False
        if in_disabled:
            if line.startswith("  - "):
                disabled_passes.append(line[4:].strip())
                continue
            in_disabled = False
        if in_tags:
            if "RenderType:" in line:
                render_type = line.split("RenderType:", 1)[1].strip()
                continue
            if line.startswith("  ") and not line.startswith("    "):
                in_tags = False
        if line.startswith("  m_CustomRenderQueue:"):
            custom_queue = int(line.split(":", 1)[1].strip())
        tex_name = re.match(r"^\s+- (_[A-Za-z0-9]+):\s*$", line)
        if tex_name:
            current_tex = tex_name.group(1)
            tex_envs.setdefault(current_tex, {})
            continue
        if current_tex:
            tex_match = TEX_RE.search(line)
            if tex_match:
                tex_envs[current_tex]["fileID"] = int(tex_match.group(1))
                tex_envs[current_tex]["guid"] = tex_match.group(2)
                tex_envs[current_tex]["type"] = int(tex_match.group(3))
            scale_match = SCALE_RE.search(line)
            if scale_match:
                tex_envs[current_tex]["scale"] = (
                    float(scale_match.group(1)),
                    float(scale_match.group(2)),
                )
            if line.startswith("        m_Offset:"):
                current_tex = None
        float_match = FLOAT_RE.match(line)
        if float_match:
            floats[float_match.group(1)] = float(float_match.group(2))
            continue
        color_match = COLOR_RE.match(line)
        if color_match:
            colors[color_match.group(1)] = tuple(float(color_match.group(i)) for i in range(2, 6))

    return {
        "text": text,
        "floats": floats,
        "colors": colors,
        "keywords": keywords,
        "disabled_passes": disabled_passes,
        "render_type": render_type,
        "custom_queue": custom_queue,
        "tex_envs": tex_envs,
    }


def find_mat_files():
    mats = []
    for dirpath, _, filenames in os.walk(ASSETS):
        for name in filenames:
            if name.endswith(".mat"):
                mats.append(os.path.join(dirpath, name))
    return sorted(mats)


def check_textures():
    errors = []
    folder_meta = os.path.join(ASSETS, "Textures.meta")
    if not os.path.isfile(folder_meta):
        errors.append("missing Assets/Textures.meta")
    else:
        folder_text = read_text(folder_meta)
        if "folderAsset: yes" not in folder_text:
            errors.append("Textures.meta is not a folder asset")
        match = META_GUID_RE.search(folder_text)
        if not match:
            errors.append("Textures.meta is missing a 32-hex GUID")

    seen_guids = set()
    print("=== Textures ===")
    for name, expected in TEXTURES.items():
        path = os.path.join(TEXTURE_DIR, name)
        meta_path = path + ".meta"
        if not os.path.isfile(path):
            errors.append(f"missing texture {name}")
            continue
        try:
            image = Image.open(path)
            image.load()
        except Exception as exc:
            errors.append(f"{name}: not a readable PNG ({exc})")
            continue
        if image.format != "PNG":
            errors.append(f"{name}: format {image.format} != PNG")
        if image.size != (128, 128):
            errors.append(f"{name}: size {image.size} != (128, 128)")
        rgba = np.array(image.convert("RGBA"))
        unique = np.unique(rgba.reshape(-1, 4), axis=0)
        print(f"{name}: size={image.size} unique={len(unique)} mode={image.mode}")
        if len(unique) < expected["min_unique"]:
            errors.append(f"{name}: palette has {len(unique)} colors, expected at least {expected['min_unique']}")
        if len(unique) <= 2:
            errors.append(f"{name}: looks like a flat fill, not pixel art")
        if int(rgba[:, :, 3].min()) < 255:
            errors.append(f"{name}: texture is not fully opaque")

        # 2x2 tiling should not introduce a hard color jump beyond interior neighbors.
        rgb = rgba[:, :, :3].astype(np.int16)
        dx_wrap = float(np.abs(rgb[:, 0] - rgb[:, -1]).mean())
        dy_wrap = float(np.abs(rgb[0, :] - rgb[-1, :]).mean())
        dx_in = float(np.abs(rgb[:, 1:] - rgb[:, :-1]).mean())
        dy_in = float(np.abs(rgb[1:, :] - rgb[:-1, :]).mean())
        print(f"{name}: seam dx wrap/in={dx_wrap:.2f}/{dx_in:.2f} dy wrap/in={dy_wrap:.2f}/{dy_in:.2f}")
        if dx_wrap > dx_in * 4.5 + 8.0:
            errors.append(f"{name}: horizontal wrap seam is too strong ({dx_wrap:.2f} vs {dx_in:.2f})")
        if dy_wrap > dy_in * 4.5 + 8.0:
            errors.append(f"{name}: vertical wrap seam is too strong ({dy_wrap:.2f} vs {dy_in:.2f})")

        if not os.path.isfile(meta_path):
            errors.append(f"missing {name}.meta")
            continue
        meta = read_text(meta_path)
        guid_match = META_GUID_RE.search(meta)
        guid = guid_match.group(1) if guid_match else None
        print(f"{name}.meta: guid={guid}")
        if guid != expected["guid"]:
            errors.append(f"{name}.meta guid {guid} != {expected['guid']}")
        if guid in seen_guids:
            errors.append(f"{name}.meta guid {guid} is not unique")
        if guid:
            seen_guids.add(guid)
        if "filterMode: 0" not in meta:
            errors.append(f"{name}.meta: filterMode is not 0 (Point)")
        if "wrapU: 0" not in meta or "wrapV: 0" not in meta:
            errors.append(f"{name}.meta: wrap is not Repeat (wrapU/wrapV 0)")
        if "textureCompression: 0" not in meta:
            errors.append(f"{name}.meta: textureCompression is not 0 (Uncompressed)")
        if "sRGBTexture: 1" not in meta:
            errors.append(f"{name}.meta: sRGBTexture is not 1")
        if "aniso: 1" not in meta:
            errors.append(f"{name}.meta: aniso is not 1")
        if "maxTextureSize: 128" not in meta:
            errors.append(f"{name}.meta: maxTextureSize is not 128")
        if "enableMipMap: 0" not in meta:
            errors.append(f"{name}.meta: enableMipMap is not 0")
    return errors


def check_opaque_material(path, expected=None):
    errors = []
    parsed = parse_material(path)
    rel = os.path.relpath(path, ROOT)
    floats = parsed["floats"]

    surface = floats.get("_Surface")
    zwrite = floats.get("_ZWrite")
    src_blend = floats.get("_SrcBlend")
    dst_blend = floats.get("_DstBlend")
    src_blend_alpha = floats.get("_SrcBlendAlpha")
    dst_blend_alpha = floats.get("_DstBlendAlpha")
    cull = floats.get("_Cull")
    workflow = floats.get("_WorkflowMode")

    if surface != 0:
        errors.append(f"{rel}: _Surface is {surface}, expected 0 (Opaque)")
    if zwrite != 1:
        errors.append(f"{rel}: _ZWrite is {zwrite}, expected 1")
    if src_blend != 1:
        errors.append(f"{rel}: _SrcBlend is {src_blend}, expected 1")
    if dst_blend != 0:
        errors.append(f"{rel}: _DstBlend is {dst_blend}, expected 0")
    if src_blend_alpha not in (None, 1):
        errors.append(f"{rel}: _SrcBlendAlpha is {src_blend_alpha}, expected 1")
    if dst_blend_alpha not in (None, 0):
        errors.append(f"{rel}: _DstBlendAlpha is {dst_blend_alpha}, expected 0")
    if "_SURFACE_TYPE_TRANSPARENT" in parsed["keywords"]:
        errors.append(f"{rel}: still has _SURFACE_TYPE_TRANSPARENT")
    if "_ALPHAPREMULTIPLY_ON" in parsed["keywords"]:
        errors.append(f"{rel}: still has _ALPHAPREMULTIPLY_ON")
    if parsed["render_type"] == "Transparent":
        errors.append(f"{rel}: RenderType is Transparent")
    if parsed["custom_queue"] not in (-1, 2000):
        errors.append(
            f"{rel}: m_CustomRenderQueue is {parsed['custom_queue']}, expected -1 or 2000"
        )
    if "DepthOnly" in parsed["disabled_passes"]:
        errors.append(f"{rel}: DepthOnly pass is disabled")
    if "SHADOWCASTER" in parsed["disabled_passes"]:
        errors.append(f"{rel}: SHADOWCASTER pass is disabled")
    if cull not in (None, 2):
        errors.append(f"{rel}: _Cull is {cull}, expected 2 (back faces)")
    if workflow == 0 and "_SPECULAR_SETUP" not in parsed["keywords"]:
        errors.append(f"{rel}: specular workflow is missing _SPECULAR_SETUP")

    if expected is not None:
        base = parsed["colors"].get("_BaseColor")
        color = parsed["colors"].get("_Color")
        if base is None or any(not almost(base[i], expected["base_color"][i]) for i in range(4)):
            errors.append(f"{rel}: _BaseColor {base} != {expected['base_color']}")
        if color is None or any(not almost(color[i], expected["color"][i]) for i in range(4)):
            errors.append(f"{rel}: _Color {color} != {expected['color']}")
        if base is not None and not almost(base[3], 1.0):
            errors.append(f"{rel}: _BaseColor alpha is {base[3]}, expected 1")
        if color is not None and not almost(color[3], 1.0):
            errors.append(f"{rel}: _Color alpha is {color[3]}, expected 1")
        smoothness = floats.get("_Smoothness")
        metallic = floats.get("_Metallic")
        if smoothness is None or not almost(smoothness, expected["smoothness"]):
            errors.append(f"{rel}: _Smoothness {smoothness} != {expected['smoothness']}")
        if metallic is None or not almost(metallic, expected["metallic"]):
            errors.append(f"{rel}: _Metallic {metallic} != {expected['metallic']}")

        for slot in ("_BaseMap", "_MainTex"):
            env = parsed["tex_envs"].get(slot) or {}
            if env.get("fileID") != 2800000:
                errors.append(f"{rel}: {slot} fileID {env.get('fileID')} != 2800000")
            if env.get("guid") != expected["texture_guid"]:
                errors.append(f"{rel}: {slot} guid {env.get('guid')} != {expected['texture_guid']}")
            if env.get("type") != 3:
                errors.append(f"{rel}: {slot} type {env.get('type')} != 3")
            scale = env.get("scale")
            if scale is None or not almost(scale[0], expected["scale"][0]) or not almost(scale[1], expected["scale"][1]):
                errors.append(f"{rel}: {slot} scale {scale} != {expected['scale']}")

        meta_path = path + ".meta"
        if os.path.isfile(meta_path):
            meta_guid = META_GUID_RE.search(read_text(meta_path))
            if meta_guid and meta_guid.group(1) != expected["guid"]:
                errors.append(f"{rel}.meta guid {meta_guid.group(1)} != {expected['guid']}")
        else:
            errors.append(f"missing {os.path.basename(path)}.meta")

    print(
        f"{rel}: surface={surface} zwrite={zwrite} queue={parsed['custom_queue']} "
        f"renderType={parsed['render_type']} keywords={parsed['keywords']} "
        f"disabled={parsed['disabled_passes']}"
    )
    return errors


def prefab_material_guid(path):
    text = read_text(path)
    in_materials = False
    for line in text.splitlines():
        if line.startswith("  m_Materials:"):
            in_materials = True
            continue
        if in_materials:
            match = GUID_RE.search(line)
            if match:
                return match.group(1)
            if line.startswith("  m_") or line.startswith("---"):
                break
    return None


def check_prefabs_and_scene():
    errors = []
    for prefab_name, expected_guid in BLOCK_PREFABS.items():
        path = os.path.join(ASSETS, prefab_name)
        text = read_text(path)
        guid = prefab_material_guid(path)
        layer = None
        renderer_enabled = None
        for line in text.splitlines():
            if line.startswith("  m_Layer:"):
                layer = int(line.split(":", 1)[1].strip())
            if line.startswith("MeshRenderer:"):
                renderer_enabled = None
            if renderer_enabled is None and line.startswith("  m_Enabled:"):
                renderer_enabled = int(line.split(":", 1)[1].strip())
        print(f"{prefab_name}: material={guid} layer={layer} renderer_enabled={renderer_enabled}")
        if guid != expected_guid:
            errors.append(f"{prefab_name}: material guid {guid} != {expected_guid}")
        if layer != 0:
            errors.append(f"{prefab_name}: layer {layer} != 0")
        if renderer_enabled != 1:
            errors.append(f"{prefab_name}: MeshRenderer is not enabled")

    scene = read_text(SCENE_PATH)
    plane_guid = None
    in_plane = False
    in_plane_renderer = False
    plane_layer = None
    plane_renderer_enabled = None
    camera_near = None
    camera_far = None
    camera_cull = None
    in_main_camera = False
    in_camera_component = False

    for line in scene.splitlines():
        if line.startswith("  m_Name: Plane"):
            in_plane = True
        elif line.startswith("  m_Name: ") and not line.startswith("  m_Name: Plane"):
            in_plane = False
            in_plane_renderer = False
        if line.startswith("  m_Name: Main Camera"):
            in_main_camera = True
        elif line.startswith("  m_Name: ") and "Main Camera" not in line:
            in_main_camera = False
            in_camera_component = False

        if in_plane and line.startswith("  m_Layer:"):
            plane_layer = int(line.split(":", 1)[1].strip())
        if in_plane and line.startswith("MeshRenderer:"):
            in_plane_renderer = True
        if in_plane_renderer and line.startswith("  m_Enabled:"):
            plane_renderer_enabled = int(line.split(":", 1)[1].strip())
        if in_plane_renderer and line.startswith("  m_Materials:"):
            continue
        if in_plane_renderer and "guid:" in line and plane_guid is None:
            match = GUID_RE.search(line)
            if match:
                plane_guid = match.group(1)

        if in_main_camera and line.startswith("Camera:"):
            in_camera_component = True
        if in_camera_component:
            if line.startswith("  near clip plane:"):
                camera_near = float(line.split(":", 1)[1].strip())
            elif line.startswith("  far clip plane:"):
                camera_far = float(line.split(":", 1)[1].strip())
            elif line.startswith("    m_Bits:") and camera_cull is None:
                camera_cull = int(line.split(":", 1)[1].strip())

    print(
        f"Plane: material={plane_guid} layer={plane_layer} "
        f"renderer_enabled={plane_renderer_enabled}"
    )
    print(f"Main Camera: near={camera_near} far={camera_far} cullingMask={camera_cull}")

    if plane_guid != BLOCK_MATERIALS["Ground.mat"]["guid"]:
        errors.append(f"Plane material guid {plane_guid} != Ground.mat")
    if plane_layer != 0:
        errors.append(f"Plane layer {plane_layer} != 0")
    if plane_renderer_enabled != 1:
        errors.append("Plane MeshRenderer is not enabled")
    if camera_near is None or camera_near <= 0.0 or camera_near > 0.3:
        errors.append(f"Main Camera near clip {camera_near} is unexpected")
    if camera_far is None or camera_far < 100.0:
        errors.append(f"Main Camera far clip {camera_far} is too small")
    if camera_cull != 4294967295:
        errors.append(f"Main Camera culling mask {camera_cull} does not include every layer")
    return errors


def main():
    errors = []
    errors.extend(check_textures())

    mats = find_mat_files()
    if not mats:
        errors.append("no .mat files found under Assets")

    found_names = {os.path.basename(path) for path in mats}
    for name in BLOCK_MATERIALS:
        if name not in found_names:
            errors.append(f"missing block/ground material {name}")

    print("=== Materials ===")
    for path in mats:
        name = os.path.basename(path)
        expected = BLOCK_MATERIALS.get(name)
        errors.extend(check_opaque_material(path, expected))

    print("=== Prefabs, Plane, and camera ===")
    errors.extend(check_prefabs_and_scene())

    if errors:
        print("FAILED:")
        for error in errors:
            print(" -", error)
        return 1
    print("block material verification passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
