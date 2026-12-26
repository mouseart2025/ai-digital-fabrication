#!/usr/bin/env python3
"""Zero-Dependency glTF 2.0 (.glb) -> Compact WebGL 1.0 Z-Up Mesh Loader.

Upstream reusable module in `ai-digital-fabrication/tools/fab_cockpit/`.
Parses standardized `.glb` component models (e.g. `catalog/models/seeed/xiao-nrf52840/xiao-nrf52840.glb`)
using only the Python standard library (`struct`, `json`, `base64`, `math`), converts glTF Y-up
coordinates to PCB-stage Z-up bottom-center millimeter coordinates, and encodes indexed submeshes
compactly (`Int16` positions @ 0.01 mm, `Int8` normals, `Uint16` indices in base64) for embedding
directly inside zero-dependency single-file WebGL 1.0 HTML cockpits.
"""

from __future__ import annotations

import base64
import json
import math
import struct
from pathlib import Path
from typing import Any

_COMP_FORMATS = {
    5120: ("b", 1),  # BYTE
    5121: ("B", 1),  # UNSIGNED_BYTE
    5122: ("h", 2),  # SHORT
    5123: ("H", 2),  # UNSIGNED_SHORT
    5125: ("I", 4),  # UNSIGNED_INT
    5126: ("f", 4),  # FLOAT
}

_TYPE_COUNTS = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT4": 16,
}


def _mat4_ident() -> list[float]:
    return [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]


def _mat4_mul(a: list[float], b: list[float]) -> list[float]:
    # Column-major 4x4 multiplication (glTF convention)
    out = [0.0] * 16
    for c in range(4):
        for r in range(4):
            out[c * 4 + r] = (
                a[0 * 4 + r] * b[c * 4 + 0]
                + a[1 * 4 + r] * b[c * 4 + 1]
                + a[2 * 4 + r] * b[c * 4 + 2]
                + a[3 * 4 + r] * b[c * 4 + 3]
            )
    return out


def _node_local_matrix(node: dict[str, Any]) -> list[float]:
    if "matrix" in node:
        return [float(x) for x in node["matrix"]]
    tx, ty, tz = (float(x) for x in node.get("translation", [0.0, 0.0, 0.0]))
    qx, qy, qz, qw = (float(x) for x in node.get("rotation", [0.0, 0.0, 0.0, 1.0]))
    sx, sy, sz = (float(x) for x in node.get("scale", [1.0, 1.0, 1.0]))

    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz

    return [
        (1.0 - 2.0 * (yy + zz)) * sx,
        (2.0 * (xy + wz)) * sx,
        (2.0 * (xz - wy)) * sx,
        0.0,
        (2.0 * (xy - wz)) * sy,
        (1.0 - 2.0 * (xx + zz)) * sy,
        (2.0 * (yz + wx)) * sy,
        0.0,
        (2.0 * (xz + wy)) * sz,
        (2.0 * (yz - wx)) * sz,
        (1.0 - 2.0 * (xx + yy)) * sz,
        0.0,
        tx,
        ty,
        tz,
        1.0,
    ]


def _transform_point(m: list[float], x: float, y: float, z: float) -> tuple[float, float, float]:
    return (
        m[0] * x + m[4] * y + m[8] * z + m[12],
        m[1] * x + m[5] * y + m[9] * z + m[13],
        m[2] * x + m[6] * y + m[10] * z + m[14],
    )


def _transform_dir(m: list[float], x: float, y: float, z: float) -> tuple[float, float, float]:
    nx = m[0] * x + m[4] * y + m[8] * z
    ny = m[1] * x + m[5] * y + m[9] * z
    nz = m[2] * x + m[6] * y + m[10] * z
    ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / ln, ny / ln, nz / ln)


def _read_accessor(gltf: dict[str, Any], bin_data: bytes, acc_idx: int) -> list[tuple[float, ...]]:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    fmt_char, comp_bytes = _COMP_FORMATS[acc["componentType"]]
    n_comp = _TYPE_COUNTS[acc["type"]]
    count = int(acc["count"])
    base_off = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride") or (comp_bytes * n_comp))
    unpack_fmt = "<" + (fmt_char * n_comp)

    out: list[tuple[float, ...]] = []
    for i in range(count):
        out.append(struct.unpack_from(unpack_fmt, bin_data, base_off + i * stride))
    return out


def _compute_vertex_normals(
    verts: list[tuple[float, float, float]],
    indices: list[int],
) -> list[tuple[float, float, float]]:
    acc = [[0.0, 0.0, 0.0] for _ in range(len(verts))]
    for i in range(0, len(indices) - 2, 3):
        i0, i1, i2 = indices[i], indices[i + 1], indices[i + 2]
        v0, v1, v2 = verts[i0], verts[i1], verts[i2]
        ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
        vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        for idx in (i0, i1, i2):
            acc[idx][0] += nx
            acc[idx][1] += ny
            acc[idx][2] += nz
    out: list[tuple[float, float, float]] = []
    for nx, ny, nz in acc:
        ln = math.sqrt(nx * nx + ny * ny + nz * nz)
        if ln > 1e-9:
            out.append((nx / ln, ny / ln, nz / ln))
        else:
            out.append((0.0, 0.0, 1.0))
    return out


def load_glb_for_stage(
    glb_path: Path,
    *,
    pos_scale: float | None = None,
    align_bottom_center: bool = True,
    max_tris: int | None = None,
) -> dict[str, Any]:
    """Parse a binary `.glb` into compact Z-up indexed submeshes for WebGL 1.0.

    Coordinates are converted from glTF Y-up `(x, y, z)` to PCB-stage Z-up `(x, -z, y)`
    with bottom resting at `z = 0` and XY centered at `(0, 0)` when `align_bottom_center=True`.
    When `pos_scale` is None, automatically chooses up to `1000.0` (0.001 mm = 1 µm precision)
    capped safely for Int16 range so thin coplanar decals/silkscreen never collapse together.
    When `max_tris` is set and the raw GLB triangle count exceeds `max_tris`, returns a 12-tri
    axis-aligned Z-up bounding-box submesh with `decimated_fallback=True` (PRD v0.5 POS-PERF-01).
    """
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"Invalid GLB (too short): {glb_path}")
    magic, version, _total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Unsupported GLB header ({magic!r}, v{version}): {glb_path}")

    off = 12
    gltf: dict[str, Any] | None = None
    bin_data = b""
    while off + 8 <= len(raw):
        c_len, c_type = struct.unpack_from("<I4s", raw, off)
        off += 8
        chunk = raw[off : off + c_len]
        off += c_len
        if c_type == b"JSON":
            gltf = json.loads(chunk.decode("utf-8"))
        elif c_type == b"BIN\x00":
            bin_data = chunk
    if gltf is None:
        raise ValueError(f"GLB missing JSON chunk: {glb_path}")

    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    materials = gltf.get("materials", [])

    # Determine root nodes
    scenes = gltf.get("scenes", [])
    scene_idx = int(gltf.get("scene", 0))
    if scenes and 0 <= scene_idx < len(scenes):
        root_nodes = scenes[scene_idx].get("nodes", [])
    else:
        child_set = {c for n in nodes for c in n.get("children", [])}
        root_nodes = [i for i in range(len(nodes)) if i not in child_set]

    # Walk scene graph and collect transformed primitives
    raw_prims: list[dict[str, Any]] = []

    def _walk(node_idx: int, parent_m: list[float]) -> None:
        node = nodes[node_idx]
        world_m = _mat4_mul(parent_m, _node_local_matrix(node))
        if "mesh" in node:
            mesh_obj = meshes[node["mesh"]]
            for prim in mesh_obj.get("primitives", []):
                if prim.get("mode", 4) != 4:  # TRIANGLES only
                    continue
                attrs = prim.get("attributes", {})
                if "POSITION" not in attrs:
                    continue
                pos_raw = _read_accessor(gltf, bin_data, attrs["POSITION"])
                verts_zup: list[tuple[float, float, float]] = []
                for px, py, pz in pos_raw:
                    wx, wy, wz = _transform_point(world_m, px, py, pz)
                    # glTF Y-up -> Z-up: (x, -z, y)
                    verts_zup.append((wx, -wz, wy))

                if "indices" in prim:
                    indices = [int(t[0]) for t in _read_accessor(gltf, bin_data, prim["indices"])]
                else:
                    indices = list(range(len(verts_zup)))

                if "NORMAL" in attrs:
                    nrm_raw = _read_accessor(gltf, bin_data, attrs["NORMAL"])
                    norms_zup: list[tuple[float, float, float]] = []
                    for nx, ny, nz in nrm_raw:
                        wx, wy, wz = _transform_dir(world_m, nx, ny, nz)
                        norms_zup.append((wx, -wz, wy))
                else:
                    norms_zup = _compute_vertex_normals(verts_zup, indices)

                mat_idx = prim.get("material")
                rgba = [0.75, 0.78, 0.82, 1.0]
                metal = 0.15
                if mat_idx is not None and 0 <= mat_idx < len(materials):
                    pbr = materials[mat_idx].get("pbrMetallicRoughness", {})
                    if "baseColorFactor" in pbr:
                        rgba = [float(c) for c in pbr["baseColorFactor"][:4]]
                    metal = float(pbr.get("metallicFactor", 0.15))
                    # Boost gold-colored pads (ENIG / castellated holes) for Studio PBR sheen
                    if rgba[0] > 0.75 and rgba[1] > 0.62 and rgba[2] < 0.48 and metal < 0.55:
                        metal = 0.85

                raw_prims.append(
                    {
                        "verts": verts_zup,
                        "norms": norms_zup,
                        "indices": indices,
                        "rgba": [round(c, 4) for c in rgba],
                        "metal": round(metal, 3),
                    }
                )
        for child_idx in node.get("children", []):
            _walk(child_idx, world_m)

    for rn in root_nodes:
        _walk(rn, _mat4_ident())

    if not raw_prims:
        raise ValueError(f"No triangle primitives extracted from GLB: {glb_path}")

    # Compute overall Z-up bounding box
    xs = [v[0] for p in raw_prims for v in p["verts"]]
    ys = [v[1] for p in raw_prims for v in p["verts"]]
    zs = [v[2] for p in raw_prims for v in p["verts"]]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)

    ox = (min_x + max_x) * 0.5 if align_bottom_center else 0.0
    oy = (min_y + max_y) * 0.5 if align_bottom_center else 0.0
    oz = min_z if align_bottom_center else 0.0

    # Auto-select Int16 quantization scale up to 1000.0 (0.001 mm = 1 µm precision)
    # without overflowing Int16 (±32767), preventing thin silkscreen/decal collapse
    max_abs = max(
        abs(min_x - ox),
        abs(max_x - ox),
        abs(min_y - oy),
        abs(max_y - oy),
        abs(min_z - oz),
        abs(max_z - oz),
        1e-3,
    )
    eff_scale = float(pos_scale) if pos_scale is not None else min(1000.0, math.floor(32000.0 / max_abs))
    eff_scale = max(10.0, eff_scale)

    # High-poly triangle budget guard (PRD v0.5 POS-PERF-01)
    raw_total_tris = sum(len(p["indices"]) // 3 for p in raw_prims)
    if max_tris is not None and raw_total_tris > max_tris:
        x0, x1 = min_x - ox, max_x - ox
        y0, y1 = min_y - oy, max_y - oy
        z0, z1 = min_z - oz, max_z - oz
        faces = [
            ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0.0, 0.0, 1.0)),
            ((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), (0.0, 0.0, -1.0)),
            ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0.0, -1.0, 0.0)),
            ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (0.0, 1.0, 0.0)),
            ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (1.0, 0.0, 0.0)),
            ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (-1.0, 0.0, 0.0)),
        ]
        pos_buf = bytearray(24 * 3 * 2)
        nrm_buf = bytearray(24 * 3)
        idx_list: list[int] = []
        vi = 0
        for p0, p1, p2, p3, (nx, ny, nz) in faces:
            for vx, vy, vz in (p0, p1, p2, p3):
                struct.pack_into(
                    "<hhh",
                    pos_buf,
                    vi * 6,
                    max(-32767, min(32767, int(round(vx * eff_scale)))),
                    max(-32767, min(32767, int(round(vy * eff_scale)))),
                    max(-32767, min(32767, int(round(vz * eff_scale)))),
                )
                struct.pack_into(
                    "<bbb",
                    nrm_buf,
                    vi * 3,
                    max(-127, min(127, int(round(nx * 127.0)))),
                    max(-127, min(127, int(round(ny * 127.0)))),
                    max(-127, min(127, int(round(nz * 127.0)))),
                )
                vi += 1
            b = vi - 4
            idx_list.extend([b, b + 1, b + 2, b, b + 2, b + 3])
        idx_buf = struct.pack(f"<{len(idx_list)}H", *idx_list)
        return {
            "id": glb_path.stem,
            "pos_scale": eff_scale,
            "bbox_zup_mm": [
                round(max_x - min_x, 3),
                round(max_y - min_y, 3),
                round(max_z - min_z, 3),
            ],
            "tris": 12,
            "raw_tris": raw_total_tris,
            "decimated_fallback": True,
            "submeshes": [
                {
                    "rgba": [0.22, 0.52, 0.78, 0.92],
                    "metal": 0.15,
                    "pos_b64": base64.b64encode(bytes(pos_buf)).decode("ascii"),
                    "nrm_b64": base64.b64encode(bytes(nrm_buf)).decode("ascii"),
                    "idx_b64": base64.b64encode(idx_buf).decode("ascii"),
                    "idx_count": len(idx_list),
                }
            ],
        }

    # Encode submeshes compactly (WebGL 1.0 Uint16 index limit = 65535 verts per submesh)
    submeshes: list[dict[str, Any]] = []
    total_tris = 0
    for p in raw_prims:
        n_verts = len(p["verts"])
        if n_verts > 65535:
            # Rare high-poly fallback: skip or split; all catalog models are <12k tris
            continue
        pos_buf = bytearray(n_verts * 3 * 2)
        nrm_buf = bytearray(n_verts * 3)
        for i, ((vx, vy, vz), (nx, ny, nz)) in enumerate(zip(p["verts"], p["norms"])):
            ix = max(-32767, min(32767, int(round((vx - ox) * eff_scale))))
            iy = max(-32767, min(32767, int(round((vy - oy) * eff_scale))))
            iz = max(-32767, min(32767, int(round((vz - oz) * eff_scale))))
            struct.pack_into("<hhh", pos_buf, i * 6, ix, iy, iz)
            struct.pack_into(
                "<bbb",
                nrm_buf,
                i * 3,
                max(-127, min(127, int(round(nx * 127.0)))),
                max(-127, min(127, int(round(ny * 127.0)))),
                max(-127, min(127, int(round(nz * 127.0)))),
            )
        idx_list = p["indices"]
        idx_buf = struct.pack(f"<{len(idx_list)}H", *idx_list)
        total_tris += len(idx_list) // 3
        submeshes.append(
            {
                "rgba": p["rgba"],
                "metal": p["metal"],
                "pos_b64": base64.b64encode(bytes(pos_buf)).decode("ascii"),
                "nrm_b64": base64.b64encode(bytes(nrm_buf)).decode("ascii"),
                "idx_b64": base64.b64encode(idx_buf).decode("ascii"),
                "idx_count": len(idx_list),
            }
        )

    return {
        "id": glb_path.stem,
        "pos_scale": eff_scale,
        "bbox_zup_mm": [
            round(max_x - min_x, 3),
            round(max_y - min_y, 3),
            round(max_z - min_z, 3),
        ],
        "tris": total_tris,
        "submeshes": submeshes,
    }
