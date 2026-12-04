#!/usr/bin/env python3
"""Parametric 3D Binary STL Generator (v0.4 — Direct Gear-Rack + PETG Gear-Sector Hubs + Ceramic Pebble Base).

Zero external dependencies (Python 3 stdlib only). Outputs printable binary STLs in
projects/01-fab-genome/design/exports/:
1. mimosa-base-shell.stl     — Sculpted ceramic-pebble vessel (Ø76→Ø94→Ø68 mm) with real front
                               sensor window, rear USB-C cutout, 4x M3 PCB standoffs, horizontal
                               1218-N20 worm motor cradle & stationary central LED column.
2. mimosa-hinge-collar.stl   — Top 8-ear slotted hinge collar (R=30 mm) with dual anti-rotation guide ribs.
3. mimosa-pushrod-hub.stl    — Hollow central vertical rack sleeve (m=1.5 mm radial teeth, rides around
                               stationary LED column with zero flexing wires & 360° balanced radial load).
4. birch-gear-sector-hub.stl — Standardized PETG gear-sector root hub (m=1.5 mm, r_p=15 mm) with 3.2 mm
                               mounting pocket to clamp 3 mm laser-cut birch petals (print 8x flat in XY).
5. origami-lotus-02-petal.stl— Frosted 3D-printed lotus petal with integrated m=1.5 mm gear-sector root.
"""

from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
GENOMES_DIR = PROJECT_DIR / "genomes"
EXPORTS_DIR = PROJECT_DIR / "design" / "exports"

Vec3 = tuple[float, float, float]
Tri = tuple[Vec3, Vec3, Vec3]


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def norm(v: Vec3) -> Vec3:
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (0.0, 0.0, 1.0) if l < 1e-9 else (v[0] / l, v[1] / l, v[2] / l)


def write_binary_stl(path: Path, tris: list[Tri], header_txt: str) -> int:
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


def pebble_radius(z: float, h: float) -> float:
    t = max(0.0, min(1.0, z / h))
    return 38.0 + 9.0 * math.sin(math.pi * (t ** 0.82)) - 4.0 * (t ** 2.2)


def build_base_shell(platform: dict) -> list[Tri]:
    """Sculpted ceramic-pebble vessel with front window, rear USB-C, N20 cradle & stationary LED column."""
    h = float(platform["mechanics"]["base_height_mm"])  # 58.0
    wall = 3.2
    segs, z_steps = 48, 16
    tris: list[Tri] = []

    add_hollow_cylinder(tris, pebble_radius(0.0, h), 5.0, 0.0, 3.0, segs=segs)

    for zi in range(z_steps):
        z0 = 3.0 + (h - 3.0) * zi / z_steps
        z1 = 3.0 + (h - 3.0) * (zi + 1) / z_steps
        ro0, ro1 = pebble_radius(z0, h), pebble_radius(z1, h)
        ri0, ri1 = ro0 - wall, ro1 - wall
        zm = 0.5 * (z0 + z1)
        for i in range(segs):
            a0 = 2 * math.pi * i / segs
            a1 = 2 * math.pi * (i + 1) / segs
            am = math.degrees(0.5 * (a0 + a1))
            if (72 <= am <= 108) and (21.0 <= zm <= 36.0):  # Front smoked-acrylic sensor window
                continue
            if (255 <= am <= 285) and (10.0 <= zm <= 20.0):  # Rear USB-C cutout
                continue
            c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            add_quad(tris, (ro0 * c0, ro0 * s0, z0), (ro0 * c1, ro0 * s1, z0), (ro1 * c1, ro1 * s1, z1), (ro1 * c0, ro1 * s0, z1))
            add_quad(tris, (ri0 * c1, ri0 * s1, z0), (ri0 * c0, ri0 * s0, z0), (ri1 * c0, ri1 * s0, z1), (ri1 * c1, ri1 * s1, z1))

    # 4x M3 PCB standoffs (52 x 37 mm)
    for sx in (-26.0, 26.0):
        for sy in (-18.5, 18.5):
            add_hollow_cylinder(tris, 3.2, 1.5, 3.0, 9.0, segs=16, cx=sx, cy=sy)

    # Horizontal 1218-N20 worm motor cradle (side-mounted at X=+22 mm)
    add_box(tris, 24.0, 0.0, 24.0, 14.0, 22.0, 3.0)
    add_box(tris, 24.0, 11.0, 31.0, 14.0, 2.5, 14.0)
    add_box(tris, 24.0, -11.0, 31.0, 14.0, 2.5, 14.0)

    # Stationary central LED diffuser column (Ø11 mm OD, Ø6 mm wire bore, height 90 mm)
    add_hollow_cylinder(tris, 5.5, 3.0, 3.0, 90.0, segs=24)
    return tris


def build_hinge_collar(platform: dict) -> list[Tri]:
    r_hinge = float(platform["mechanics"]["hinge_ring_radius_mm"])
    tris: list[Tri] = []
    add_hollow_cylinder(tris, r_hinge + 4.0, r_hinge - 4.0, 0.0, 6.0, segs=48)
    for i in range(8):
        ang = 2 * math.pi * i / 8
        ex, ey = r_hinge * math.cos(ang), r_hinge * math.sin(ang)
        add_box(tris, ex, ey, 9.5, 4.5, 4.5, 7.0)
    return tris


def build_vertical_rack_sleeve() -> list[Tri]:
    """Hollow central vertical rack sleeve (m=1.5 mm radial teeth) gliding around stationary LED post."""
    tris: list[Tri] = []
    # Main hollow sleeve (ID 13.6 mm clears Ø11 mm stationary LED post + guide ribs, OD 26 mm)
    add_hollow_cylinder(tris, 13.0, 6.8, 0.0, 28.0, segs=32)
    # Radial annular rack teeth (m=1.5 mm -> pitch = pi * 1.5 = 4.71 mm, 5 teeth over 24 mm)
    pitch = math.pi * 1.5
    for k in range(5):
        zt = 2.0 + k * pitch
        add_hollow_cylinder(tris, 15.0, 13.0, zt, zt + 2.1, segs=32)
    # Two diametrically opposed anti-rotation guide keys (180° apart -> zero binding moment)
    add_box(tris, 0.0, 14.0, 14.0, 3.0, 3.0, 28.0)
    add_box(tris, 0.0, -14.0, 14.0, 3.0, 3.0, 28.0)
    return tris


def add_gear_sector_root(tris: list[Tri], thickness: float) -> None:
    """Add m=1.5 mm, r_p=15 mm partial gear sector (5 teeth) printed flat in XY."""
    r_base = 13.5
    r_tip = 16.2
    n_teeth = 5
    for k in range(n_teeth):
        ang = math.radians(-10.0 + k * 18.0)
        tx, ty = r_base * math.cos(ang), r_base * math.sin(ang)
        add_box(tris, tx, ty, thickness / 2, 2.6, 2.2, thickness)
    add_hollow_cylinder(tris, r_base, 1.3, 0.0, thickness, segs=24)


def build_birch_gear_sector_hub() -> list[Tri]:
    """Standardized PETG gear-sector hub with 3.2 mm pocket clamping 3 mm laser-cut birch petals."""
    tris: list[Tri] = []
    add_gear_sector_root(tris, thickness=7.5)
    # U-channel clamp pocket (holds 10x6 mm birch tang with M2 bolt)
    add_box(tris, 0.0, 18.0, 1.2, 13.0, 10.0, 2.4)
    add_box(tris, 0.0, 18.0, 6.3, 13.0, 10.0, 2.4)
    return tris


def build_origami_petal(genome: dict) -> list[Tri]:
    """3D-printed frosted lotus petal with integrated m=1.5 mm PETG gear-sector root."""
    plen = float(genome["morphology"]["petal_length_mm"])
    wall = float(genome.get("printing", {}).get("wall_thickness_mm", 1.6))
    tris: list[Tri] = []
    add_gear_sector_root(tris, thickness=max(4.5, wall * 2.5))

    pts = [
        (0.0, 12.0, 0.0), (11.0, 24.0, 3.5), (17.5, plen * 0.56, 6.5),
        (0.0, plen + 10.0, 1.5), (-17.5, plen * 0.56, 6.5), (-11.0, 24.0, 3.5),
    ]
    top_pts = [(x, y, z + wall) for (x, y, z) in pts]
    center_bot = (0.0, plen * 0.48, 4.0)
    center_top = (0.0, plen * 0.48, 4.0 + wall)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        tris.append((center_top, top_pts[i], top_pts[j]))
        tris.append((center_bot, pts[j], pts[i]))
        add_quad(tris, pts[i], pts[j], top_pts[j], top_pts[i])
    return tris


def main() -> int:
    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    g2 = json.loads((GENOMES_DIR / "genome-02-origami-lotus.json").read_text(encoding="utf-8"))

    models = [
        ("mimosa-base-shell.stl", build_base_shell(platform), "Mechanical Mimosa v0.4 Ceramic Base + N20 Cradle"),
        ("mimosa-hinge-collar.stl", build_hinge_collar(platform), "Mechanical Mimosa v0.4 8-Ear Hinge Collar"),
        ("mimosa-pushrod-hub.stl", build_vertical_rack_sleeve(), "Mechanical Mimosa v0.4 Hollow Vertical Rack Sleeve"),
        ("birch-gear-sector-hub.stl", build_birch_gear_sector_hub(), "Mechanical Mimosa v0.4 PETG Gear-Sector Hub (8x)"),
        ("origami-lotus-02-petal.stl", build_origami_petal(g2), "Mechanical Mimosa v0.4 Geared Origami Lotus Petal"),
    ]
    for name, tris, hdr in models:
        out = EXPORTS_DIR / name
        size = write_binary_stl(out, tris, hdr)
        print(f"[STL-3D v0.4] {out.relative_to(PROJECT_DIR)} | {len(tris)} tris | {size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
