#!/usr/bin/env python3
"""Zero-Dependency Watertight Parametric CAD Primitives (ARCH v0.4).

Generates guaranteed manifold, watertight (`open_edges == 0`) binary STL meshes
with genuine circular arcs (36-48 segments) for common hardware fabrication
features — eliminating rectangular-grid square-hole workarounds even on
lightweight models without `manifold3d` or `build123d` installed.

Every primitive returns a list of triangles `[(v0, v1, v2), ...]` with outward
right-handed normals, ready to merge or export via `write_binary_stl()`.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Iterable

Vec3 = tuple[float, float, float]
Tri = tuple[Vec3, Vec3, Vec3]


def _normal(v0: Vec3, v1: Vec3, v2: Vec3) -> Vec3:
    ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
    vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    nl = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / nl, ny / nl, nz / nl) if nl > 1e-12 else (0.0, 0.0, 1.0)


def translate(tris: Iterable[Tri], dx: float = 0.0, dy: float = 0.0, dz: float = 0.0) -> list[Tri]:
    return [
        ((a[0] + dx, a[1] + dy, a[2] + dz), (b[0] + dx, b[1] + dy, b[2] + dz), (c[0] + dx, c[1] + dy, c[2] + dz))
        for a, b, c in tris
    ]


def write_binary_stl(path: Path, tris: list[Tri], header: str = "fab_cad.primitives watertight STL") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    hdr = header.encode("ascii", errors="ignore")[:80].ljust(80, b"\x00")
    buf = bytearray(hdr)
    buf.extend(struct.pack("<I", len(tris)))
    for v0, v1, v2 in tris:
        n = _normal(v0, v1, v2)
        buf.extend(struct.pack("<12fH", *n, *v0, *v1, *v2, 0))
    path.write_bytes(bytes(buf))
    return path


def make_box(cx: float, cy: float, z0: float, sx: float, sy: float, sz: float) -> list[Tri]:
    """Axis-aligned watertight box centered in XY at (cx, cy), spanning Z in [z0, z0+sz]."""
    x0, x1 = cx - sx / 2.0, cx + sx / 2.0
    y0, y1 = cy - sy / 2.0, cy + sy / 2.0
    z1 = z0 + sz
    v = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    quads = [
        (0, 3, 2, 1),  # bottom (-Z)
        (4, 5, 6, 7),  # top (+Z)
        (0, 1, 5, 4),  # front (-Y)
        (2, 3, 7, 6),  # back (+Y)
        (1, 2, 6, 5),  # right (+X)
        (3, 0, 4, 7),  # left (-X)
    ]
    tris: list[Tri] = []
    for a, b, c, d in quads:
        tris.append((v[a], v[b], v[c]))
        tris.append((v[a], v[c], v[d]))
    return tris


def make_cylinder(cx: float, cy: float, z0: float, radius: float, height: float, segments: int = 40) -> list[Tri]:
    """Watertight vertical cylinder with genuine circular perimeter."""
    z1 = z0 + height
    bot_c: Vec3 = (cx, cy, z0)
    top_c: Vec3 = (cx, cy, z1)
    ring_b = [(cx + radius * math.cos(2 * math.pi * i / segments), cy + radius * math.sin(2 * math.pi * i / segments), z0) for i in range(segments)]
    ring_t = [(p[0], p[1], z1) for p in ring_b]
    tris: list[Tri] = []
    for i in range(segments):
        j = (i + 1) % segments
        tris.append((bot_c, ring_b[j], ring_b[i]))
        tris.append((top_c, ring_t[i], ring_t[j]))
        tris.append((ring_b[i], ring_b[j], ring_t[j]))
        tris.append((ring_b[i], ring_t[j], ring_t[i]))
    return tris


def make_tube(
    cx: float,
    cy: float,
    z0: float,
    outer_r: float,
    inner_r: float,
    height: float,
    segments: int = 48,
) -> list[Tri]:
    """Watertight annular ring / hollow boss / speaker clamp ring with real circular bore."""
    if inner_r <= 0 or inner_r >= outer_r:
        raise ValueError(f"Invalid tube radii: inner_r={inner_r}, outer_r={outer_r}")
    z1 = z0 + height
    ob, ot, ib, it = [], [], [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        ob.append((cx + outer_r * ca, cy + outer_r * sa, z0))
        ot.append((cx + outer_r * ca, cy + outer_r * sa, z1))
        ib.append((cx + inner_r * ca, cy + inner_r * sa, z0))
        it.append((cx + inner_r * ca, cy + inner_r * sa, z1))
    tris: list[Tri] = []
    for i in range(segments):
        j = (i + 1) % segments
        # Outer wall
        tris.append((ob[i], ob[j], ot[j]))
        tris.append((ob[i], ot[j], ot[i]))
        # Inner bore wall (inward facing -> reverse winding)
        tris.append((ib[j], ib[i], it[i]))
        tris.append((ib[j], it[i], it[j]))
        # Top annular cap (+Z)
        tris.append((ot[i], ot[j], it[j]))
        tris.append((ot[i], it[j], it[i]))
        # Bottom annular cap (-Z)
        tris.append((ob[j], ob[i], ib[i]))
        tris.append((ob[j], ib[i], ib[j]))
    return tris


def make_heatset_boss(
    cx: float,
    cy: float,
    z0: float,
    height: float,
    bore_d: float = 4.2,
    wall: float = 2.2,
    segments: int = 40,
) -> list[Tri]:
    """Watertight FDM heat-set insert standoff boss (default M3: bore Ø4.2mm, OD Ø8.6mm)."""
    inner_r = bore_d / 2.0
    outer_r = inner_r + wall
    return make_tube(cx, cy, z0, outer_r=outer_r, inner_r=inner_r, height=height, segments=segments)


def make_square_flange_with_round_hole(
    cx: float,
    cy: float,
    z0: float,
    sx: float,
    sy: float,
    height: float,
    hole_r: float,
    segments: int = 48,
) -> list[Tri]:
    """Watertight rectangular plate/bezel with a centered genuine circular through-hole.

    Maps each radial ray from the circular hole to the exact rectangular outer boundary,
    guaranteeing zero T-junctions and `open_edges == 0` without external CSG libraries.
    """
    hx, hy = sx / 2.0, sy / 2.0
    if hole_r <= 0 or hole_r >= min(hx, hy) - 0.4:
        raise ValueError(f"Hole radius {hole_r} too large for {sx}x{sy} plate")
    z1 = z0 + height

    # Ensure rectangle corners are exact vertices by including corner angles + uniform circle samples
    corner_angles = [math.atan2(hy, hx), math.atan2(hy, -hx), math.atan2(-hy, -hx), math.atan2(-hy, hx)]
    raw_angles = [((2.0 * math.pi * i / segments) + math.pi) % (2.0 * math.pi) - math.pi for i in range(segments)]
    angles = sorted(set(round(a, 6) for a in (raw_angles + corner_angles)))

    ob, ot, ib, it = [], [], [], []
    for a in angles:
        ca, sa = math.cos(a), math.sin(a)
        tx = hx / abs(ca) if abs(ca) > 1e-9 else 1e9
        ty = hy / abs(sa) if abs(sa) > 1e-9 else 1e9
        t = min(tx, ty)
        ox, oy = cx + t * ca, cy + t * sa
        ix, iy = cx + hole_r * ca, cy + hole_r * sa
        ob.append((ox, oy, z0))
        ot.append((ox, oy, z1))
        ib.append((ix, iy, z0))
        it.append((ix, iy, z1))

    n = len(angles)
    tris: list[Tri] = []
    for i in range(n):
        j = (i + 1) % n
        tris.append((ob[i], ob[j], ot[j]))
        tris.append((ob[i], ot[j], ot[i]))
        tris.append((ib[j], ib[i], it[i]))
        tris.append((ib[j], it[i], it[j]))
        tris.append((ot[i], ot[j], it[j]))
        tris.append((ot[i], it[j], it[i]))
        tris.append((ob[j], ob[i], ib[i]))
        tris.append((ob[j], ib[i], ib[j]))
    return tris
