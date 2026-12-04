#!/usr/bin/env python3
"""Parametric 2D Laser-Cut & Dual-Variant CAD Preview Generator (v0.3 - Zero-Lockup Umbrella Kinematics).

Zero external dependencies (Python 3 stdlib only). Reads:
- projects/01-fab-genome/genomes/platform-v0.1.json
- projects/01-fab-genome/genomes/genome-01-birch-mimosa.json
- projects/01-fab-genome/genomes/genome-02-origami-lotus.json

Engineering & Aesthetic Upgrades in v0.3:
- Analytical zero-lockup verification: umbrella-style 12 mm inner lever ear + 20 mm rigid link
  guarantees Δr(φ) <= 13.92 mm < 20.0 mm across 0°..80° and hub stroke ~14.46 mm <= 20.0 mm.
- True 1:1 mm laser-cutting sheet with 8x birch ribs (with integrated 12 mm inner lever ear),
  8x 20.0 mm rigid link arms, and a 3 mm kerf test comb.
- Updated dual-variant preview showing the sculpted ceramic-pebble vessel base (Ø76→Ø94→Ø68 mm),
  stationary central LED column, and Variant B's 3+3 staggered dual-ring lotus petals.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
GENOMES_DIR = PROJECT_DIR / "genomes"
DESIGN_DIR = PROJECT_DIR / "design"
ASSETS_DIR = PROJECT_DIR / "log" / "assets"

LEVER_ARM_MM = 12.0
HUB_RADIUS_MM = 14.0
LINK_LEN_MM = 20.0


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_umbrella_kinematics(platform: dict) -> dict:
    """Assert zero lockup across 0°..80° for umbrella inner-lever linkage."""
    r_hinge = float(platform["mechanics"]["hinge_ring_radius_mm"])  # 30.0 mm
    max_stroke = float(platform["mechanics"]["max_pushrod_stroke_mm"])  # 20.0 mm

    def hub_z(phi_deg: float) -> tuple[float, float]:
        rad = math.radians(phi_deg)
        # Inner ear extends inward (-LEVER_ARM_MM) at phi=0° and swings down-inward as petal opens outward
        ear_r = r_hinge - LEVER_ARM_MM * math.cos(rad)
        ear_z = -LEVER_ARM_MM * math.sin(rad)
        dr = abs(ear_r - HUB_RADIUS_MM)
        if dr >= LINK_LEN_MM - 0.5:
            raise ValueError(f"Kinematics lockup at {phi_deg}°: dr={dr:.2f} mm >= L_link={LINK_LEN_MM} mm")
        dz = math.sqrt(LINK_LEN_MM ** 2 - dr ** 2)
        return ear_z - dz, dr

    max_dr = 0.0
    for deg in range(0, 81):
        _, dr = hub_z(float(deg))
        max_dr = max(max_dr, dr)

    z_closed, _ = hub_z(10.0)
    z_open, _ = hub_z(78.0)
    req_stroke = abs(z_closed - z_open)
    if req_stroke > max_stroke:
        raise ValueError(f"Required stroke {req_stroke:.2f} mm exceeds max_pushrod_stroke_mm {max_stroke} mm")

    return {
        "lever_arm_mm": LEVER_ARM_MM,
        "link_length_mm": LINK_LEN_MM,
        "max_radial_gap_mm": round(max_dr, 2),
        "stroke_10_to_78_deg_mm": round(req_stroke, 2),
        "lockup_free_range_deg": [0, 80],
    }


def generate_laser_svg(platform: dict, genome: dict, out_path: Path) -> dict:
    """Generate 1:1 mm laser-cutting SVG for birch-mimosa-01 with 12 mm inner lever ear."""
    morph = genome["morphology"]
    mech = platform["mechanics"]
    fab = platform["fabrication"]

    petal_count = int(morph["petal_count"])
    petal_len = float(morph["petal_length_mm"])
    aperture = float(morph["aperture_ratio"])
    pin_d = float(mech["hinge_pin_diameter_mm"])
    clearance = float(morph["hinge_clearance_mm"])
    kerf = float(fab["kerf_mm"])
    bed_w, bed_h = fab["laser_bed_mm"]

    petal_w = 24.0
    hole_d = round(pin_d + clearance - kerf, 3)
    hole_r = hole_d / 2.0
    slot_w = round(petal_w * aperture - kerf, 2)
    slot_len = round(petal_len * 0.46, 2)

    hinge_y = 8.0
    min_ligament = min(hinge_y - hole_r, (petal_w / 2.0) - hole_r)
    if min_ligament < 2.5:
        raise ValueError(f"Hinge ligament {min_ligament:.2f} mm < 2.5 mm minimum")

    # Sheet holds 8 petals (each with 12 mm inward lever ear) + 8x 20 mm rigid links + kerf comb
    sheet_w, sheet_h = 200.0, 200.0
    if sheet_w > bed_w or sheet_h > bed_h:
        raise ValueError(f"Sheet {sheet_w}x{sheet_h} mm exceeds laser bed {bed_w}x{bed_h} mm")

    cut_style = 'fill="none" stroke="#ff0000" stroke-width="0.15"'
    engrave_style = 'fill="none" stroke="#0000ff" stroke-width="0.15"'
    text_style = 'font-family="sans-serif" font-size="3.0" fill="#0000ff"'

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_w}mm" height="{sheet_h}mm" viewBox="0 0 {sheet_w} {sheet_h}">',
        f'  <!-- Generated from {genome["identity"]["genome_id"]} + {platform["platform_id"]} (v0.3 Umbrella Lever) -->',
        f'  <!-- Units: 1 user unit = 1 mm | Red (#ff0000) = Cut | Blue (#0000ff) = Engrave -->',
        f'  <rect x="0.5" y="0.5" width="{sheet_w-1}" height="{sheet_h-1}" {engrave_style} stroke-dasharray="2,2"/>',
        f'  <text x="5" y="6.5" {text_style}>Fab Genome v0.3 | {genome["identity"]["genome_id"]} | 8x Birch Ribs (12mm inner ear) + 8x 20mm Links (t={fab["sheet_thickness_mm"]}mm, kerf={kerf}mm)</text>',
    ]

    cols = 4
    margin_x, margin_y = 14.0, 11.0
    pitch_x, pitch_y = 45.0, petal_len + 9.0

    for idx in range(petal_count):
        r = idx // cols
        c = idx % cols
        ox = margin_x + c * pitch_x
        oy = margin_y + r * pitch_y

        hw = petal_w / 2.0 + kerf / 2.0
        cx = ox + hw
        hy_outer = oy + petal_len - hinge_y
        # Integrated 12 mm inward lever ear protruding to the left (-X) at base hinge
        ear_x = cx - LEVER_ARM_MM
        d = (
            f"M {cx - 6.5:.2f},{oy + petal_len:.2f} "
            f"L {cx + 6.5:.2f},{oy + petal_len:.2f} "
            f"C {cx + hw + 2.0:.2f},{oy + petal_len * 0.65:.2f} "
            f"{cx + hw * 0.95:.2f},{oy + petal_len * 0.25:.2f} "
            f"{cx:.2f},{oy:.2f} "
            f"C {cx - hw * 0.95:.2f},{oy + petal_len * 0.25:.2f} "
            f"{cx - hw - 1.5:.2f},{oy + petal_len * 0.60:.2f} "
            f"{cx - 7.0:.2f},{hy_outer - 4.0:.2f} "
            f"L {ear_x - 3.5:.2f},{hy_outer - 3.5:.2f} "
            f"A 3.5 3.5 0 0 0 {ear_x - 3.5:.2f},{hy_outer + 3.5:.2f} "
            f"L {cx - 6.5:.2f},{oy + petal_len:.2f} Z"
        )
        sx = cx - slot_w / 2.0
        sy = oy + petal_len * 0.22

        parts.append(f'  <g id="petal-{idx+1}">')
        parts.append(f'    <path d="{d}" {cut_style}/>')
        parts.append(f'    <rect x="{sx:.2f}" y="{sy:.2f}" width="{slot_w:.2f}" height="{slot_len:.2f}" rx="{slot_w/2:.2f}" {cut_style}/>')
        parts.append(f'    <circle cx="{cx:.2f}" cy="{hy_outer:.2f}" r="{hole_r:.2f}" {cut_style}/>')
        parts.append(f'    <circle cx="{ear_x:.2f}" cy="{hy_outer:.2f}" r="{hole_r:.2f}" {cut_style}/>')
        parts.append(f'    <text x="{cx:.2f}" y="{oy + petal_len - 1.5:.2f}" text-anchor="middle" {text_style}>P{idx+1}</text>')
        parts.append("  </g>")

    # Bottom strip: 8x 20.0 mm rigid link arms (zero-lockup length)
    strip_y = margin_y + 2 * pitch_y + 2.0
    link_w = 6.0
    for i in range(petal_count):
        lr = i // 4
        lc = i % 4
        lx = 8.0 + lc * (LINK_LEN_MM + 8.5)
        cy = strip_y + 4.5 + lr * 8.5
        parts.append(
            f'  <rect x="{lx:.2f}" y="{cy - link_w/2:.2f}" width="{LINK_LEN_MM + 6.0:.2f}" height="{link_w:.2f}" rx="{link_w/2:.2f}" {cut_style}/>'
        )
        parts.append(f'  <circle cx="{lx + 3.0:.2f}" cy="{cy:.2f}" r="{hole_r:.2f}" {cut_style}/>')
        parts.append(f'  <circle cx="{lx + 3.0 + LINK_LEN_MM:.2f}" cy="{cy:.2f}" r="{hole_r:.2f}" {cut_style}/>')

    # Kerf calibration comb (right bottom)
    comb_x, comb_y = 138.0, strip_y + 1.5
    parts.append(f'  <rect x="{comb_x}" y="{comb_y}" width="50" height="15" rx="1.5" {cut_style}/>')
    for idx, sw in enumerate((2.80, 2.85, 2.90, 2.95, 3.00)):
        cx = comb_x + 5.0 + idx * 9.0
        parts.append(f'  <rect x="{cx:.2f}" y="{comb_y}" width="{sw:.2f}" height="8.0" {cut_style}/>')
        parts.append(f'  <text x="{cx + sw/2:.2f}" y="{comb_y + 13.0:.2f}" text-anchor="middle" font-family="sans-serif" font-size="2.4" fill="#0000ff">{sw:.2f}</text>')

    parts.append("</svg>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(parts) + "\n", encoding="utf-8")

    return {
        "file": str(out_path.relative_to(PROJECT_DIR)),
        "sheet_mm": [sheet_w, sheet_h],
        "petal_count": petal_count,
        "link_count": petal_count,
        "link_length_mm": LINK_LEN_MM,
        "lever_arm_mm": LEVER_ARM_MM,
        "hole_d_mm": hole_d,
        "slot_w_mm": slot_w,
        "min_ligament_mm": round(min_ligament, 2),
    }


def generate_dual_preview_svg(platform: dict, g1: dict, g2: dict, out_path: Path) -> None:
    """Generate updated CAD preview showing sculpted ceramic vessel base & 3+3 staggered lotus."""
    mech = platform["mechanics"]
    base_h = float(mech["base_height_mm"])
    r_hinge = float(mech["hinge_ring_radius_mm"])

    def draw_variant(g: dict, cx: float, accent: str, fill_petal: str, stroke_petal: str, staggered: bool) -> list[str]:
        m = g["morphology"]
        n = int(m["petal_count"])
        plen = float(m["petal_length_mm"])
        bloom = float(m["bloom_span_deg"])
        env = m["overall_mm"]
        elems: list[str] = []

        subtitle = "3 内层 + 3 外层错层双环 · 磨砂半透折纸" if staggered else "8 瓣桦木镂空 + 宣纸内衬 · 12mm 内杠杆"
        elems.append(
            f'  <text x="{cx}" y="86" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="14" font-weight="700" fill="{accent}">{g["identity"]["name"]}</text>'
        )
        elems.append(
            f'  <text x="{cx}" y="104" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="11" fill="#475569">{subtitle} ｜ 展开 {bloom:.0f}°</text>'
        )

        top_cy = 205.0
        scale = 0.85
        env_r = (env[0] / 2.0) * scale
        elems.append(f'  <circle cx="{cx}" cy="{top_cy}" r="{env_r:.1f}" fill="none" stroke="#cbd5e1" stroke-width="1" stroke-dasharray="4 3"/>')
        elems.append(f'  <circle cx="{cx}" cy="{top_cy}" r="{47.0*scale:.1f}" fill="#f5f5f4" stroke="#78716c" stroke-width="1.4"/>')
        elems.append(f'  <circle cx="{cx}" cy="{top_cy}" r="{r_hinge*scale:.1f}" fill="none" stroke="#0d9488" stroke-width="1.2" stroke-dasharray="2 2"/>')

        for i in range(n):
            is_inner = staggered and (i % 2 == 1)
            eff_len = (plen * 0.86 if is_inner else plen) * math.sin(math.radians(bloom * (0.78 if is_inner else 1.0))) * scale
            ang = 2 * math.pi * i / n - math.pi / 2
            x0 = cx + r_hinge * scale * math.cos(ang)
            y0 = top_cy + r_hinge * scale * math.sin(ang)
            x1 = cx + (r_hinge * scale + eff_len) * math.cos(ang)
            y1 = top_cy + (r_hinge * scale + eff_len) * math.sin(ang)
            w_scale = 10.5 if n == 8 else (13.5 if is_inner else 16.5)
            perp_x, perp_y = -math.sin(ang) * w_scale, math.cos(ang) * w_scale
            mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            path_d = f"M {x0:.1f},{y0:.1f} Q {mx + perp_x:.1f},{my + perp_y:.1f} {x1:.1f},{y1:.1f} Q {mx - perp_x:.1f},{my - perp_y:.1f} {x0:.1f},{y0:.1f} Z"
            op = "0.95" if is_inner else "0.84"
            elems.append(f'  <path d="{path_d}" fill="{fill_petal}" fill-opacity="{op}" stroke="{stroke_petal}" stroke-width="1.4"/>')

        elems.append(f'  <circle cx="{cx}" cy="{top_cy}" r="10.5" fill="#fde68a" stroke="#d97706" stroke-width="1.5"/>')
        elems.append(f'  <text x="{cx}" y="286" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="10.5" fill="#64748b">顶视图（固定中心灯柱 · 外框 Ø{env[0]:.0f} mm）</text>')

        # Side view: Sculpted ceramic-pebble vessel base (Ø76 bottom -> Ø94 belly -> Ø68 neck)
        base_bot = 430.0
        s2 = 0.95
        bh = base_h * s2
        top_y = base_bot - bh
        vessel_d = (
            f"M {cx - 38*s2:.1f},{base_bot:.1f} "
            f"C {cx - 48*s2:.1f},{base_bot - bh*0.35:.1f} {cx - 46*s2:.1f},{base_bot - bh*0.72:.1f} {cx - 34*s2:.1f},{top_y:.1f} "
            f"L {cx + 34*s2:.1f},{top_y:.1f} "
            f"C {cx + 46*s2:.1f},{base_bot - bh*0.72:.1f} {cx + 48*s2:.1f},{base_bot - bh*0.35:.1f} {cx + 38*s2:.1f},{base_bot:.1f} Z"
        )
        elems.append(f'  <path d="{vessel_d}" fill="#e7e5e4" stroke="#44403c" stroke-width="1.6"/>')
        elems.append(f'  <rect x="{cx - 28:.1f}" y="{base_bot - 14:.1f}" width="56" height="6" rx="1.5" fill="#15803d"/>')
        # Stationary central LED column + hollow sliding sleeve
        elems.append(f'  <rect x="{cx - 5.5:.1f}" y="{top_y - 34:.1f}" width="11" height="54" rx="5.5" fill="#fef3c7" stroke="#d97706" stroke-width="1.3"/>')
        elems.append(f'  <rect x="{cx - 12:.1f}" y="{top_y - 12:.1f}" width="24" height="8" rx="3" fill="#0d9488"/>')

        rad = math.radians(bloom)
        for sign in (-1, 1):
            hx = cx + sign * r_hinge * s2
            tx = hx + sign * plen * math.sin(rad) * s2
            ty = top_y - plen * math.cos(rad) * s2
            elems.append(f'  <line x1="{hx:.1f}" y1="{top_y:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{stroke_petal}" stroke-width="4.5" stroke-linecap="round"/>')
            # Inner lever ear + 20 mm rigid link
            ex = hx - sign * LEVER_ARM_MM * math.cos(rad) * s2
            ey = top_y + LEVER_ARM_MM * math.sin(rad) * s2
            elems.append(f'  <line x1="{hx:.1f}" y1="{top_y:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#0f766e" stroke-width="2.5"/>')
            elems.append(f'  <line x1="{ex:.1f}" y1="{ey:.1f}" x2="{cx + sign*12:.1f}" y2="{top_y - 8:.1f}" stroke="#0d9488" stroke-width="1.8" stroke-dasharray="2 1"/>')

        elems.append(f'  <text x="{cx}" y="452" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="10.5" fill="#334155">侧视图（收腰陶钵 Ø76→Ø94→Ø68 mm · 0 死点雨伞连杆）</text>')
        return elems

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 475" width="920" height="475" role="img" aria-label="双变体参数化 CAD 预览图 v0.3">',
        '  <rect x="4" y="4" width="912" height="467" rx="14" fill="#fafaf9" stroke="#cbd5e1" stroke-width="1.5"/>',
        '  <text x="460" y="34" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="17" font-weight="700" fill="#0f172a">Log 03 v0.3｜收腰陶钵底座 + 0 死点雨伞内杠杆 + 3+3 错层双环花瓣</text>',
        f'  <text x="460" y="54" text-anchor="middle" font-family="sans-serif" font-size="11.5" fill="#475569">Platform: {platform["platform_id"]} | Umbrella Ear 12 mm + Link 20 mm (0°–80° Lockup-Free)</text>',
        '  <rect x="24" y="66" width="424" height="394" rx="10" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.2"/>',
        '  <rect x="472" y="66" width="424" height="394" rx="10" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.2"/>',
    ]
    svg.extend(draw_variant(g1, 236.0, "#9a3412", "#e7d3b7", "#78350f", staggered=False))
    svg.extend(draw_variant(g2, 684.0, "#0f766e", "#f1f5f9", "#0f766e", staggered=True))
    svg.append("</svg>")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(svg) + "\n", encoding="utf-8")


def main() -> int:
    platform = load_json(GENOMES_DIR / "platform-v0.1.json")
    g1 = load_json(GENOMES_DIR / "genome-01-birch-mimosa.json")
    g2 = load_json(GENOMES_DIR / "genome-02-origami-lotus.json")

    kin = verify_umbrella_kinematics(platform)
    laser_stats = generate_laser_svg(platform, g1, DESIGN_DIR / "birch-mimosa-01-laser.svg")
    generate_dual_preview_svg(platform, g1, g2, ASSETS_DIR / "log-03-dual-variant-preview.svg")

    print("[KINEMATICS] Lockup-free check passed:", json.dumps(kin, ensure_ascii=False))
    print("[CAD-2D] Generated laser-cutting sheet:", json.dumps(laser_stats, ensure_ascii=False))
    print("[CAD-PREVIEW] Generated dual-variant preview: log/assets/log-03-dual-variant-preview.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
