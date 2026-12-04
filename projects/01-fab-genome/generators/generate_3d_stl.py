#!/usr/bin/env python3
"""Zero-dependency binary STL generator (v0.3) with sculpted ceramic-pebble vessel,
sensor & USB-C cutouts, stationary LED column, slotted hinge collar & umbrella lever petals.

Outputs in projects/01-fab-genome/design/exports/:
- mimosa-base-shell.stl       (Sculpted pebble Ø76->Ø94->Ø68 mm, front/rear cutouts, 4x M3 standoffs, stationary LED post)
- mimosa-hinge-collar.stl     (Top hinge ring with 8 radial U-ear hinge brackets)
- mimosa-pushrod-hub.stl      (Hollow sliding sleeve riding outside stationary LED post — zero flexing wires!)
- origami-lotus-02-petal.stl  (Variant B faceted translucent lotus petal with umbrella inner lever ear)
"""

from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
GENOMES_DIR = PROJECT_DIR / "genomes"
EXPORT_DIR = PROJECT_DIR / "design" / "exports"

Vec3 = tuple[float, float, float]
Tri = tuple[Vec3, Vec3, Vec3]


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def normal(t: Tri) -> Vec3:
    n = cross(sub(t[1], t[0]), sub(t[2], t[0]))
    l = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
    return (n[0] / l, n[1] / l, n[2] / l) if l > 1e-12 else (0.0, 0.0, 1.0)


def write_binary_stl(path: Path, tris: list[Tri], header_text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = header_text.encode("ascii", errors="ignore")[:80].ljust(80, b" ")
    with path.open("wb") as f:
        f.write(header)
        f.write(struct.pack("<I", len(tris)))
        for t in tris:
            n = normal(t)
            f.write(struct.pack("<3f3f3f3fH", *n, *t[0], *t[1], *t[2], 0))


def add_quad(tris: list[Tri], a: Vec3, b: Vec3, c: Vec3, d: Vec3) -> None:
    tris.append((a, b, c))
    tris.append((a, c, d))


def make_box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> list[Tri]:
    tris: list[Tri] = []
    v000, v100, v110, v010 = (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)
    v001, v101, v111, v011 = (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)
    add_quad(tris, v000, v010, v110, v100)  # bottom
    add_quad(tris, v001, v101, v111, v011)  # top
    add_quad(tris, v000, v100, v101, v001)  # front
    add_quad(tris, v110, v010, v011, v111)  # back
    add_quad(tris, v010, v000, v001, v011)  # left
    add_quad(tris, v100, v110, v111, v101)  # right
    return tris


def make_cylinder(r: float, z0: float, z1: float, segs: int = 48, cx: float = 0.0, cy: float = 0.0) -> list[Tri]:
    tris: list[Tri] = []
    bc, tc = (cx, cy, z0), (cx, cy, z1)
    for i in range(segs):
        a0, a1 = 2 * math.pi * i / segs, 2 * math.pi * (i + 1) / segs
        p00 = (cx + r * math.cos(a0), cy + r * math.sin(a0), z0)
        p10 = (cx + r * math.cos(a1), cy + r * math.sin(a1), z0)
        p01 = (cx + r * math.cos(a0), cy + r * math.sin(a0), z1)
        p11 = (cx + r * math.cos(a1), cy + r * math.sin(a1), z1)
        add_quad(tris, p00, p10, p11, p01)
        tris.append((bc, p10, p00))
        tris.append((tc, p01, p11))
    return tris


def make_tube(r_out: float, r_in: float, z0: float, z1: float, segs: int = 64) -> list[Tri]:
    tris: list[Tri] = []
    for i in range(segs):
        a0, a1 = 2 * math.pi * i / segs, 2 * math.pi * (i + 1) / segs
        co0, si0, co1, si1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        o00, o10 = (r_out * co0, r_out * si0, z0), (r_out * co1, r_out * si1, z0)
        o01, o11 = (r_out * co0, r_out * si0, z1), (r_out * co1, r_out * si1, z1)
        i00, i10 = (r_in * co0, r_in * si0, z0), (r_in * co1, r_in * si1, z0)
        i01, i11 = (r_in * co0, r_in * si0, z1), (r_in * co1, r_in * si1, z1)
        add_quad(tris, o00, o10, o11, o01)
        add_quad(tris, i10, i00, i01, i11)
        add_quad(tris, o01, o11, i11, i01)
        add_quad(tris, i00, i10, o10, o00)
    return tris


def make_pebble_base(base_h: float, wall: float = 2.6, segs: int = 64) -> list[Tri]:
    """Sculpted ceramic-pebble vessel: Ø76mm bottom -> Ø94mm belly -> Ø68mm neck,
    with real front smoked-acrylic sensor window (+Y) and rear USB-C cutout (-Y)."""
    # Profile (z, outer_radius)
    profile = [
        (0.0, 38.0),
        (3.0, 41.0),
        (12.0, 45.5),
        (24.0, 47.0),
        (38.0, 45.0),
        (50.0, 39.5),
        (base_h, 34.0),
    ]
    tris = make_cylinder(38.0, 0.0, 3.0, segs=segs)

    for rz in range(1, len(profile) - 1):
        z0, ro0 = profile[rz]
        z1, ro1 = profile[rz + 1]
        ri0, ri1 = ro0 - wall, ro1 - wall
        for i in range(segs):
            a0 = 2 * math.pi * i / segs
            a1 = 2 * math.pi * (i + 1) / segs
            amid = (a0 + a1) / 2.0
            # Cut rear USB-C slot (-Y, around 270 deg = 3pi/2) for z in [3..16]
            in_usbc = (z0 >= 3.0 and z1 <= 16.0 and abs(amid - 1.5 * math.pi) < 0.16)
            # Cut front sensor window (+Y, around 90 deg = pi/2) for z in [24..38]
            in_sens = (z0 >= 24.0 and z1 <= 38.0 and abs(amid - 0.5 * math.pi) < 0.22)
            if in_usbc or in_sens:
                continue
            co0, si0, co1, si1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            o00, o10 = (ro0 * co0, ro0 * si0, z0), (ro0 * co1, ro0 * si1, z0)
            o01, o11 = (ro1 * co0, ro1 * si0, z1), (ro1 * co1, ro1 * si1, z1)
            i00, i10 = (ri0 * co0, ri0 * si0, z0), (ri0 * co1, ri0 * si1, z0)
            i01, i11 = (ri1 * co0, ri1 * si0, z1), (ri1 * co1, ri1 * si1, z1)
            add_quad(tris, o00, o10, o11, o01)
            add_quad(tris, i10, i00, i01, i11)
            if rz == len(profile) - 2:
                add_quad(tris, o01, o11, i11, i01)

    # 4 PCB standoffs (52 x 37 mm) + stationary central LED diffuser post (OD 14mm, ID 8mm)
    for sx in (-26.0, 26.0):
        for sy in (-18.5, 18.5):
            tris += make_cylinder(3.2, 3.0, 8.0, segs=20, cx=sx, cy=sy)
    tris += make_tube(7.0, 4.0, 3.0, base_h + 36.0, segs=32)  # stationary LED wire post!
    # Internal servo mounting rib
    tris += make_box(12.0, 26.0, -14.0, 14.0, 3.0, 22.0)
    return tris


def make_slotted_collar(r_hinge: float, slots: int = 8) -> list[Tri]:
    tris = make_tube(r_hinge + 4.5, r_hinge - 4.5, 0.0, 6.0, segs=64)
    # Add radial hinge ear brackets around R=r_hinge
    for i in range(slots):
        a = 2 * math.pi * i / slots
        cx, cy = r_hinge * math.cos(a), r_hinge * math.sin(a)
        tris += make_box(cx - 2.5, cx + 2.5, cy - 2.5, cy + 2.5, 6.0, 12.5)
    return tris


def make_origami_petal_with_lever(length: float, width: float, thickness: float) -> list[Tri]:
    """Faceted lotus petal + umbrella inner lever ear extending 12 mm inward."""
    tris: list[Tri] = []
    hw = width / 2.0
    ridge_z = 4.8
    stations = [
        (0.0, 6.0, 0.0),
        (length * 0.24, hw * 0.85, ridge_z * 0.7),
        (length * 0.56, hw, ridge_z),
        (length * 0.84, hw * 0.60, ridge_z * 0.5),
        (length, 0.8, 0.2),
    ]

    def ring(y: float, w: float, rz: float):
        return (
            (-w, y, thickness), (0.0, y, rz + thickness), (w, y, thickness),
            (-w, y, 0.0), (0.0, y, rz), (w, y, 0.0),
        )

    rings = [ring(*s) for s in stations]
    for i in range(len(rings) - 1):
        tl0, tm0, tr0, bl0, bm0, br0 = rings[i]
        tl1, tm1, tr1, bl1, bm1, br1 = rings[i + 1]
        add_quad(tris, tl0, tm0, tm1, tl1)
        add_quad(tris, tm0, tr0, tr1, tm1)
        add_quad(tris, bl1, bm1, bm0, bl0)
        add_quad(tris, bm1, br1, br0, bm0)
        add_quad(tris, bl0, tl0, tl1, bl1)
        add_quad(tris, tr0, br0, br1, tr1)
    tl0, tm0, tr0, bl0, bm0, br0 = rings[0]
    add_quad(tris, bl0, bm0, tm0, tl0)
    add_quad(tris, bm0, br0, tr0, tm0)
    tl1, tm1, tr1, bl1, bm1, br1 = rings[-1]
    add_quad(tris, tl1, tm1, bm1, bl1)
    add_quad(tris, tm1, tr1, br1, bm1)
    # Umbrella inner lever ear (12 mm downward/inward tab for zero-lockup linkage)
    tris += make_box(-4.0, 4.0, -12.0, 0.0, 0.0, 3.0)
    return tris


def main() -> int:
    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    g2 = json.loads((GENOMES_DIR / "genome-02-origami-lotus.json").read_text(encoding="utf-8"))

    mech = platform["mechanics"]
    base_h = float(mech["base_height_mm"])
    r_hinge = float(mech["hinge_ring_radius_mm"])
    r_hub = float(mech["pushrod_hub_radius_mm"])

    base_tris = make_pebble_base(base_h)
    write_binary_stl(EXPORT_DIR / "mimosa-base-shell.stl", base_tris, "Mimosa Sculpted Pebble Base v0.3")

    collar_tris = make_slotted_collar(r_hinge, slots=8)
    write_binary_stl(EXPORT_DIR / "mimosa-hinge-collar.stl", collar_tris, "Mimosa Slotted Hinge Collar v0.3")

    # Hollow sliding sleeve (ID 15mm > stationary 14mm LED post, OD 28mm) — zero flexing wires!
    hub_tris = make_tube(r_hub, 7.6, 0.0, 12.0, segs=48) + make_tube(10.0, 7.6, 12.0, 34.0, segs=48)
    write_binary_stl(EXPORT_DIR / "mimosa-pushrod-hub.stl", hub_tris, "Mimosa Hollow Pushrod Sleeve v0.3")

    m2 = g2["morphology"]
    petal_tris = make_origami_petal_with_lever(m2["petal_length_mm"], 30.0, m2["petal_thickness_mm"])
    write_binary_stl(EXPORT_DIR / "origami-lotus-02-petal.stl", petal_tris, "Origami Lotus Petal with Inner Lever v0.3")

    for name, tris in [
        ("mimosa-base-shell.stl", base_tris),
        ("mimosa-hinge-collar.stl", collar_tris),
        ("mimosa-pushrod-hub.stl", hub_tris),
        ("origami-lotus-02-petal.stl", petal_tris),
    ]:
        p = EXPORT_DIR / name
        print(f"[STL-3D] {p.relative_to(PROJECT_DIR)} | {len(tris)} tris | {p.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
