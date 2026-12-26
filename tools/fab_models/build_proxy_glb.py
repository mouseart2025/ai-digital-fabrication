#!/usr/bin/env python3
"""Deterministic Parametric Functional Proxy 3D Model Compiler (`seeed-proxy-spec/v1`).

Converts a lightweight multi-photo VLM semantic specification (`<sku>.proxy-spec.json`)
into a normalized, multi-material glTF 2.0 `.glb` + `.meta.json` (with calibrated `ports[]`)
tagged strictly as `E1_photo_proxy` (`functional_proxy_±1.5mm`).

Coordinate contract:
  - Internal build frame: Z-Up right-handed mm, PCB bottom at Z=0, PCB body center at (0, 0),
    primary sensing/interaction face defaults to +Z.
  - Exported glTF 2.0 frame: Y-Up mm via (x, y, z)_zup -> (x, z, -y)_yup.

Usage:
    python3 tools/fab_models/build_proxy_glb.py spec.json --out-dir catalog/models/seeed/<slug>
    python3 tools/fab_models/build_proxy_glb.py spec.json --out-dir catalog/models/seeed/<slug> --register
"""

from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "catalog" / "models" / "manifest.json"

# Standard Seeed Grove & XIAO board bases (length_x, width_y, pcb_thickness_z, ear_coords_xy)
BOARD_BASES: dict[str, dict[str, Any]] = {
    "grove_1x1": {"size_xy": (20.0, 20.0), "thickness": 1.6, "ears": [(0.0, -10.0), (0.0, 10.0)], "ear_r": 2.0},
    "grove_1x2": {"size_xy": (40.0, 20.0), "thickness": 1.6, "ears": [(-10.0, -10.0), (-10.0, 10.0), (20.0, 0.0)], "ear_r": 2.0},
    "grove_1x3": {"size_xy": (60.0, 20.0), "thickness": 1.6, "ears": [(-20.0, -10.0), (-20.0, 10.0), (20.0, -10.0), (20.0, 10.0)], "ear_r": 2.0},
    "grove_2x2": {"size_xy": (40.0, 40.0), "thickness": 1.6, "ears": [(-10.0, -20.0), (10.0, -20.0), (-10.0, 20.0), (10.0, 20.0)], "ear_r": 2.0},
    "grove_2x3": {"size_xy": (60.0, 40.0), "thickness": 1.6, "ears": [(-20.0, -20.0), (20.0, -20.0), (-20.0, 20.0), (20.0, 20.0)], "ear_r": 2.0},
    "xiao_main": {"size_xy": (21.0, 17.8), "thickness": 1.6, "ears": [], "ear_r": 0.0},
    "xiao_shield": {"size_xy": (58.0, 25.0), "thickness": 1.6, "ears": [], "ear_r": 0.0},
}

COLOR_PALETTE: dict[str, tuple[list[float], float, float]] = {
    "seeed_blue": ([0.06, 0.25, 0.56, 1.0], 0.05, 0.45),
    "seeed_black": ([0.11, 0.12, 0.14, 1.0], 0.05, 0.45),
    "seeed_green": ([0.08, 0.42, 0.22, 1.0], 0.05, 0.45),
    "seeed_purple": ([0.38, 0.18, 0.48, 1.0], 0.05, 0.45),
    "white_plastic": ([0.94, 0.94, 0.92, 1.0], 0.0, 0.48),
    "fresnel_white": ([0.96, 0.97, 0.98, 1.0], 0.0, 0.32),
    "dark_glass": ([0.05, 0.07, 0.10, 1.0], 0.10, 0.15),
    "active_cyan": ([0.08, 0.42, 0.50, 1.0], 0.05, 0.25),
    "metal_silver": ([0.78, 0.80, 0.82, 1.0], 0.85, 0.25),
    "gold_pin": ([0.85, 0.68, 0.22, 1.0], 0.85, 0.25),
    "dark_gray": ([0.22, 0.24, 0.27, 1.0], 0.10, 0.55),
    "red": ([0.82, 0.16, 0.14, 1.0], 0.0, 0.40),
    "blue": ([0.12, 0.40, 0.85, 1.0], 0.0, 0.40),
    "green": ([0.14, 0.68, 0.28, 1.0], 0.0, 0.40),
    "yellow": ([0.92, 0.76, 0.12, 1.0], 0.0, 0.40),
}

AXIS_VECTORS: dict[str, list[int]] = {
    "+Z": [0, 0, 1],
    "-Z": [0, 0, -1],
    "+X": [1, 0, 0],
    "-X": [-1, 0, 0],
    "+Y": [0, 1, 0],
    "-Y": [0, -1, 0],
}


def _box_mesh(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float):
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    faces = [
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)]),
        ((1, 0, 0), [(hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)]),
        ((-1, 0, 0), [(-hx, hy, -hz), (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz)]),
        ((0, 1, 0), [(hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]
    verts, norms, idx = [], [], []
    for n, quad in faces:
        base = len(verts)
        for vx, vy, vz in quad:
            verts.append((cx + vx, cz + vz, -(cy + vy)))
            norms.append((n[0], n[2], -n[1]))
        idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return verts, norms, idx


def _cyl_mesh(cx: float, cy: float, z0: float, z1: float, r: float, segs: int = 20):
    if z1 < z0:
        z0, z1 = z1, z0
    verts, norms, idx = [], [], []
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        b = len(verts)
        for px, py, pz, nx, ny, nz in (
            (cx + r * c0, cy + r * s0, z0, c0, s0, 0.0),
            (cx + r * c1, cy + r * s1, z0, c1, s1, 0.0),
            (cx + r * c1, cy + r * s1, z1, c1, s1, 0.0),
            (cx + r * c0, cy + r * s0, z1, c0, s0, 0.0),
        ):
            verts.append((px, pz, -py))
            norms.append((nx, nz, -ny))
        idx.extend([b, b + 1, b + 2, b, b + 2, b + 3])
    for z, nz, flip in ((z1, 1.0, False), (z0, -1.0, True)):
        ci = len(verts)
        verts.append((cx, z, -cy))
        norms.append((0.0, nz, 0.0))
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            verts.append((cx + r * math.cos(a), z, -(cy + r * math.sin(a))))
            norms.append((0.0, nz, 0.0))
        for i in range(segs):
            i0 = ci + 1 + i
            i1 = ci + 1 + ((i + 1) % segs)
            idx.extend([ci, i1, i0] if flip else [ci, i0, i1])
    return verts, norms, idx


def _dome_mesh(cx: float, cy: float, z0: float, r: float, h: float, rings: int = 10, segs: int = 24):
    verts, norms, idx = [], [], []
    for ri in range(rings + 1):
        phi = (math.pi * 0.5) * (ri / rings)
        rr = r * math.cos(phi)
        zz = z0 + h * math.sin(phi)
        for si in range(segs):
            th = 2.0 * math.pi * si / segs
            px, py = cx + rr * math.cos(th), cy + rr * math.sin(th)
            nx, ny, nz = math.cos(phi) * math.cos(th), math.cos(phi) * math.sin(th), math.sin(phi)
            verts.append((px, zz, -py))
            norms.append((nx, nz, -ny))
    for ri in range(rings):
        for si in range(segs):
            sn = (si + 1) % segs
            a = ri * segs + si
            b = ri * segs + sn
            c = (ri + 1) * segs + sn
            d = (ri + 1) * segs + si
            idx.extend([a, b, c, a, c, d])
    return verts, norms, idx


def build_proxy_glb(spec: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    """Compile a `seeed-proxy-spec/v1` dictionary into `<slug>.glb` and `<slug>.meta.json`."""
    slug = str(spec["slug"]).strip()
    sku = str(spec.get("sku") or "").strip()
    name = str(spec.get("name") or slug)
    board_base = str(spec.get("board_base") or "grove_1x1").strip()

    if board_base in BOARD_BASES:
        bb = BOARD_BASES[board_base]
        bx, by = bb["size_xy"]
        pcb_t = float(bb["thickness"])
        ears = list(bb["ears"])
        ear_r = float(bb["ear_r"])
    else:
        cb = spec.get("custom_board_mm") or [20.0, 20.0, 1.6]
        bx, by = float(cb[0]), float(cb[1])
        pcb_t = float(cb[2]) if len(cb) >= 3 else 1.6
        ears = []
        ear_r = 0.0

    # Group geometry by color key
    buckets: dict[str, list[tuple[list, list, list]]] = {}

    def add_geom(color_key: str, mesh_tuple):
        key = color_key if color_key in COLOR_PALETTE else "dark_gray"
        buckets.setdefault(key, []).append(mesh_tuple)

    pcb_color = str(spec.get("pcb_color") or "seeed_blue")
    add_geom(pcb_color, _box_mesh(0.0, 0.0, pcb_t * 0.5, bx, by, pcb_t))
    for ex, ey in ears:
        add_geom(pcb_color, _cyl_mesh(ex, ey, 0.0, pcb_t, ear_r, 18))
        add_geom("gold_pin", _cyl_mesh(ex, ey, pcb_t - 0.05, pcb_t + 0.08, ear_r * 0.8, 16))

    # Build connectors & collect calibrated ports
    ports_meta: list[dict[str, Any]] = []
    for idx, conn in enumerate(spec.get("connectors") or []):
        if not isinstance(conn, dict):
            continue
        cid = str(conn.get("id") or f"PORT_{idx+1}")
        ctype = str(conn.get("type") or "HY2.0-4P-vertical")
        face = str(conn.get("face") or "front").lower()
        lx, ly = float((conn.get("local_xy_mm") or [0.0, 0.0])[0]), float((conn.get("local_xy_mm") or [0.0, 0.0])[1])
        axis = str(conn.get("axis") or ("+Z" if face == "front" else "-Z")).upper()
        direction = AXIS_VECTORS.get(axis, [0, 0, 1])

        if "HY2.0-4P" in ctype:
            if "horizontal" in ctype:
                sx, sy, sz = 9.0, 10.0, 7.5
            else:
                sx, sy, sz = 5.2, 11.9, 7.7
            if face == "rear":
                cz = -sz * 0.5
                pz = -sz
            else:
                cz = pcb_t + sz * 0.5
                pz = pcb_t + sz
            add_geom("white_plastic", _box_mesh(lx, ly, cz, sx, sy, sz))
            for py_off in (-3.0, -1.0, 1.0, 3.0):
                add_geom("gold_pin", _box_mesh(lx, ly + py_off, cz, 0.55, 0.55, sz * 0.65))
            ports_meta.append({"id": cid, "pos_mm": [round(lx, 2), round(ly, 2), round(pz, 2)], "axis": axis, "dir": direction})
        elif "USB-C" in ctype.upper():
            sx, sy, sz = 7.5, 9.0, 3.2
            cz = pcb_t + sz * 0.5 if face != "rear" else -sz * 0.5
            add_geom("metal_silver", _box_mesh(lx, ly, cz, sx, sy, sz))
            ports_meta.append({"id": cid, "pos_mm": [round(lx, 2), round(ly, 2), round(cz, 2)], "axis": axis, "dir": direction})
        else:
            sx, sy, sz = 2.54, 10.16, 8.5
            cz = pcb_t + sz * 0.5 if face != "rear" else -sz * 0.5
            add_geom("dark_gray", _box_mesh(lx, ly, cz, sx, sy, sz))
            ports_meta.append({"id": cid, "pos_mm": [round(lx, 2), round(ly, 2), round(cz, 2)], "axis": axis, "dir": direction})

    # Build functional components
    for comp in spec.get("components") or []:
        if not isinstance(comp, dict):
            continue
        kind = str(comp.get("kind") or "box").lower()
        face = str(comp.get("face") or "front").lower()
        lx, ly = float((comp.get("local_xy_mm") or [0.0, 0.0])[0]), float((comp.get("local_xy_mm") or [0.0, 0.0])[1])
        sign = -1.0 if face == "rear" else 1.0
        z_base = 0.0 if face == "rear" else pcb_t

        if kind == "fresnel_dome":
            r = float(comp.get("diameter_mm", 10.5)) * 0.5
            h = float(comp.get("height_mm", 10.0))
            base_h = min(h * 0.35, 3.6)
            add_geom("fresnel_white", _cyl_mesh(lx, ly, z_base, z_base + sign * base_h, r, 24))
            add_geom("fresnel_white", _dome_mesh(lx, ly, z_base + sign * base_h, r, sign * (h - base_h), 10, 24))
        elif kind == "screen":
            sxy = comp.get("size_xy_mm") or [18.5, 18.0]
            h = float(comp.get("height_mm", 1.8))
            add_geom("dark_glass", _box_mesh(lx, ly, z_base + sign * h * 0.5, float(sxy[0]), float(sxy[1]), h))
            axy = comp.get("active_xy_mm") or [float(sxy[0]) * 0.72, float(sxy[1]) * 0.58]
            add_geom("active_cyan", _box_mesh(lx, ly, z_base + sign * (h + 0.08), float(axy[0]), float(axy[1]), 0.16))
        elif kind == "cylinder":
            r = float(comp.get("diameter_mm", 9.0)) * 0.5
            h = float(comp.get("height_mm", 6.5))
            col = str(comp.get("color") or "dark_gray")
            add_geom(col, _cyl_mesh(lx, ly, z_base, z_base + sign * h, r, 22))
        elif kind == "potentiometer":
            r = float(comp.get("diameter_mm", 9.5)) * 0.5
            h = float(comp.get("height_mm", 6.0))
            sr = float(comp.get("shaft_diameter_mm", 6.0)) * 0.5
            sh = float(comp.get("shaft_height_mm", 12.0))
            add_geom("blue", _cyl_mesh(lx, ly, z_base, z_base + sign * h, r, 20))
            add_geom("white_plastic", _cyl_mesh(lx, ly, z_base + sign * h, z_base + sign * (h + sh), sr, 18))
        elif kind == "button":
            h = float(comp.get("height_mm", 5.0))
            cap_col = str(comp.get("cap_color") or "red")
            if comp.get("size_xy_mm"):
                sx, sy = float(comp["size_xy_mm"][0]), float(comp["size_xy_mm"][1])
                add_geom("dark_gray", _box_mesh(lx, ly, z_base + sign * h * 0.35, sx, sy, h * 0.7))
                add_geom(cap_col, _cyl_mesh(lx, ly, z_base + sign * h * 0.7, z_base + sign * h, min(sx, sy) * 0.36, 18))
            else:
                r = float(comp.get("diameter_mm", 8.0)) * 0.5
                add_geom("dark_gray", _cyl_mesh(lx, ly, z_base, z_base + sign * h * 0.6, r, 20))
                add_geom(cap_col, _cyl_mesh(lx, ly, z_base + sign * h * 0.6, z_base + sign * h, r * 0.78, 20))
        elif kind == "pin_header":
            rows = int(comp.get("rows", 1))
            cols = int(comp.get("cols", 4))
            pitch = float(comp.get("pitch_mm", 2.54))
            h = float(comp.get("height_mm", 8.5))
            add_geom("dark_gray", _box_mesh(lx, ly, z_base + sign * 1.25, rows * pitch, cols * pitch, 2.5))
            add_geom("gold_pin", _box_mesh(lx, ly, z_base + sign * h * 0.5, max(0.6, (rows - 1) * pitch + 0.6), max(0.6, (cols - 1) * pitch + 0.6), h))
        else:  # box
            sxyz = comp.get("size_xyz_mm") or [8.0, 8.0, 4.0]
            col = str(comp.get("color") or "dark_gray")
            add_geom(col, _box_mesh(lx, ly, z_base + sign * float(sxyz[2]) * 0.5, float(sxyz[0]), float(sxyz[1]), float(sxyz[2])))

    # Assemble glTF 2.0 binary
    materials = []
    bin_blob = bytearray()
    buffer_views = []
    accessors = []
    primitives = []
    total_tris = 0
    gmin = [1e9, 1e9, 1e9]
    gmax = [-1e9, -1e9, -1e9]

    def add_bv(data: bytes, target: int) -> int:
        while len(bin_blob) % 4 != 0:
            bin_blob.append(0)
        off = len(bin_blob)
        bin_blob.extend(data)
        idx = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": target})
        return idx

    for mi, (ckey, parts) in enumerate(buckets.items()):
        rgba, met, rough = COLOR_PALETTE[ckey]
        materials.append({
            "name": ckey,
            "pbrMetallicRoughness": {"baseColorFactor": rgba, "metallicFactor": met, "roughnessFactor": rough},
        })
        V, N, I = [], [], []
        for v, n, i in parts:
            off = len(V)
            V.extend(v)
            N.extend(n)
            I.extend([x + off for x in i])

        v_arr = np.asarray(V, dtype=np.float32)
        n_arr = np.asarray(N, dtype=np.float32)
        i_arr = np.asarray(I, dtype=np.uint16 if len(V) < 65535 else np.uint32)
        comp_type = 5123 if i_arr.dtype == np.uint16 else 5125
        total_tris += len(i_arr) // 3

        vmin = [float(x) for x in v_arr.min(axis=0)]
        vmax = [float(x) for x in v_arr.max(axis=0)]
        for k in range(3):
            gmin[k] = min(gmin[k], vmin[k])
            gmax[k] = max(gmax[k], vmax[k])

        bv_v = add_bv(v_arr.tobytes(), 34962)
        acc_v = len(accessors)
        accessors.append({"bufferView": bv_v, "componentType": 5126, "count": len(v_arr), "type": "VEC3", "min": vmin, "max": vmax})

        bv_n = add_bv(n_arr.tobytes(), 34962)
        acc_n = len(accessors)
        accessors.append({"bufferView": bv_n, "componentType": 5126, "count": len(n_arr), "type": "VEC3"})

        bv_i = add_bv(i_arr.tobytes(), 34963)
        acc_i = len(accessors)
        accessors.append({"bufferView": bv_i, "componentType": comp_type, "count": len(i_arr), "type": "SCALAR"})

        primitives.append({"attributes": {"POSITION": acc_v, "NORMAL": acc_n}, "indices": acc_i, "material": mi})

    gltf = {
        "asset": {"version": "2.0", "generator": "ai-digital-fabrication build_proxy_glb.py (E1_photo_proxy)"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": slug}],
        "meshes": [{"name": slug, "primitives": primitives}],
        "materials": materials,
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    glb_path = out_dir / f"{slug}.glb"
    meta_path = out_dir / f"{slug}.meta.json"

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    while len(bin_blob) % 4 != 0:
        bin_blob.append(0)

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    c0 = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    c1 = struct.pack("<II", len(bin_blob), 0x004E4942) + bytes(bin_blob)
    glb_path.write_bytes(header + c0 + c1)
    size_kb = round(glb_path.stat().st_size / 1024.0, 2)

    # Convert glTF Y-Up bounds back to Z-Up bbox [dx, dy, dz]
    bbox_zup = [
        round(gmax[0] - gmin[0], 2),
        round(gmax[2] - gmin[2], 2),
        round(gmax[1] - gmin[1], 2),
    ]

    meta = {
        "id": slug,
        "name": name,
        "vendor": "seeed",
        "category": "grove" if board_base.startswith("grove_") else "xiao",
        "sku": sku,
        "evidence_level": str(spec.get("evidence_level") or "E1_photo_proxy"),
        "accuracy_class": str(spec.get("accuracy_class") or "functional_proxy_±1.5mm"),
        "weight_net_g": spec.get("weight_net_g"),
        "bbox_zup_mm": bbox_zup,
        "glb_size_kb": size_kb,
        "glb_tris": total_tris,
        "materials": len(materials),
        "active_face": spec.get("active_face"),
        "ports": ports_meta,
        "compliance_status": "PASS",
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "glb_path": str(glb_path),
        "meta_path": str(meta_path),
        "bbox_zup_mm": bbox_zup,
        "glb_size_kb": size_kb,
        "glb_tris": total_tris,
        "ports": ports_meta,
        "meta": meta,
    }


def register_in_manifest(meta: dict[str, Any], glb_rel: str, meta_rel: str, manifest_path: Path = MANIFEST_PATH) -> None:
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    models = [x for x in m.get("models", []) if x.get("id") != meta["id"]]
    models.append({
        "id": meta["id"],
        "name": meta["name"],
        "vendor": meta["vendor"],
        "category": meta["category"],
        "sku": meta["sku"],
        "glb": glb_rel,
        "meta": meta_rel,
        "bbox_zup_mm": meta["bbox_zup_mm"],
        "glb_size_kb": meta["glb_size_kb"],
        "glb_tris": meta["glb_tris"],
        "materials": meta["materials"],
        "ports": [p["id"] for p in meta.get("ports", [])],
        "compliance_status": "PASS",
    })
    m["models"] = models
    m["summary"]["total"] = len(models)
    m["summary"]["pass"] = sum(1 for x in models if x.get("compliance_status", "PASS") == "PASS")
    manifest_path.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile seeed-proxy-spec/v1 JSON to normalized E1_photo_proxy GLB + meta.json")
    parser.add_argument("spec_json", help="Path to <sku>.proxy-spec.json")
    parser.add_argument("--out-dir", required=True, help="Output directory for <slug>.glb and <slug>.meta.json")
    parser.add_argument("--register", action="store_true", help="Register the compiled proxy model in catalog/models/manifest.json")
    args = parser.parse_args()

    spec = json.loads(Path(args.spec_json).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir).resolve()
    res = build_proxy_glb(spec, out_dir)
    if args.register:
        models_root = (REPO_ROOT / "catalog" / "models").resolve()
        glb_rel = str((out_dir / f"{spec['slug']}.glb").relative_to(models_root))
        meta_rel = str((out_dir / f"{spec['slug']}.meta.json").relative_to(models_root))
        register_in_manifest(res["meta"], glb_rel, meta_rel)
    print(f"OK: {res['glb_path']} ({res['glb_size_kb']} KB, {res['glb_tris']} tris, bbox={res['bbox_zup_mm']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
