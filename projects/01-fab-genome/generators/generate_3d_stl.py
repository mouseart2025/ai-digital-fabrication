#!/usr/bin/env python3
"""Zero-dependency binary STL generator for Mechanical Mimosa 3D-printable parts.

Generates watertight, slicable binary STL meshes directly from platform-v0.1.json
and genome-02-origami-lotus.json so users have immediate 3D printable files even
without installing build123d.

Outputs in projects/01-fab-genome/design/exports/:
- mimosa-base-shell.stl       (Ø92x58 mm cylindrical shell + 3 mm floor)
- mimosa-hinge-collar.stl     (Ø68/Ø52 mm top hinge ring)
- mimosa-pushrod-hub.stl      (central pushrod + Ø28 mm sliding hub)
- origami-lotus-02-petal.stl  (Variant B faceted 3D-printed translucent petal)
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


def make_cylinder(r: float, z0: float, z1: float, segs: int = 64, cx: float = 0.0, cy: float = 0.0) -> list[Tri]:
    tris: list[Tri] = []
    bc, tc = (cx, cy, z0), (cx, cy, z1)
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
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
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
        co0, si0 = math.cos(a0), math.sin(a0)
        co1, si1 = math.cos(a1), math.sin(a1)
        o00, o10 = (r_out * co0, r_out * si0, z0), (r_out * co1, r_out * si1, z0)
        o01, o11 = (r_out * co0, r_out * si0, z1), (r_out * co1, r_out * si1, z1)
        i00, i10 = (r_in * co0, r_in * si0, z0), (r_in * co1, r_in * si1, z0)
        i01, i11 = (r_in * co0, r_in * si0, z1), (r_in * co1, r_in * si1, z1)
        add_quad(tris, o00, o10, o11, o01)  # outer wall
        add_quad(tris, i10, i00, i01, i11)  # inner wall
        add_quad(tris, o01, o11, i11, i01)  # top rim
        add_quad(tris, i00, i10, o10, o00)  # bottom rim
    return tris


def make_origami_petal(length: float, width: float, thickness: float) -> list[Tri]:
    """Faceted 3D origami lotus petal with raised central spine."""
    tris: list[Tri] = []
    hw = width / 2.0
    ridge_z = 4.5
    # 5-station profile along Y (0 -> length): (y, half_width, spine_z)
    stations = [
        (0.0, 5.5, 0.0),
        (length * 0.22, hw * 0.82, ridge_z * 0.65),
        (length * 0.55, hw, ridge_z),
        (length * 0.82, hw * 0.62, ridge_z * 0.55),
        (length, 0.8, 0.2),
    ]

    def ring_pts(y: float, w: float, rz: float) -> tuple[Vec3, Vec3, Vec3, Vec3, Vec3, Vec3]:
        # Top surface: left, ridge, right; Bottom surface: left, ridge, right
        return (
            (-w, y, thickness),
            (0.0, y, rz + thickness),
            (w, y, thickness),
            (-w, y, 0.0),
            (0.0, y, rz),
            (w, y, 0.0),
        )

    rings = [ring_pts(*s) for s in stations]
    for i in range(len(rings) - 1):
        tl0, tm0, tr0, bl0, bm0, br0 = rings[i]
        tl1, tm1, tr1, bl1, bm1, br1 = rings[i + 1]
        add_quad(tris, tl0, tm0, tm1, tl1)  # top-left facet
        add_quad(tris, tm0, tr0, tr1, tm1)  # top-right facet
        add_quad(tris, bl1, bm1, bm0, bl0)  # bottom-left facet
        add_quad(tris, bm1, br1, br0, bm0)  # bottom-right facet
        add_quad(tris, bl0, tl0, tl1, bl1)  # left edge
        add_quad(tris, tr0, br0, br1, tr1)  # right edge

    # End caps (base & tip)
    tl0, tm0, tr0, bl0, bm0, br0 = rings[0]
    add_quad(tris, bl0, bm0, tm0, tl0)
    add_quad(tris, bm0, br0, tr0, tm0)
    tl1, tm1, tr1, bl1, bm1, br1 = rings[-1]
    add_quad(tris, tl1, tm1, bm1, bl1)
    add_quad(tris, tm1, tr1, br1, bm1)
    return tris


def main() -> int:
    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    g2 = json.loads((GENOMES_DIR / "genome-02-origami-lotus.json").read_text(encoding="utf-8"))

    mech = platform["mechanics"]
    base_r = mech["base_diameter_mm"] / 2.0
    base_h = mech["base_height_mm"]
    r_hinge = mech["hinge_ring_radius_mm"]
    r_hub = mech["pushrod_hub_radius_mm"]

    # 1. Base shell = solid floor (0..3 mm) + cylindrical wall (3..base_h) + 4 PCB standoffs
    base_tris = make_cylinder(base_r, 0.0, 3.0) + make_tube(base_r, base_r - 2.4, 3.0, base_h)
    for sx in (-26.0, 26.0):
        for sy in (-18.5, 18.5):
            base_tris += make_cylinder(3.2, 3.0, 8.0, segs=24, cx=sx, cy=sy)
    write_binary_stl(EXPORT_DIR / "mimosa-base-shell.stl", base_tris, "Mechanical Mimosa Base Shell")

    # 2. Top hinge collar
    collar_tris = make_tube(r_hinge + 5.0, r_hinge - 5.0, 0.0, 6.0)
    write_binary_stl(EXPORT_DIR / "mimosa-hinge-collar.stl", collar_tris, "Mechanical Mimosa Top Hinge Collar")

    # 3. Central pushrod + sliding hub (hollow Ø8 mm wire channel)
    hub_tris = make_tube(r_hub, 4.0, 0.0, 8.0) + make_tube(6.0, 4.0, 8.0, 48.0)
    write_binary_stl(EXPORT_DIR / "mimosa-pushrod-hub.stl", hub_tris, "Mechanical Mimosa Pushrod Hub")

    # 4. Variant B origami petal
    m2 = g2["morphology"]
    petal_tris = make_origami_petal(m2["petal_length_mm"], 30.0, m2["petal_thickness_mm"])
    write_binary_stl(EXPORT_DIR / "origami-lotus-02-petal.stl", petal_tris, "Origami Lotus Variant B Petal")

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
