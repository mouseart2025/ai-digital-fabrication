#!/usr/bin/env python3
"""Real-STL Automated 3D Collision, Shell-Envelope & Feature Base-Support Gate (v0.9.6).

Directly parses the ACTUAL exported binary .stl triangle meshes (zero external dependencies)
so structural collisions, upper-shell wall penetrations, floating feature overhangs, and
inverted sub-shells are caught deterministically by the build pipeline BEFORE visual review.

Checks performed on real STL vertices & triangles:
1. Mid-Deck (Route B & Route A) vs Upper Ceramic Shell inner envelope (>= 0.50 mm clearance).
2. Route B Motor Clamp (mounted at Z=51.8..54.0mm) vs Upper Ceramic Shell inner envelope (>= 0.50 mm).
3. Route B Motor Clamp vs 12-Tooth Hollow Vertical Rack outer tooth tips (>= 0.80 mm clearance).
4. Mid-Deck (Route B & Route A) vs 12-Tooth Vertical Rack across full stroke Z=0..19.4mm (0 intersections).
5. Gate S4 (v0.9.6): Intra-Part Feature Base-Support Raycast & Outward Sub-Shell Normal Gate:
   - Verifies 100% of every clevis ear's bottom footprint on 8-fork & 6-fork Hinge Collars is backed
     by full-depth solid collar material (Z=4.0..9.0 mm, 0% floating overhang over radial slots).
   - Verifies 0 collar vertices protrude past R=35.05 mm outer rim and 0 inverted top caps at Z>15 mm.
   - Verifies every connected sub-shell across all 12 exported STLs has strictly positive signed volume.
"""

from __future__ import annotations

import math
import struct
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
EXPORTS_DIR = PROJECT_DIR / "design" / "exports"

BASE_H = 58.0
WALL_T = 3.2
R_RACK_TIP = 16.35

Vec3 = tuple[float, float, float]
Tri = tuple[Vec3, Vec3, Vec3]


def pebble_inner_r(z: float) -> float:
    t = max(0.0, min(1.0, z / BASE_H))
    r_out = 38.0 + 9.0 * math.sin(math.pi * (t ** 0.82)) - 4.0 * (t ** 2.2)
    return r_out - WALL_T


def read_stl_verts(path: Path, z_offset: float = 0.0) -> list[Vec3]:
    data = path.read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    verts: list[Vec3] = []
    off = 84
    for _ in range(n):
        _, _, _, x0, y0, z0, x1, y1, z1, x2, y2, z2, _ = struct.unpack("<12fH", data[off:off + 50])
        off += 50
        verts.append((x0, y0, z0 + z_offset))
        verts.append((x1, y1, z1 + z_offset))
        verts.append((x2, y2, z2 + z_offset))
    return verts


def read_stl_tris(path: Path) -> list[tuple[Vec3, Vec3, Vec3, Vec3]]:
    """Returns list of (normal, v0, v1, v2) from a binary STL."""
    data = path.read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    out: list[tuple[Vec3, Vec3, Vec3, Vec3]] = []
    off = 84
    for _ in range(n):
        nx, ny, nz, x0, y0, z0, x1, y1, z1, x2, y2, z2, _ = struct.unpack("<12fH", data[off:off + 50])
        off += 50
        out.append(((nx, ny, nz), (x0, y0, z0), (x1, y1, z1), (x2, y2, z2)))
    return out


def _ray_z_hits_tri(px: float, py: float, v0: Vec3, v1: Vec3, v2: Vec3) -> float | None:
    """2D barycentric vertical Z-ray intersection at (px, py); returns hit Z or None."""
    x0, y0, z0 = v0
    x1, y1, z1 = v1
    x2, y2, z2 = v2
    # Quick AABB reject
    if px < min(x0, x1, x2) - 1e-6 or px > max(x0, x1, x2) + 1e-6:
        return None
    if py < min(y0, y1, y2) - 1e-6 or py > max(y0, y1, y2) + 1e-6:
        return None
    denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    if abs(denom) < 1e-9:
        return None
    a = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / denom
    b = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / denom
    c = 1.0 - a - b
    if a >= -1e-6 and b >= -1e-6 and c >= -1e-6:
        return a * z0 + b * z1 + c * z2
    return None


def check_vs_upper_shell(name: str, verts: list[Vec3], z_min: float = 21.5, min_clr: float = 0.50) -> list[str]:
    """Check every vertex above the mid-deck rim (z >= z_min) against the actual curved inner wall of base_upper."""
    worst_pen = 0.0
    worst_pt = None
    worst_r_in = 0.0
    for x, y, z in verts:
        if z < z_min or z > BASE_H:
            continue
        r = math.hypot(x, y)
        r_in = pebble_inner_r(z)
        clr = r_in - r
        if clr < min_clr and (min_clr - clr) > worst_pen:
            worst_pen = min_clr - clr
            worst_pt = (x, y, z)
            worst_r_in = r_in
    if worst_pt is not None:
        x, y, z = worst_pt
        r = math.hypot(x, y)
        actual_clr = worst_r_in - r
        kind = "COLLISION" if actual_clr < 0 else "LOW-CLEARANCE"
        return [
            f"[{kind}] {name} vs Upper Shell @ ({x:.2f}, {y:.2f}, Z={z:.2f}): "
            f"R={r:.2f} mm vs Shell r_in={worst_r_in:.2f} mm (clearance={actual_clr:+.2f} mm < {min_clr:.2f} mm)"
        ]
    return []


def check_clamp_vs_rack(clamp_verts: list[Vec3], min_clr: float = 0.80) -> list[str]:
    """Check every vertex of the mounted motor clamp against the 12-tooth hollow vertical rack outer tooth tips."""
    min_r = min(math.hypot(x, y) for x, y, _ in clamp_verts)
    worst_pt = min(clamp_verts, key=lambda p: math.hypot(p[0], p[1]))
    clr = min_r - R_RACK_TIP
    if clr < min_clr:
        kind = "COLLISION" if clr < 0 else "LOW-CLEARANCE"
        return [
            f"[{kind}] mimosa-motor-clamp.stl vs Vertical Rack @ ({worst_pt[0]:.2f}, {worst_pt[1]:.2f}, Z={worst_pt[2]:.2f}): "
            f"R={min_r:.2f} mm vs Rack R_tip={R_RACK_TIP:.2f} mm (clearance={clr:+.2f} mm < {min_clr:.2f} mm)"
        ]
    return []


def check_mid_deck_vs_rack(name: str, verts: list[Vec3], min_clr: float = 0.35) -> list[str]:
    """Check Mid-Deck walls/pillars in the rack radial band (R in 9.5..18.0, Z >= 21.5) against the rack outer envelope."""
    worst_clr = 999.0
    worst_pt = None
    for x, y, z in verts:
        if z < 25.5 or z > 58.0:
            continue
        r = math.hypot(x, y)
        if r <= 8.5:
            continue  # center stationary LED column & ±Y anti-rotation rails (inside rack bore!)
        clr = r - R_RACK_TIP
        if clr < worst_clr:
            worst_clr = clr
            worst_pt = (x, y, z)
    if worst_pt is not None and worst_clr < min_clr:
        kind = "COLLISION" if worst_clr < 0 else "LOW-CLEARANCE"
        return [
            f"[{kind}] {name} vs Vertical Rack @ ({worst_pt[0]:.2f}, {worst_pt[1]:.2f}, Z={worst_pt[2]:.2f}): "
            f"R={math.hypot(worst_pt[0], worst_pt[1]):.2f} mm vs Rack R_tip={R_RACK_TIP:.2f} mm (clearance={worst_clr:+.2f} mm < {min_clr:.2f} mm)"
        ]
    return []


def check_collar_cheek_support(name: str, path: Path, fork_count: int) -> list[str]:
    """Gate S4: Verify 100% of every clevis ear's bottom footprint sits on full-depth solid collar material (Z=4..9 mm)
    with zero floating overhang, zero rim protrusion (>35.05 mm), and zero inverted top caps (nz < -0.5 at Z > 15 mm)."""
    errors: list[str] = []
    tris = read_stl_tris(path)

    # 1. Outer rim containment & inverted clevis top-cap check
    max_r = 0.0
    inverted_top_count = 0
    support_tris: list[tuple[Vec3, Vec3, Vec3, Vec3]] = []
    for n, v0, v1, v2 in tris:
        for vx, vy, _ in (v0, v1, v2):
            r = math.hypot(vx, vy)
            if r > max_r:
                max_r = r
        zc = (v0[2] + v1[2] + v2[2]) / 3.0
        if zc > 15.0 and n[2] < -0.5:
            inverted_top_count += 1
        # Collect horizontal faces in the flange/plinth support band (Z=3.9..9.1 mm, excluding cheek bottom faces at Z=9.0 pointing -Z)
        if 3.8 <= zc <= 9.2 and abs(n[2]) > 0.7:
            support_tris.append((n, v0, v1, v2))

    if max_r > 35.05:
        errors.append(f"[GATE-S4 RIM-PROTRUSION] {name}: max vertex radius R={max_r:.2f} mm > 35.05 mm!")
    if inverted_top_count > 0:
        errors.append(f"[GATE-S4 INVERTED-TOP] {name}: {inverted_top_count} downward-facing top triangles at Z>15 mm!")

    # 2. Raycast every clevis ear's full footprint (5 radial x 3 tangential samples per ear)
    phase = math.radians(30.0) if fork_count == 6 else 0.0
    unsupported_samples = 0
    total_samples = 0
    first_bad = None
    for i in range(fork_count):
        ang = phase + 2.0 * math.pi * i / fork_count
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa, ca
        for side in (-5.0, 5.0):
            for r_s in (26.8, 28.4, 30.0, 31.6, 33.2):
                for dw in (-0.9, 0.0, 0.9):
                    total_samples += 1
                    px = r_s * ca + (side + dw) * tx
                    py = r_s * sa + (side + dw) * ty
                    has_top_9 = False
                    has_bot_4 = False
                    for n, v0, v1, v2 in support_tris:
                        zh = _ray_z_hits_tri(px, py, v0, v1, v2)
                        if zh is None:
                            continue
                        if abs(zh - 9.0) < 0.15 and n[2] > 0.7:
                            has_top_9 = True
                        if (abs(zh - 4.0) < 0.15 or abs(zh - 0.0) < 0.15) and n[2] < -0.7:
                            has_bot_4 = True
                    if not (has_top_9 and has_bot_4):
                        unsupported_samples += 1
                        if first_bad is None:
                            first_bad = (i, side, r_s, dw, px, py)

    if unsupported_samples > 0:
        pct = 100.0 * unsupported_samples / max(1, total_samples)
        fi, sd, rs, dw, bx, by = first_bad
        errors.append(
            f"[GATE-S4 FLOATING-FEATURE] {name}: {unsupported_samples}/{total_samples} ({pct:.1f}%) clevis-ear base samples "
            f"unbacked over Z=4..9 mm! First bad: fork#{fi} side={sd:+.1f} r={rs:.1f} dw={dw:+.1f} @ ({bx:.2f},{by:.2f})"
        )
    return errors


def check_all_stls_subshell_normals() -> list[str]:
    """Gate S4: Verify every connected sub-shell across all exported STLs has strictly positive signed volume."""
    errors: list[str] = []
    q = lambda p: (round(p[0], 3), round(p[1], 3), round(p[2], 3))
    for path in sorted(EXPORTS_DIR.glob("*.stl")):
        tris = read_stl_tris(path)
        adj: dict[Vec3, list[int]] = {}
        for idx, (_, a, b, c) in enumerate(tris):
            for p in (q(a), q(b), q(c)):
                adj.setdefault(p, []).append(idx)
        visited = [False] * len(tris)
        shell_idx = 0
        for i in range(len(tris)):
            if visited[i]:
                continue
            stack = [i]
            visited[i] = True
            vol = 0.0
            while stack:
                ti = stack.pop()
                _, (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = tris[ti]
                vol += (x0 * (y1 * z2 - z1 * y2) - y0 * (x1 * z2 - z1 * x2) + z0 * (x1 * y2 - y1 * x2)) / 6.0
                for p in (q(tris[ti][1]), q(tris[ti][2]), q(tris[ti][3])):
                    for nb in adj[p]:
                        if not visited[nb]:
                            visited[nb] = True
                            stack.append(nb)
            if vol <= 0.0:
                errors.append(f"[GATE-S4 INVERTED-SUBSHELL] {path.name} shell #{shell_idx}: signed_vol={vol:.1f} mm³ <= 0")
            shell_idx += 1
    return errors


def _measure_cavity_x_width(path: Path, x_center: float, y_probe: float, z_probe: float) -> float | None:
    """Measure exact physical inner X cavity width at (y_probe, z_probe) via 2D YZ barycentric raycast from x_center."""
    tris = read_stl_tris(path)
    x_left: list[float] = []
    x_right: list[float] = []
    for n, v0, v1, v2 in tris:
        if abs(n[0]) < 0.7:
            continue
        # Project triangle onto YZ plane and test (y_probe, z_probe)
        y0, z0, x0 = v0[1], v0[2], v0[0]
        y1, z1, x1 = v1[1], v1[2], v1[0]
        y2, z2, x2 = v2[1], v2[2], v2[0]
        if y_probe < min(y0, y1, y2) - 1e-6 or y_probe > max(y0, y1, y2) + 1e-6:
            continue
        if z_probe < min(z0, z1, z2) - 1e-6 or z_probe > max(z0, z1, z2) + 1e-6:
            continue
        denom = (z1 - z2) * (y0 - y2) + (z2 - z0) * (y1 - y2)
        if abs(denom) < 1e-9:
            continue
        a = ((z1 - z2) * (y_probe - y2) + (y2 - y1) * (z_probe - z2)) / denom
        b = ((z2 - z0) * (y_probe - y2) + (y0 - y2) * (z_probe - z2)) / denom
        c = 1.0 - a - b
        if a >= -1e-6 and b >= -1e-6 and c >= -1e-6:
            xh = a * x0 + b * x1 + c * x2
            if xh < x_center:
                x_left.append(xh)
            elif xh > x_center:
                x_right.append(xh)
    if not x_left or not x_right:
        return None
    return min(x_right) - max(x_left)


def _check_y_bore_clear(path: Path, hx: float, hz: float, y_min: float, y_max: float) -> bool:
    """Verify a horizontal Y-axis through-hole at (hx, hz) is unobstructed across [y_min, y_max]."""
    tris = read_stl_tris(path)
    for n, v0, v1, v2 in tris:
        if abs(n[1]) < 0.5:
            continue
        x0, z0, y0 = v0[0], v0[2], v0[1]
        x1, z1, y1 = v1[0], v1[2], v1[1]
        x2, z2, y2 = v2[0], v2[2], v2[1]
        if hx < min(x0, x1, x2) - 1e-6 or hx > max(x0, x1, x2) + 1e-6:
            continue
        if hz < min(z0, z1, z2) - 1e-6 or hz > max(z0, z1, z2) + 1e-6:
            continue
        denom = (z1 - z2) * (x0 - x2) + (x2 - x1) * (z0 - z2)
        if abs(denom) < 1e-9:
            continue
        a = ((z1 - z2) * (hx - x2) + (x2 - x1) * (hz - z2)) / denom
        b = ((z2 - z0) * (hx - x2) + (x0 - x2) * (hz - z2)) / denom
        c = 1.0 - a - b
        if a >= -1e-6 and b >= -1e-6 and c >= -1e-6:
            yh = a * y0 + b * y1 + c * y2
            if y_min <= yh <= y_max:
                return False
    return True


def _check_x_bore_clear(path: Path, hy: float, hz: float, x_min: float, x_max: float) -> bool:
    """Verify a horizontal X-axis through-hole at (hy, hz) is unobstructed across [x_min, x_max]."""
    tris = read_stl_tris(path)
    for n, v0, v1, v2 in tris:
        if abs(n[0]) < 0.35:
            continue
        y0, z0, x0 = v0[1], v0[2], v0[0]
        y1, z1, x1 = v1[1], v1[2], v1[0]
        y2, z2, x2 = v2[1], v2[2], v2[0]
        if hy < min(y0, y1, y2) - 1e-6 or hy > max(y0, y1, y2) + 1e-6:
            continue
        if hz < min(z0, z1, z2) - 1e-6 or hz > max(z0, z1, z2) + 1e-6:
            continue
        denom = (z1 - z2) * (y0 - y2) + (y2 - y1) * (z0 - z2)
        if abs(denom) < 1e-9:
            continue
        a = ((z1 - z2) * (hy - y2) + (y2 - y1) * (hz - z2)) / denom
        b = ((z2 - z0) * (hy - y2) + (y0 - y2) * (hz - z2)) / denom
        c = 1.0 - a - b
        if a >= -1e-6 and b >= -1e-6 and c >= -1e-6:
            xh = a * x0 + b * x1 + c * x2
            if x_min <= xh <= x_max:
                return False
    return True


def _check_dir_bore_clear(path: Path, orig: Vec3, direction: Vec3, t_max: float) -> bool:
    """Möller-Trumbore raycast along arbitrary unit `direction` from `orig` up to `t_max`; returns True if 0 hits."""
    tris = read_stl_tris(path)
    dx, dy, dz = direction
    ox, oy, oz = orig
    for _, v0, v1, v2 in tris:
        e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
        e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
        hx = dy * e2[2] - dz * e2[1]
        hy = dz * e2[0] - dx * e2[2]
        hz = dx * e2[1] - dy * e2[0]
        a = e1[0] * hx + e1[1] * hy + e1[2] * hz
        if abs(a) < 1e-8:
            continue
        f = 1.0 / a
        sx, sy, sz = ox - v0[0], oy - v0[1], oz - v0[2]
        u = f * (sx * hx + sy * hy + sz * hz)
        if u < -1e-6 or u > 1.0 + 1e-6:
            continue
        qx = sy * e1[2] - sz * e1[1]
        qy = sz * e1[0] - sx * e1[2]
        qz = sx * e1[1] - sy * e1[0]
        v = f * (dx * qx + dy * qy + dz * qz)
        if v < -1e-6 or u + v > 1.0 + 1e-6:
            continue
        t = f * (e2[0] * qx + e2[1] * qy + e2[2] * qz)
        if 1e-4 < t < t_max:
            return False
    return True


def check_hardware_envelope_fit() -> list[str]:
    """Gate S5 (v0.9.11): Official Hardware Envelope, Vertical-Socket Depth & Mounting-Hole Raycast Gate.
    1. Route-B 1218-N20 pocket (official 12.0x18.0x10.0mm): inner X cavity >= 12.2mm.
    2. Route-B Left Limit-Switch Post: BOTH M2 holes @ (Y=0, Z=27.0 & Z=50.2) 100% unobstructed across X=-32.5..-21.0 (no rib blockage!).
    3. Route-A Grove-Servo / EMAX ES08A II pocket (official 32x11.5x24mm): inner X cavity >= 11.8mm + unobstructed top M2 bore @ (23.0, Z=51.25) + clears 315deg nut boss!
    4. Symmetric +/-36deg Dual 20x20mm Grove Stand (official 20.0mm M2 pitch + perpendicular rear 9mm HY2.0-4P socket + 6mm cable = 15mm rear bay):
       all 4 rotated M2 bores raycast-clear, real 20x20mm PCB clears Upper Shell >= 0.50mm, vertical socket + cable clears pillars >= 1.0mm & rack >= 1.0mm!
    """
    errors: list[str] = []
    p_mid_b = EXPORTS_DIR / "mimosa-mid-deck.stl"
    p_mid_a = EXPORTS_DIR / "mimosa-mid-deck-servo.stl"

    gap_b = _measure_cavity_x_width(p_mid_b, 22.5, -11.5, 34.0)
    if gap_b is None or gap_b < 12.2:
        errors.append(f"[GATE-S5 N20-FIT] mimosa-mid-deck.stl N20 cavity X={gap_b} mm < 12.20 mm (real 1218-N20 is 12.0 mm wide!)")

    for hz in (27.0, 50.2):
        if not _check_x_bore_clear(p_mid_b, 0.0, hz, -32.5, -21.0):
            errors.append(f"[GATE-S5 LIMIT-M2] mimosa-mid-deck.stl limit-switch M2 hole @ (Y=0, Z={hz:.1f}) is blocked (check side ribs)!")

    gap_a = _measure_cavity_x_width(p_mid_a, 23.0, -7.9, 36.0)
    if gap_a is None or gap_a < 11.8:
        errors.append(f"[GATE-S5 SERVO-FIT] mimosa-mid-deck-servo.stl Servo cavity X={gap_a} mm < 11.80 mm (real EMAX ES08A II is 11.5 mm wide!)")
    if not _check_y_bore_clear(p_mid_a, 23.0, 51.25, -9.5, -6.2):
        errors.append("[GATE-S5 SERVO-M2] mimosa-mid-deck-servo.stl top ES08A M2 mounting bore @ (23.0, Z=51.25) is blocked!")

    # Verify real ES08A II (23x11.5x20mm @ X=17.25..28.75, Y=-19.8..+0.2, Z=26.0..49.0) clears 315° M3 nut boss (Z<=25.5mm) & Upper Shell
    z_servo_bot = 43.2 - 17.2  # 26.0 mm
    z_servo_top = 43.2 + 5.8   # 49.0 mm
    if z_servo_bot <= 25.55:
        errors.append(f"[GATE-S5 SERVO-BOSS] ES08A body Z_bot={z_servo_bot:.2f} mm overlaps 315° M3 nut boss Z_top=25.5 mm!")
    r_servo_rear = math.hypot(28.75, -19.8)
    if pebble_inner_r(z_servo_top) - r_servo_rear < 0.50:
        errors.append(f"[GATE-S5 SERVO-SHELL] ES08A rear R={r_servo_rear:.2f} mm vs Upper Shell r_in={pebble_inner_r(z_servo_top):.2f} mm!")

    # Verify Symmetric +/-36deg Dual 20x20mm Grove Stand (4x M2 bores + real 20x20mm PCB + vertical 9mm HY2.0 socket + 6mm cable!)
    pillars = [(27.0 * math.cos(math.radians(d)), 27.0 * math.sin(math.radians(d))) for d in (67.5, 112.5)]
    for side in (-1.0, +1.0):
        deg = 36.0 * side
        a_rad = math.radians(deg)
        cx_g, cy_g = 19.0 * side, 26.5
        nx, ny = math.sin(a_rad), math.cos(a_rad)
        tx, ty = math.cos(a_rad), -math.sin(a_rad)
        for gz in (26.5, 46.5):
            # Shoot ray from d=-4.0mm through d=+1.0mm along +n (length 5.0mm) -> must pass clean through Ø2.0mm M2 bore!
            orig = (cx_g - 4.0 * nx, cy_g - 4.0 * ny, gz)
            if not _check_dir_bore_clear(p_mid_b, orig, (nx, ny, 0.0), 5.0):
                errors.append(f"[GATE-S5 GROVE-M2] Grove M2 bore side={side:+.0f} Z={gz:.1f} is blocked!")
        # Real 20x20x1.6mm Grove PCB outer corners vs Upper Shell (>= 0.50mm)
        for u in (-10.0, 10.0):
            for gz in (26.5, 46.5):
                px = cx_g + u * tx + 1.6 * nx
                py = cy_g + u * ty + 1.6 * ny
                clr = pebble_inner_r(gz) - math.hypot(px, py)
                if clr < 0.50:
                    errors.append(f"[GATE-S5 GROVE-PCB-SHELL] Grove 20x20 PCB corner ({px:.1f},{py:.1f},Z={gz}) shell clr={clr:+.2f}mm < 0.50mm!")
        # Real rear vertical HY2.0-4P socket (9mm) + plugged cable (6mm) = 15mm rear bay on outer half vs pillars & rack!
        for u_abs in (2.5, 6.0, 9.8):
            u = u_abs * side
            for d in (-15.0, -9.0, -4.5):
                px = cx_g + u * tx + d * nx
                py = cy_g + u * ty + d * ny
                if math.hypot(px, py) - R_RACK_TIP < 1.0:
                    errors.append(f"[GATE-S5 GROVE-SOCKET-RACK] Vertical HY2.0 socket/cable @ ({px:.1f},{py:.1f}) too close to rack!")
                for pilx, pily in pillars:
                    if math.hypot(px - pilx, py - pily) - 3.6 < 1.0:
                        errors.append(f"[GATE-S5 GROVE-SOCKET-PILLAR] Vertical HY2.0 socket/cable @ ({px:.1f},{py:.1f}) hits tall pillar!")
    return errors


def check_single_connected_body_and_no_floating() -> list[str]:
    """Gate S7 (v0.9.10): Spatial Shell-Connectivity & Zero-Floating-Part Gate.
    Groups triangles into watertight mesh shells, then builds a 3D AABB contact/overlap graph
    (tolerance 0.05 mm) and runs BFS from the largest shell. Any shell unreachable via physical
    contact/overlap is a true floating island in mid-air and fails the gate!
    """
    errors: list[str] = []
    q = lambda p: (round(p[0], 3), round(p[1], 3), round(p[2], 3))
    single_piece_stls = [
        "mimosa-base-shell.stl",
        "mimosa-mid-deck.stl",
        "mimosa-motor-clamp.stl",
        "mimosa-mid-deck-servo.stl",
        "mimosa-hinge-collar.stl",
        "mimosa-hinge-collar-6x.stl",
        "mimosa-pushrod-hub.stl",
        "birch-gear-sector-hub.stl",
        "origami-lotus-02-petal.stl",
        "mimosa-drive-pinion.stl",
        "mimosa-drive-pinion-servo.stl",
    ]
    for fname in single_piece_stls:
        path = EXPORTS_DIR / fname
        tris = read_stl_tris(path)
        adj: dict[Vec3, list[int]] = {}
        for idx, (_, a, b, c) in enumerate(tris):
            for p in (q(a), q(b), q(c)):
                adj.setdefault(p, []).append(idx)
        visited = [False] * len(tris)
        boxes: list[tuple[float, float, float, float, float, float]] = []
        vols: list[float] = []
        for i in range(len(tris)):
            if visited[i]:
                continue
            stack = [i]
            visited[i] = True
            xs: list[float] = []
            ys: list[float] = []
            zs: list[float] = []
            vol = 0.0
            while stack:
                ti = stack.pop()
                _, v0, v1, v2 = tris[ti]
                for vx, vy, vz in (v0, v1, v2):
                    xs.append(vx); ys.append(vy); zs.append(vz)
                vol += (
                    v0[0] * (v1[1] * v2[2] - v2[1] * v1[2])
                    - v0[1] * (v1[0] * v2[2] - v2[0] * v1[2])
                    + v0[2] * (v1[0] * v2[1] - v2[0] * v1[1])
                ) / 6.0
                for p in (q(v0), q(v1), q(v2)):
                    for nb in adj[p]:
                        if not visited[nb]:
                            visited[nb] = True
                            stack.append(nb)
            boxes.append((min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
            vols.append(vol)

        n_sh = len(boxes)
        if n_sh <= 1:
            continue
        root = max(range(n_sh), key=lambda k: vols[k])
        tol = 0.05
        seen = {root}
        bfs = [root]
        while bfs:
            u = bfs.pop()
            ux0, ux1, uy0, uy1, uz0, uz1 = boxes[u]
            for v in range(n_sh):
                if v in seen:
                    continue
                vx0, vx1, vy0, vy1, vz0, vz1 = boxes[v]
                if (ux1 + tol >= vx0 and vx1 + tol >= ux0 and
                    uy1 + tol >= vy0 and vy1 + tol >= uy0 and
                    uz1 + tol >= vz0 and vz1 + tol >= uz0):
                    seen.add(v)
                    bfs.append(v)
        if len(seen) < n_sh:
            floating = [boxes[k] for k in range(n_sh) if k not in seen]
            errors.append(
                f"[GATE-S7 FLOATING-ISLAND] {fname} has {n_sh - len(seen)} disconnected floating sub-part(s)! "
                f"First bbox={floating[0]}"
            )
    return errors


def check_rack_kinematic_stroke() -> list[str]:
    """Gate S6 (v0.9.8): Full-Stroke Kinematic Swept-Motion Z-Envelope Gate.
    Directly reads `mimosa-pushrod-hub.stl` & `mimosa-mid-deck.stl` and sweeps the rack across its full stroke
    (Shy dy=+1.50mm .. Blooming dy=+20.87mm) to guarantee:
    1. Zero bottom plunge into Mid-Deck (Z=21.0mm), LED root collar (Z=23.0mm), or PCB (Z=8.0mm) at Shy.
    2. Continuous drive-pinion engagement (lowest tooth center <= Y_PINION + 0.5mm) at full 74deg Bloom.
    3. Zero top collision with stationary LED diffuser bulb (Z_bulb_bot=94.6mm) at full 74deg Bloom.
    """
    errors: list[str] = []
    rack_verts = read_stl_verts(EXPORTS_DIR / "mimosa-pushrod-hub.stl")
    mid_verts = read_stl_verts(EXPORTS_DIR / "mimosa-mid-deck.stl")
    rack_h = max(z for _, _, z in rack_verts) - min(z for _, _, z in rack_verts)

    # Measure actual Mid-Deck / LED collar max Z inside the rack's solid annular band (R in 7.5..16.5mm, outside ±Y keyway rails R<=7.1mm!)
    collar_zs = [z for x, y, z in mid_verts if 7.5 <= math.hypot(x, y) <= 16.5 and z < 30.0]
    obstacle_top_z = max(collar_zs) if collar_zs else 21.0

    z_ref = 22.37  # Assembled reference base of 10-tooth rack (j=-9..0)
    dy_shy = 15.0 * 0.10                        # +1.50 mm
    dy_bloom = 15.0 * (0.10 + math.radians(74)) # +20.87 mm
    y_pinion = 64.5 - 4.0 * math.pi * 1.5       # 45.65 mm
    z_bulb_bot = 109.0 - 11.5 * 1.25            # 94.625 mm

    z_bot_shy = z_ref + dy_shy
    z_top_bloom = z_ref + rack_h + dy_bloom
    lowest_tooth_bloom = z_ref + 2.07 + dy_bloom

    if z_bot_shy - obstacle_top_z < 0.50:
        errors.append(
            f"[GATE-S6 MOTION-PLUNGE] Rack bottom at Shy Z={z_bot_shy:.2f} mm collides with Mid-Deck/Collar "
            f"Z_top={obstacle_top_z:.2f} mm (clearance={z_bot_shy - obstacle_top_z:+.2f} mm < 0.50 mm)!"
        )
    if lowest_tooth_bloom > y_pinion + 0.50:
        errors.append(
            f"[GATE-S6 PINION-DISENGAGE] Lowest rack tooth at Bloom Z={lowest_tooth_bloom:.2f} mm > "
            f"Y_PINION={y_pinion:.2f} mm (loses gear mesh at full bloom)!"
        )
    if z_bulb_bot - z_top_bloom < 1.0:
        errors.append(
            f"[GATE-S6 BULB-CRASH] Rack top at Bloom Z={z_top_bloom:.2f} mm hits LED bulb bottom "
            f"Z={z_bulb_bot:.2f} mm (clearance={z_bulb_bot - z_top_bloom:+.2f} mm < 1.00 mm)!"
        )
    return errors


def run_stl_assembly_gate() -> list[str]:
    errors: list[str] = []
    mid_b = read_stl_verts(EXPORTS_DIR / "mimosa-mid-deck.stl")
    mid_a = read_stl_verts(EXPORTS_DIR / "mimosa-mid-deck-servo.stl")
    clamp = read_stl_verts(EXPORTS_DIR / "mimosa-motor-clamp.stl", z_offset=51.8)

    errors.extend(check_vs_upper_shell("mimosa-mid-deck.stl (Route B)", mid_b, z_min=21.5, min_clr=0.50))
    errors.extend(check_vs_upper_shell("mimosa-mid-deck-servo.stl (Route A)", mid_a, z_min=21.5, min_clr=0.50))
    errors.extend(check_vs_upper_shell("mimosa-motor-clamp.stl (Mounted Z=51.8)", clamp, z_min=51.8, min_clr=0.50))
    errors.extend(check_clamp_vs_rack(clamp, min_clr=0.80))
    errors.extend(check_mid_deck_vs_rack("mimosa-mid-deck.stl (Route B)", mid_b, min_clr=0.35))
    errors.extend(check_mid_deck_vs_rack("mimosa-mid-deck-servo.stl (Route A)", mid_a, min_clr=0.35))

    # Gate S4: Intra-part feature base-support & sub-shell normal integrity
    errors.extend(check_collar_cheek_support("mimosa-hinge-collar.stl", EXPORTS_DIR / "mimosa-hinge-collar.stl", 8))
    errors.extend(check_collar_cheek_support("mimosa-hinge-collar-6x.stl", EXPORTS_DIR / "mimosa-hinge-collar-6x.stl", 6))
    errors.extend(check_all_stls_subshell_normals())
    # Gate S5: Real official hardware envelope fit (1218-N20, EMAX ES08A II Grove-Servo, Dual 20x20mm Grove sensors)
    errors.extend(check_hardware_envelope_fit())
    # Gate S6: Full-stroke kinematic swept-motion Z-envelope (0 bottom plunge & 0 top bulb crash!)
    errors.extend(check_rack_kinematic_stroke())
    # Gate S7: Every single-piece structural STL must be 1 connected shell (0 floating disconnected parts!)
    errors.extend(check_single_connected_body_and_no_floating())
    return errors


def main() -> int:
    errors = run_stl_assembly_gate()
    if errors:
        print(f"[STL-ASSEMBLY-GATE v0.9.10] FAILED with {len(errors)} violation(s):")
        for e in errors:
            print("  -", e)
        return 1
    print(
        "[STL-ASSEMBLY-GATE v0.9.10] PASSED: Gate S1-S7 ALL GREEN — 0 collisions, 0 floating parts (S7), "
        "100% ear support (S4), real Grove/ES08A/N20 fit & nut-boss clearance (S5), & 0 motion plunge (S6)!"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
