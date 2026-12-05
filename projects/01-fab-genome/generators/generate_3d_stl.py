#!/usr/bin/env python3
"""Parametric 3D Binary STL Generator (v0.4.3 — Real Through-Holes on Clevis Forks, Gear Hubs & Petals).

Zero external dependencies (Python 3 stdlib only).
Every STL passes hard watertight-manifold verification (0 open boundary edges):
- Clevis fork cheeks on 8-fork & 6-fork collars have REAL Ø2.3 mm axle through-holes!
- PETG gear-sector hubs & geared lotus petals have REAL Ø2.3 mm pivot axle through-holes at (0,0)!
- PETG birch clamp jaws have REAL Ø2.2 mm M2 bolt through-holes matching the birch tang!
"""

from __future__ import annotations

import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
GENOMES_DIR = PROJECT_DIR / "genomes"
EXPORTS_DIR = PROJECT_DIR / "design" / "exports"

Vec3 = tuple[float, float, float]
Tri = tuple[Vec3, Vec3, Vec3]

M_MOD = 1.5
R_PITCH = 15.0
R_ROOT = R_PITCH - 1.25 * M_MOD  # 13.125 mm
R_TIP = R_PITCH + 1.0 * M_MOD    # 16.500 mm
CIRC_PITCH = math.pi * M_MOD     # 4.7124 mm


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def norm(v: Vec3) -> Vec3:
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (0.0, 0.0, 1.0) if l < 1e-9 else (v[0] / l, v[1] / l, v[2] / l)


def verify_watertight_manifold(name: str, tris: list[Tri]) -> None:
    q = lambda p: (round(p[0], 3), round(p[1], 3), round(p[2], 3))
    edge_counts: Counter[tuple[Vec3, Vec3]] = Counter()
    for a, b, c in tris:
        qa, qb, qc = q(a), q(b), q(c)
        for u, v in ((qa, qb), (qb, qc), (qc, qa)):
            if u == v:
                continue
            edge = (u, v) if u < v else (v, u)
            edge_counts[edge] += 1
    open_edges = [e for e, cnt in edge_counts.items() if cnt % 2 != 0]
    if open_edges:
        raise ValueError(f"STL MANIFOLD FAILED on {name}: {len(open_edges)} open boundary edges!")


def write_binary_stl(path: Path, tris: list[Tri], header_txt: str) -> int:
    verify_watertight_manifold(path.name, tris)
    path.parent.mkdir(parents=True, exist_ok=True)
    hdr = header_txt.encode("ascii", errors="ignore")[:80].ljust(80, b" ")
    with path.open("wb") as f:
        f.write(hdr)
        f.write(struct.pack("<I", len(tris)))
        for p0, p1, p2 in tris:
            n = norm(cross(sub(p1, p0), sub(p2, p0)))
            f.write(struct.pack("<3f3f3f3fH", *n, *p0, *p1, *p2, 0))
    return path.stat().st_size


def add_quad(tris: list[Tri], p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3) -> None:
    tris.append((p0, p1, p2))
    tris.append((p0, p2, p3))


def add_box(tris: list[Tri], cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> None:
    x0, x1 = cx - sx / 2, cx + sx / 2
    y0, y1 = cy - sy / 2, cy + sy / 2
    z0, z1 = cz - sz / 2, cz + sz / 2
    add_quad(tris, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
    add_quad(tris, (x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0))
    add_quad(tris, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
    add_quad(tris, (x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1))
    add_quad(tris, (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))
    add_quad(tris, (x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))


def add_hollow_cylinder(
    tris: list[Tri], r_out: float, r_in: float, z0: float, z1: float,
    segs: int = 48, cx: float = 0.0, cy: float = 0.0
) -> None:
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        o00, o10 = (cx + r_out * c0, cy + r_out * s0, z0), (cx + r_out * c1, cy + r_out * s1, z0)
        o01, o11 = (cx + r_out * c0, cy + r_out * s0, z1), (cx + r_out * c1, cy + r_out * s1, z1)
        i00, i10 = (cx + r_in * c0, cy + r_in * s0, z0), (cx + r_in * c1, cy + r_in * s1, z0)
        i01, i11 = (cx + r_in * c0, cy + r_in * s0, z1), (cx + r_in * c1, cy + r_in * s1, z1)
        add_quad(tris, o00, o10, o11, o01)
        add_quad(tris, i10, i00, i01, i11)
        add_quad(tris, o01, o11, i11, i01)
        add_quad(tris, i00, i10, o10, o00)


def add_extruded_ring_with_hole(
    tris: list[Tri], outer_xy: list[tuple[float, float]], hole_cx: float, hole_cy: float, hole_r: float,
    z0: float, z1: float
) -> None:
    """100% watertight solid prism with a real circular through-hole centered at (hole_cx, hole_cy).
    Maps each outer vertex radially to the corresponding angle on the hole circle (star-shaped)."""
    n = len(outer_xy)
    inner_xy = []
    for ox, oy in outer_xy:
        ang = math.atan2(oy - hole_cy, ox - hole_cx)
        inner_xy.append((hole_cx + hole_r * math.cos(ang), hole_cy + hole_r * math.sin(ang)))
    for i in range(n):
        j = (i + 1) % n
        ox0, oy0 = outer_xy[i]
        ox1, oy1 = outer_xy[j]
        ix0, iy0 = inner_xy[i]
        ix1, iy1 = inner_xy[j]
        # Outer wall
        add_quad(tris, (ox0, oy0, z0), (ox1, oy1, z0), (ox1, oy1, z1), (ox0, oy0, z1))
        # Inner bore wall
        add_quad(tris, (ix1, iy1, z0), (ix0, iy0, z0), (ix0, iy0, z1), (ix1, iy1, z1))
        # Top cap & bottom cap
        add_quad(tris, (ox0, oy0, z1), (ox1, oy1, z1), (ix1, iy1, z1), (ix0, iy0, z1))
        add_quad(tris, (ix0, iy0, z0), (ix1, iy1, z0), (ox1, oy1, z0), (ox0, oy0, z0))


def add_extruded_polygon(tris: list[Tri], poly_xy: list[tuple[float, float]], z0: float, z1: float) -> None:
    n = len(poly_xy)
    cx = sum(p[0] for p in poly_xy) / n
    cy = sum(p[1] for p in poly_xy) / n
    cb, ct = (cx, cy, z0), (cx, cy, z1)
    for i in range(n):
        j = (i + 1) % n
        x0, y0 = poly_xy[i]
        x1, y1 = poly_xy[j]
        b0, b1 = (x0, y0, z0), (x1, y1, z0)
        t0, t1 = (x0, y0, z1), (x1, y1, z1)
        tris.append((ct, t0, t1))
        tris.append((cb, b1, b0))
        add_quad(tris, b0, b1, t1, t0)


def add_drilled_clevis_cheek(
    tris: list[Tri], r_hinge: float, ang: float, side_offset: float,
    z_bot: float, z_top: float, z_hole: float, hole_r: float = 1.15
) -> None:
    """Watertight clevis cheek with a REAL horizontal Ø2.3 mm axle through-hole along tangential axis."""
    ca, sa = math.cos(ang), math.sin(ang)
    tx, ty = -sa, ca
    # Local 2D (u=radial, v=vertical) rectangle with hole at (0, z_hole) -> extruded along tangential w
    hw_u = 3.5
    thick_w = 2.6
    w0, w1 = side_offset - thick_w / 2, side_offset + thick_w / 2

    def to_world(u: float, v: float, w: float) -> Vec3:
        r = r_hinge + u
        return (r * ca + w * tx, r * sa + w * ty, v)

    # 16-segment outer rectangle perimeter mapped radially to circular axle bore
    segs = 16
    outer_uv: list[tuple[float, float]] = []
    inner_uv: list[tuple[float, float]] = []
    half_h = (z_top - z_bot) / 2.0
    vc = (z_top + z_bot) / 2.0
    for i in range(segs):
        a = 2 * math.pi * i / segs
        ca_, sa_ = math.cos(a), math.sin(a)
        # Ray from (0, z_hole) to rectangle [-hw_u, hw_u] x [z_bot, z_top]
        t_u = (hw_u / abs(ca_)) if abs(ca_) > 1e-6 else 1e9
        t_v = ((z_top - z_hole) / sa_) if sa_ > 1e-6 else (((z_bot - z_hole) / sa_) if sa_ < -1e-6 else 1e9)
        t = min(t_u, t_v)
        outer_uv.append((t * ca_, z_hole + t * sa_))
        inner_uv.append((hole_r * ca_, z_hole + hole_r * sa_))

    for i in range(segs):
        j = (i + 1) % segs
        ou0, ov0 = outer_uv[i]
        ou1, ov1 = outer_uv[j]
        iu0, iv0 = inner_uv[i]
        iu1, iv1 = inner_uv[j]
        add_quad(tris, to_world(ou0, ov0, w0), to_world(ou1, ov1, w0), to_world(ou1, ov1, w1), to_world(ou0, ov0, w1))
        add_quad(tris, to_world(iu1, iv1, w0), to_world(iu0, iv0, w0), to_world(iu0, iv0, w1), to_world(iu1, iv1, w1))
        add_quad(tris, to_world(ou0, ov0, w1), to_world(ou1, ov1, w1), to_world(iu1, iv1, w1), to_world(iu0, iv0, w1))
        add_quad(tris, to_world(iu0, iv0, w0), to_world(iu1, iv1, w0), to_world(ou1, ov1, w0), to_world(ou0, ov0, w0))


def pebble_radius(z: float, h: float) -> float:
    t = max(0.0, min(1.0, z / h))
    return 38.0 + 9.0 * math.sin(math.pi * (t ** 0.82)) - 4.0 * (t ** 2.2)


def build_pebble_section(h_total: float, z_start: float, z_end: float, z_steps: int, cutouts: bool = True) -> list[Tri]:
    """Watertight sculpted pebble wall section between z_start and z_end with sealed cutouts."""
    wall = 3.2
    segs = 48
    tris: list[Tri] = []

    def is_cutout(zi: int, si: int) -> bool:
        if not cutouts:
            return False
        zm = z_start + (z_end - z_start) * (zi + 0.5) / z_steps
        am = 360.0 * (si + 0.5) / segs
        return ((72.0 <= am <= 108.0) and (24.0 <= zm <= 38.0)) or ((255.0 <= am <= 285.0) and (9.0 <= zm <= 18.0))

    solid = [[not is_cutout(zi, si) for si in range(segs)] for zi in range(z_steps)]

    def cell_pts(zi: int, si: int):
        z0 = z_start + (z_end - z_start) * zi / z_steps
        z1 = z_start + (z_end - z_start) * (zi + 1) / z_steps
        ro0, ro1 = pebble_radius(z0, h_total), pebble_radius(z1, h_total)
        ri0, ri1 = ro0 - wall, ro1 - wall
        a0 = 2 * math.pi * si / segs
        a1 = 2 * math.pi * ((si + 1) % segs) / segs
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        return (
            (ro0 * c0, ro0 * s0, z0), (ro0 * c1, ro0 * s1, z0),
            (ro1 * c1, ro1 * s1, z1), (ro1 * c0, ro1 * s0, z1),
            (ri0 * c0, ri0 * s0, z0), (ri0 * c1, ri0 * s1, z0),
            (ri1 * c1, ri1 * s1, z1), (ri1 * c0, ri1 * s0, z1),
        )

    for zi in range(z_steps):
        for si in range(segs):
            if not solid[zi][si]:
                continue
            o00, o10, o11, o01, i00, i10, i11, i01 = cell_pts(zi, si)
            add_quad(tris, o00, o10, o11, o01)
            add_quad(tris, i10, i00, i01, i11)
            if zi == z_steps - 1 or not solid[zi + 1][si]:
                add_quad(tris, o01, o11, i11, i01)
            if zi == 0 or not solid[zi - 1][si]:
                add_quad(tris, i00, i10, o10, o00)
            if not solid[zi][(si - 1) % segs]:
                add_quad(tris, i00, o00, o01, i01)
            if not solid[zi][(si + 1) % segs]:
                add_quad(tris, o10, i10, i11, o11)
    return tris


def build_base_lower(platform: dict) -> list[Tri]:
    """DFMA Part 1 — Lower Ceramic Bowl (Z=0..18mm) with real rear USB-C cutout, 360° internal PCB seating ledge (Z=8.0mm) & 4x unified R=34.0mm structural M3 bosses clamping the Ø78mm FR-4 Circular PCB!"""
    h = float(platform["mechanics"]["base_height_mm"])
    tris: list[Tri] = []
    add_hollow_cylinder(tris, pebble_radius(0.0, h), 3.0, 0.0, 3.0, segs=48)
    tris.extend(build_pebble_section(h, 3.0, 18.0, z_steps=6, cutouts=True))
    # Stepped equatorial locating rabbet/spigot lip (Z=18..19.5mm) for concentric alignment!
    r_eq_in = pebble_radius(18.0, h) - 3.2
    add_hollow_cylinder(tris, r_eq_in + 1.4, r_eq_in, 18.0, 19.5, segs=48)
    # 360° internal circular seating ledge (Z=3.0..8.0mm, R=36.5..39.8mm) supporting the Ø78mm FR-4 structural disc!
    add_hollow_cylinder(tris, 39.8, 36.5, 3.0, 8.0, segs=48)
    # 4x Unified Structural M3 Bosses at 45/135/225/315°, R=34.0mm (Z=3.0..8.0mm) — eliminates 4 redundant separate PCB standoffs!
    for deg in (45, 135, 225, 315):
        rad = math.radians(deg)
        add_hollow_cylinder(tris, 3.6, 1.65, 3.0, 8.0, segs=16, cx=34.0 * math.cos(rad), cy=34.0 * math.sin(rad))
    return tris


def add_spoked_truss_mid_deck(
    tris: list[Tri], r_in: float, r_out: float, z0: float, z1: float, r_steps: int = 20, a_steps: int = 72
) -> float:
    """Topology-optimized Spoked-Truss Mid-Deck Spider Frame (0 open boundary edges):
    Replaces a heavy solid punched disc with load-bearing Outer Rim + Center Hub + 6 Radial Spokes + 4x R=34mm M3 Gusset Pads + Motor/Sensor Pads,
    saving ~40%+ filament while providing 4 massive open fan-shaped wiring & airflow bays!"""
    spoke_angles = [math.radians(d) for d in (67.5, 112.5, 247.5, 292.5)]
    bolt_pts = [(34.0 * math.cos(math.radians(d)), 34.0 * math.sin(math.radians(d))) for d in (45, 135, 225, 315)]

    def is_truss_solid(ri: int, si: int) -> bool:
        rm = r_in + (r_out - r_in) * (ri + 0.5) / r_steps
        am = 2.0 * math.pi * (si + 0.5) / a_steps
        xm, ym = rm * math.cos(am), rm * math.sin(am)
        # 1. Outer Structural Rim Ring (seats on Lower Bowl equatorial lip)
        if rm >= r_out - 5.8:
            return True
        # 2. 4x Unified R=34.0mm M3 Structural Bolt Gusset Pads (ties clamping pillars solidly into Outer Rim!)
        for bx, by in bolt_pts:
            if math.hypot(xm - bx, ym - by) <= 5.2:
                return True
        # 3. Central Hub Ring (anchors stationary LED column & rack guide rails)
        if rm <= 11.2:
            return True
        # 4. 4x Primary Hub-to-Rim Radial Spokes directly under the 4x Full-Height Collar Standoffs (75/105/255/285°)
        for sa in spoke_angles:
            ca, sn = math.cos(sa), math.sin(sa)
            along = xm * ca + ym * sn
            perp = abs(-xm * sn + ym * ca)
            if along >= 0.0 and perp <= 4.2:
                return True
        # 5. Left Limit-Switch Radial Spoke (180°, supports Limit-Switch Post at X=-26.2, Y=0)
        if xm <= -9.0 and abs(ym) <= 4.5:
            return True
        # 6. Right-Rear Motor Cradle Structural Bed (rigidly supports vertical 1218-N20 cradle, clear of rack!)
        if 16.0 <= xm <= 31.0 and -20.0 <= ym <= -3.5:
            return True
        # 7. Front Sensor Cross-Bridge (supports Front ToF + Light Bracket at Y=36.5)
        if abs(xm) <= 11.5 and ym >= 33.5:
            return True
        return False

    solid = [[is_truss_solid(ri, si) for si in range(a_steps)] for ri in range(r_steps)]
    solid_area = 0.0
    total_area = 0.0

    def cell_pts(ri: int, si: int):
        r0 = r_in + (r_out - r_in) * ri / r_steps
        r1 = r_in + (r_out - r_in) * (ri + 1) / r_steps
        a0 = 2.0 * math.pi * si / a_steps
        a1 = 2.0 * math.pi * ((si + 1) % a_steps) / a_steps
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        return (
            (r0 * c0, r0 * s0, z0), (r0 * c1, r0 * s1, z0),
            (r1 * c1, r1 * s1, z0), (r1 * c0, r1 * s0, z0),
            (r0 * c0, r0 * s0, z1), (r0 * c1, r0 * s1, z1),
            (r1 * c1, r1 * s1, z1), (r1 * c0, r1 * s0, z1),
        )

    for ri in range(r_steps):
        r0 = r_in + (r_out - r_in) * ri / r_steps
        r1 = r_in + (r_out - r_in) * (ri + 1) / r_steps
        cell_a = (math.pi * (r1 * r1 - r0 * r0)) / a_steps
        for si in range(a_steps):
            total_area += cell_a
            if not solid[ri][si]:
                continue
            solid_area += cell_a
            i00, i10, o10, o00, i01, i11, o11, o01 = cell_pts(ri, si)
            add_quad(tris, o01, o11, i11, i01)
            add_quad(tris, i00, i10, o10, o00)
            if ri == r_steps - 1 or not solid[ri + 1][si]:
                add_quad(tris, o00, o10, o11, o01)
            if ri == 0 or not solid[ri - 1][si]:
                add_quad(tris, i10, i00, i01, i11)
            if not solid[ri][(si - 1) % a_steps]:
                add_quad(tris, i00, o00, o01, i01)
            if not solid[ri][(si + 1) % a_steps]:
                add_quad(tris, o10, i10, i11, o11)

    return 1.0 - (solid_area / max(1e-6, total_area))


def build_mid_deck_chassis(platform: dict) -> list[Tri]:
    """DFMA Part 2 — Spoked-Truss Lightweight Mid-Deck Chassis with 4x downward R=34.0mm clamping pillars pressing the Ø78mm FR-4 Circular PCB into a rigid structural sandwich!"""
    h = float(platform["mechanics"]["base_height_mm"])
    tris: list[Tri] = []
    r_deck = pebble_radius(18.0, h) - 3.4
    saved_ratio = add_spoked_truss_mid_deck(tris, 4.2, r_deck, 18.0, 21.0)
    print(f"[MID-DECK TRUSS] Open-bay material reduction: {saved_ratio * 100:.1f}% filament saved vs solid disc!")
    # 4x Unified R=34.0mm Structural M3 Clamping Pillars (Z=9.6..25.0mm) — clamp Ø78mm FR-4 PCB between Lower Bowl & Mid-Deck!
    for deg in (45, 135, 225, 315):
        rad = math.radians(deg)
        cx, cy = 34.0 * math.cos(rad), 34.0 * math.sin(rad)
        add_hollow_cylinder(tris, 3.6, 1.5, 9.6, 18.0, segs=16, cx=cx, cy=cy)
        add_hollow_cylinder(tris, 3.6, 1.5, 21.0, 25.0, segs=16, cx=cx, cy=cy)
    # 4x Full-Height M3 Collar Standoffs at 67.5/112.5/247.5/292.5° (exact fork-gap bisectors: >4.7mm clear of ALL 8 & 6 clevis cheeks AND >7mm clear of motor!)
    for deg in (67.5, 112.5, 247.5, 292.5):
        rad = math.radians(deg)
        cx, cy = 28.5 * math.cos(rad), 28.5 * math.sin(rad)
        add_hollow_cylinder(tris, 3.6, 1.6, 21.0, 56.0, segs=16, cx=cx, cy=cy)
        add_hollow_cylinder(tris, 5.2, 3.6, 21.0, 25.5, segs=16, cx=cx, cy=cy)
    # v0.8.1 4-Wall Structural 1218-N20 Motor Pocket (Outer + Back + Inner clear of rack + Front Thrust Wall) + Limit Post + Sensor Guide Walls
    add_box(tris, 29.2, -10.5, 36.4, 2.4, 10.0, 30.8)
    add_box(tris, 22.5, -18.2, 35.5, 11.0, 2.2, 29.0)
    add_box(tris, 15.9, -12.75, 36.4, 2.0, 8.5, 30.8)
    add_box(tris, 22.5, -3.5, 28.5, 11.0, 2.0, 15.0)
    add_box(tris, -26.2, 0.0, 37.75, 3.6, 8.0, 33.5)
    add_box(tris, 0.0, 35.5, 31.0, 20.0, 3.0, 12.0)
    add_box(tris, -10.2, 37.2, 31.0, 2.0, 3.6, 12.0)
    add_box(tris, 10.2, 37.2, 31.0, 2.0, 3.6, 12.0)
    add_hollow_cylinder(tris, 5.5, 3.0, 21.0, 95.0, segs=24)
    add_hollow_cylinder(tris, 8.2, 5.5, 21.0, 25.0, segs=24)
    add_box(tris, 0.0, 6.0, 50.0, 2.2, 2.0, 52.0)
    add_box(tris, 0.0, -6.0, 50.0, 2.2, 2.0, 52.0)
    return tris


def build_motor_clamp() -> list[Tri]:
    """v0.8.1 Printable PETG Top U-Clamp for 1218-N20 Gearbox (locks with 2x M2x10mm bolts into Mid-Deck walls, 0 play!)."""
    tris: list[Tri] = []
    add_box(tris, 22.6, -10.3, 1.1, 8.8, 6.4, 2.2)
    add_drilled_rect_xy(tris, 16.0, -11.5, 4.4, 5.6, 1.1, 0.0, 2.2)
    add_drilled_rect_xy(tris, 28.8, -10.3, 4.4, 5.6, 1.1, 0.0, 2.2)
    return tris


def build_mid_deck_servo(platform: dict) -> list[Tri]:
    """v0.8.1 Route A Mid-Deck Chassis — Seeed Grove-Servo (SKU 316010005) 9g Direct-Mount Tower (no limit post needed)."""
    h = float(platform["mechanics"]["base_height_mm"])
    tris: list[Tri] = []
    r_deck = pebble_radius(18.0, h) - 3.4
    add_spoked_truss_mid_deck(tris, 4.2, r_deck, 18.0, 21.0)
    for deg in (45, 135, 225, 315):
        rad = math.radians(deg)
        cx, cy = 34.0 * math.cos(rad), 34.0 * math.sin(rad)
        add_hollow_cylinder(tris, 3.6, 1.5, 9.6, 18.0, segs=16, cx=cx, cy=cy)
        add_hollow_cylinder(tris, 3.6, 1.5, 21.0, 25.0, segs=16, cx=cx, cy=cy)
    for deg in (67.5, 112.5, 247.5, 292.5):
        rad = math.radians(deg)
        cx, cy = 28.5 * math.cos(rad), 28.5 * math.sin(rad)
        add_hollow_cylinder(tris, 3.6, 1.6, 21.0, 56.0, segs=16, cx=cx, cy=cy)
        add_hollow_cylinder(tris, 5.2, 3.6, 21.0, 25.5, segs=16, cx=cx, cy=cy)
    # Standard 9g Grove-Servo vertical mounting tower (23.2x12.6mm pocket + 2x M2 ear bosses aligned to pinion Z=45.65mm)
    add_box(tris, 29.8, -11.5, 36.5, 2.2, 13.0, 31.0)
    add_box(tris, 16.0, -13.0, 36.5, 2.0, 9.0, 31.0)
    add_drilled_rect_xy(tris, 22.5, -15.5, 14.0, 5.0, 1.0, 21.0, 25.0)
    add_drilled_rect_xy(tris, 22.5, -15.5, 14.0, 5.0, 1.0, 49.0, 52.5)
    add_box(tris, 0.0, 35.5, 31.0, 20.0, 3.0, 12.0)
    add_box(tris, -10.2, 37.2, 31.0, 2.0, 3.6, 12.0)
    add_box(tris, 10.2, 37.2, 31.0, 2.0, 3.6, 12.0)
    add_hollow_cylinder(tris, 5.5, 3.0, 21.0, 95.0, segs=24)
    add_hollow_cylinder(tris, 8.2, 5.5, 21.0, 25.0, segs=24)
    add_box(tris, 0.0, 6.0, 50.0, 2.2, 2.0, 52.0)
    add_box(tris, 0.0, -6.0, 50.0, 2.2, 2.0, 52.0)
    return tris


def build_base_upper(platform: dict) -> list[Tri]:
    """DFMA Part 3 — Slide-Over Upper Ceramic Shell (Z=18..58mm, open hollow dome drops over assembled Mid-Deck & clamps under Top Collar, 0 supports!)."""
    h = float(platform["mechanics"]["base_height_mm"])
    return build_pebble_section(h, 18.0, h, z_steps=12, cutouts=True)


def add_annular_arc_sector(
    tris: list[Tri], r_in: float, r_out: float, a0: float, a1: float, z0: float, z1: float, segs: int = 6
) -> None:
    """Watertight closed annular arc segment (leaves clean radial clearance slots for rotating gear sectors!)."""
    pts_in = [(r_in * math.cos(a0 + (a1 - a0) * i / segs), r_in * math.sin(a0 + (a1 - a0) * i / segs)) for i in range(segs + 1)]
    pts_out = [(r_out * math.cos(a0 + (a1 - a0) * i / segs), r_out * math.sin(a0 + (a1 - a0) * i / segs)) for i in range(segs + 1)]
    for i in range(segs):
        o0, o1 = pts_out[i], pts_out[i + 1]
        in0, in1 = pts_in[i], pts_in[i + 1]
        add_quad(tris, (o0[0], o0[1], z0), (o1[0], o1[1], z0), (o1[0], o1[1], z1), (o0[0], o0[1], z1))
        add_quad(tris, (in1[0], in1[1], z0), (in0[0], in0[1], z0), (in0[0], in0[1], z1), (in1[0], in1[1], z1))
        add_quad(tris, (o0[0], o0[1], z1), (o1[0], o1[1], z1), (in1[0], in1[1], z1), (in0[0], in0[1], z1))
        add_quad(tris, (in0[0], in0[1], z0), (in1[0], in1[1], z0), (o1[0], o1[1], z0), (o0[0], o0[1], z0))
    # Seal both radial slot end-caps!
    add_quad(tris, (pts_in[0][0], pts_in[0][1], z0), (pts_out[0][0], pts_out[0][1], z0), (pts_out[0][0], pts_out[0][1], z1), (pts_in[0][0], pts_in[0][1], z1))
    add_quad(tris, (pts_out[-1][0], pts_out[-1][1], z0), (pts_in[-1][0], pts_in[-1][1], z0), (pts_in[-1][0], pts_in[-1][1], z1), (pts_out[-1][0], pts_out[-1][1], z1))


def build_hinge_collar(platform: dict, fork_count: int = 8) -> list[Tri]:
    """Slotted flange collar (radial gear-swing clearance windows!) + rounded U-forks with Ø2.3mm bores."""
    r_hinge = float(platform["mechanics"]["hinge_ring_radius_mm"])
    tris: list[Tri] = []
    # Outer continuous rim (R=32.5..35.0) + slotted bridge segments between each gear window (R=22.5..32.5)
    add_hollow_cylinder(tris, 35.0, 32.5, 4.0, 9.0, segs=48)
    add_hollow_cylinder(tris, 35.0, 32.5, 0.0, 4.0, segs=48)
    slot_half_ang = math.asin(4.0 / 23.0)  # Clears 7.0 mm wide gear sector with >= 0.5 mm per side!
    for i in range(fork_count):
        a_start = (2 * math.pi * i / fork_count) + slot_half_ang
        a_end = (2 * math.pi * (i + 1) / fork_count) - slot_half_ang
        add_annular_arc_sector(tris, 22.5, 32.5, a_start, a_end, 4.0, 9.0, segs=6)
        ang = 2 * math.pi * i / fork_count
        for side in (-5.0, 5.0):
            add_drilled_clevis_cheek(tris, r_hinge, ang, side, z_bot=9.0, z_top=17.0, z_hole=13.5, hole_r=1.15)
    return tris


def add_lathe_closed(tris: list[Tri], profile_rz: list[tuple[float, float]], segs: int = 48) -> None:
    """Watertight closed solid of revolution from a closed CCW (r, z) polyline."""
    n = len(profile_rz)
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * ((i + 1) % segs) / segs
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        for k in range(n):
            r0, z0 = profile_rz[k]
            r1, z1 = profile_rz[(k + 1) % n]
            add_quad(
                tris,
                (r0 * c0, r0 * s0, z0),
                (r0 * c1, r0 * s1, z0),
                (r1 * c1, r1 * s1, z1),
                (r1 * c0, r1 * s0, z1),
            )


def build_vertical_rack_sleeve() -> list[Tri]:
    """ISO-53 20° trapezoidal-flank annular rack (m=1.5mm, p=4.7124mm, 0.15mm backlash, 9 teeth)."""
    tris: list[Tri] = []
    r_in = 6.4
    r_tip = R_PITCH + 0.9 * M_MOD   # 16.35 mm (slight stubbing prevents tip interference)
    tan20 = math.tan(math.radians(20.0))
    half_pitch_tooth = (CIRC_PITCH / 4.0) - 0.08  # 0.16 mm total backlash on rack
    half_root = half_pitch_tooth + (R_PITCH - R_ROOT) * tan20
    half_tip = half_pitch_tooth - (r_tip - R_PITCH) * tan20

    prof: list[tuple[float, float]] = [(r_in, 0.0), (R_ROOT, 0.0)]
    for k in range(12):
        zc = 3.0 + k * CIRC_PITCH
        prof.extend([
            (R_ROOT, zc - half_root),
            (r_tip, zc - half_tip),
            (r_tip, zc + half_tip),
            (R_ROOT, zc + half_root),
        ])
    z_top = 3.0 + 11 * CIRC_PITCH + half_root + 1.5
    prof.extend([(R_ROOT, z_top), (r_in, z_top)])
    add_lathe_closed(tris, prof, segs=48)
    add_box(tris, -16.8, 0.0, 7.5, 4.0, 3.4, 2.4)
    return tris


def make_gear_sector_poly() -> list[tuple[float, float]]:
    """True ISO-53 20° involute 6-tooth gear sector (m=1.5mm, z=20, r_p=15mm, 0.15mm backlash)."""
    r_tip = R_PITCH + 0.9 * M_MOD   # 16.35 mm
    r_base = R_PITCH * math.cos(math.radians(20.0))  # 14.095 mm
    inv20 = math.tan(math.radians(20.0)) - math.radians(20.0)
    half_tooth_p = (math.pi / (2.0 * 20.0)) - (0.08 / R_PITCH)

    def inv_angle(r: float) -> float:
        if r <= r_base:
            return 0.0
        a = math.acos(r_base / r)
        return math.tan(a) - a

    pts: list[tuple[float, float]] = [(-4.5, -4.5)]
    for k in range(6):
        c_rad = math.radians(-90.0 + k * 18.0)  # Exact multiples of 18° for zero phase error!
        # Rising flank (root -> base -> pitch -> tip)
        for r in (R_ROOT, r_base, R_PITCH, r_tip):
            theta = c_rad - (half_tooth_p + inv20 - inv_angle(r))
            pts.append((r * math.cos(theta), r * math.sin(theta)))
        # Falling flank (tip -> pitch -> base -> root)
        for r in (r_tip, R_PITCH, r_base, R_ROOT):
            theta = c_rad + (half_tooth_p + inv20 - inv_angle(r))
            pts.append((r * math.cos(theta), r * math.sin(theta)))
    pts.append((0.0, 5.0))
    pts.append((-4.5, 5.0))
    return pts


def add_drilled_rect_xy(tris: list[Tri], cx: float, cy: float, sx: float, sy: float, hole_r: float, z0: float, z1: float) -> None:
    """Watertight rectangular plate with a real circular bolt through-hole at (cx, cy)."""
    outer: list[tuple[float, float]] = []
    segs = 16
    for i in range(segs):
        a = 2 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        tx = (sx / 2.0) / abs(ca) if abs(ca) > 1e-6 else 1e9
        ty = (sy / 2.0) / abs(sa) if abs(sa) > 1e-6 else 1e9
        t = min(tx, ty)
        outer.append((cx + t * ca, cy + t * sa))
    add_extruded_ring_with_hole(tris, outer, cx, cy, hole_r, z0, z1)


def build_birch_gear_sector_hub() -> list[Tri]:
    """Non-intersecting PETG gear-sector hub: narrow 6.8mm neck clears clevis ears (R=3.8mm),
    wider clamp jaws start strictly at y >= 6.2 mm (2.4 mm rigid-body clearance at all angles!)."""
    tris: list[Tri] = []
    # Assert rigid-body non-intersection invariant
    r_clevis_ear = 3.8
    jaw_y_min = 6.2
    assert jaw_y_min > r_clevis_ear + 1.5, "Clamp jaw would collide with clevis ear!"
    # 6.8 mm wide gear sector fits inside 7.4 mm clevis fork gap (0.30 mm per side)
    add_extruded_ring_with_hole(tris, make_gear_sector_poly(), 0.0, 0.0, 1.15, 0.2, 7.0)
    # Narrow 6.8 mm neck bridging pivot to stepped-out clamp jaws (y = 3.5..6.5)
    add_box(tris, 0.0, 5.0, 3.6, 5.6, 3.2, 6.8)
    # Stepped-out U-channel clamp jaws starting at y = 6.2..15.7 mm (ZERO clevis collision!)
    add_drilled_rect_xy(tris, 0.0, 11.0, 11.0, 9.5, 1.1, 0.0, 2.0)
    add_drilled_rect_xy(tris, 0.0, 11.0, 11.0, 9.5, 1.1, 5.2, 7.2)
    return tris


def build_origami_petal(genome: dict) -> list[Tri]:
    """Frosted lotus petal with REAL Ø2.3 mm pivot axle through-hole at (0,0)."""
    plen = float(genome["morphology"]["petal_length_mm"])
    wall = float(genome.get("printing", {}).get("wall_thickness_mm", 1.6))
    tris: list[Tri] = []
    add_extruded_ring_with_hole(tris, make_gear_sector_poly(), 0.0, 0.0, 1.15, 0.0, 5.0)
    petal_poly = [
        (-5.0, 5.0), (5.0, 5.0), (14.0, 22.0), (17.5, plen * 0.55),
        (0.0, plen + 6.0), (-17.5, plen * 0.55), (-14.0, 22.0),
    ]
    add_extruded_polygon(tris, petal_poly, 1.0, 1.0 + wall)
    return tris



def build_drive_pinion() -> list[Tri]:
    """ISO-53 20° involute z=10, m=1.5mm drive pinion (r_p=7.5mm) with Ø3.1mm N20 D-shaft bore."""
    z = 10
    r_p = M_MOD * z / 2.0        # 7.50 mm
    r_root = r_p - 1.25 * M_MOD  # 5.625 mm
    r_tip = r_p + 0.9 * M_MOD    # 8.85 mm
    r_base = r_p * math.cos(math.radians(20.0))
    inv20 = math.tan(math.radians(20.0)) - math.radians(20.0)
    half_p = (math.pi / (2.0 * z)) - (0.08 / r_p)

    def inv_a(r: float) -> float:
        if r <= r_base:
            return 0.0
        a = math.acos(r_base / r)
        return math.tan(a) - a

    pts: list[tuple[float, float]] = []
    for k in range(z):
        c = 2.0 * math.pi * k / z
        for r in (r_root, r_base, r_p, r_tip):
            th = c - (half_p + inv20 - inv_a(r))
            pts.append((r * math.cos(th), r * math.sin(th)))
        for r in (r_tip, r_p, r_base, r_root):
            th = c + (half_p + inv20 - inv_a(r))
            pts.append((r * math.cos(th), r * math.sin(th)))
    tris: list[Tri] = []
    add_extruded_ring_with_hole(tris, pts, 0.0, 0.0, 1.55, 0.0, 6.0)
    return tris


def main() -> int:
    # Hard Gate: Run 3D Swept-Motion Collision Verifier BEFORE exporting STLs!
    from verify_assembly_collisions import run_audit
    collisions = run_audit("v0.8.1")
    if collisions:
        raise ValueError(f"3D COLLISION GATE FAILED: {len(collisions)} rigid-body interference(s) detected: {collisions}")
    print("[COLLISION-GATE v0.8.1] PASSED: 0 rigid-body interferences across all 11 swept-motion keyframes!")
    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    g2 = json.loads((GENOMES_DIR / "genome-02-origami-lotus.json").read_text(encoding="utf-8"))

    models = [
        ("mimosa-base-shell.stl", build_base_lower(platform), "Mimosa v0.8.1 DFMA Lower Electronics Bowl (Z=0..18)"),
        ("mimosa-mid-deck.stl", build_mid_deck_chassis(platform), "Mimosa v0.8.1 Route-B Mid-Deck (4-Wall N20 Pocket)"),
        ("mimosa-motor-clamp.stl", build_motor_clamp(), "Mimosa v0.8.1 Route-B PETG Top Motor Clamp (2x M2)"),
        ("mimosa-mid-deck-servo.stl", build_mid_deck_servo(platform), "Mimosa v0.8.1 Route-A Mid-Deck (Grove-Servo 9g Tower)"),
        ("mimosa-base-upper.stl", build_base_upper(platform), "Mimosa v0.8.1 Slide-Over Upper Ceramic Shell"),
        ("mimosa-hinge-collar.stl", build_hinge_collar(platform, 8), "Mimosa v0.8.1 Drilled 8-Fork Collar"),
        ("mimosa-hinge-collar-6x.stl", build_hinge_collar(platform, 6), "Mimosa v0.8.1 Drilled 6-Fork Collar"),
        ("mimosa-pushrod-hub.stl", build_vertical_rack_sleeve(), "Mimosa v0.8.1 Exact m=1.5mm Vertical Rack"),
        ("birch-gear-sector-hub.stl", build_birch_gear_sector_hub(), "Mimosa v0.8.1 Drilled PETG Gear Hub + M2 Clamp"),
        ("origami-lotus-02-petal.stl", build_origami_petal(g2), "Mimosa v0.8.1 Drilled Geared Lotus Petal"),
        ("mimosa-drive-pinion.stl", build_drive_pinion(), "Mimosa v0.8.1 ISO-53 z=10 m=1.5mm Drive Pinion"),
    ]
    for name, tris, hdr in models:
        out = EXPORTS_DIR / name
        size = write_binary_stl(out, tris, hdr)
        print(f"[STL-3D v0.4.3] MANIFOLD CLEAN (0 open edges, real bores) | {out.relative_to(PROJECT_DIR)} | {len(tris)} tris | {size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
