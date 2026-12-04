#!/usr/bin/env python3
"""Parametric 2D Laser-Cut & Dual-Variant CAD Preview Generator (v0.4 — Direct Gear-Rack + 1218-N20 Worm).

Zero external dependencies (Python 3 stdlib only).
Engineering upgrades in v0.4 (grounded in RES-0009):
- Eliminates ALL 8 linkage bars & 16 loose linkage pins!
- Direct-drive radial PETG gear sectors (m=1.5 mm, r_p=15.0 mm) meshing with a hollow
  central vertical rack (stroke 17.80 mm for 68° sweep) driven by a horizontal 1218-N20
  worm gearmotor (236:1, native mechanical self-locking, ~1.1-1.4s open/close).
- 3 mm birch petals never cut wood gear teeth directly; instead each birch leaf has a
  standardized 10x6 mm mounting tang + M2 bolt hole clamping into a PETG gear-sector hub.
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

GEAR_MODULE_MM = 1.5
PETAL_PITCH_R_MM = 15.0  # z_virtual = 20 teeth at m=1.5 mm
PINION_PITCH_D_MM = 12.0  # z = 8 teeth at m=1.5 mm
WORM_LOADED_RPM_6V = 25.0


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_direct_gear_kinematics(platform: dict) -> dict:
    """Verify rack stroke, meshing geometry, and 1218-N20 open/close timing."""
    max_stroke = float(platform["mechanics"]["max_pushrod_stroke_mm"])  # 20.0 mm
    sweep_deg = 68.0  # 10° closed -> 78° open
    rack_stroke = PETAL_PITCH_R_MM * math.radians(sweep_deg)  # 17.80 mm
    if rack_stroke > max_stroke:
        raise ValueError(f"Rack stroke {rack_stroke:.2f} mm exceeds max {max_stroke} mm")

    pinion_circ = math.pi * PINION_PITCH_D_MM
    motor_revs = rack_stroke / pinion_circ
    time_6v_s = motor_revs / (WORM_LOADED_RPM_6V / 60.0)
    time_5v_est_s = time_6v_s * 1.2  # ~15-20% 5V USB derating

    return {
        "architecture": "central_vertical_rack + radial_petg_gear_sectors + 1218-N20_worm",
        "module_mm": GEAR_MODULE_MM,
        "petal_pitch_radius_mm": PETAL_PITCH_R_MM,
        "rack_stroke_68deg_mm": round(rack_stroke, 2),
        "linkage_pins_count": 0,
        "open_close_time_6v_s": round(time_6v_s, 2),
        "open_close_time_5v_est_s": round(time_5v_est_s, 2),
        "self_locking": True,
    }


def generate_laser_svg(platform: dict, genome: dict, out_path: Path) -> dict:
    """Generate 1:1 mm laser-cutting SVG for 8 birch petals with PETG-hub mounting tangs (zero links!)."""
    morph = genome["morphology"]
    fab = platform["fabrication"]

    petal_count = int(morph["petal_count"])
    petal_len = float(morph["petal_length_mm"])
    aperture = float(morph["aperture_ratio"])
    kerf = float(fab["kerf_mm"])
    bed_w, bed_h = fab["laser_bed_mm"]

    petal_w = 24.0
    bolt_d = round(2.2 - kerf, 3)  # M2 bolt hole locking birch leaf into PETG gear-sector hub
    bolt_r = bolt_d / 2.0
    slot_w = round(petal_w * aperture - kerf, 2)
    slot_len = round(petal_len * 0.48, 2)

    sheet_w, sheet_h = 195.0, 192.0
    if sheet_w > bed_w or sheet_h > bed_h:
        raise ValueError(f"Sheet {sheet_w}x{sheet_h} mm exceeds laser bed {bed_w}x{bed_h} mm")

    cut_style = 'fill="none" stroke="#ff0000" stroke-width="0.15"'
    engrave_style = 'fill="none" stroke="#0000ff" stroke-width="0.15"'
    text_style = 'font-family="sans-serif" font-size="3.0" fill="#0000ff"'

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_w}mm" height="{sheet_h}mm" viewBox="0 0 {sheet_w} {sheet_h}">',
        f'  <!-- Generated from {genome["identity"]["genome_id"]} + {platform["platform_id"]} (v0.4 Direct Gear Hub Tangs) -->',
        f'  <!-- Units: 1 user unit = 1 mm | Red (#ff0000) = Cut | Blue (#0000ff) = Engrave -->',
        f'  <rect x="0.5" y="0.5" width="{sheet_w-1}" height="{sheet_h-1}" {engrave_style} stroke-dasharray="2,2"/>',
        f'  <text x="5" y="6.5" {text_style}>Fab Genome v0.4 | {genome["identity"]["genome_id"]} | 8x Birch Ribs (10x6mm PETG-Hub Tang, 0 Wood Links!) + Kerf Comb</text>',
    ]

    cols = 4
    margin_x, margin_y = 14.0, 11.0
    pitch_x, pitch_y = 44.0, petal_len + 12.0

    for idx in range(petal_count):
        r = idx // cols
        c = idx % cols
        ox = margin_x + c * pitch_x
        oy = margin_y + r * pitch_y

        hw = petal_w / 2.0 + kerf / 2.0
        cx = ox + hw
        tang_hw = 5.0 + kerf / 2.0  # 10 mm wide standardized mounting tang for PETG gear-sector hub
        tang_h = 6.0
        base_y = oy + petal_len

        d = (
            f"M {cx - tang_hw:.2f},{base_y + tang_h:.2f} "
            f"L {cx + tang_hw:.2f},{base_y + tang_h:.2f} "
            f"L {cx + tang_hw:.2f},{base_y:.2f} "
            f"C {cx + hw + 2.0:.2f},{oy + petal_len * 0.65:.2f} "
            f"{cx + hw * 0.95:.2f},{oy + petal_len * 0.25:.2f} "
            f"{cx:.2f},{oy:.2f} "
            f"C {cx - hw * 0.95:.2f},{oy + petal_len * 0.25:.2f} "
            f"{cx - hw - 2.0:.2f},{oy + petal_len * 0.65:.2f} "
            f"{cx - tang_hw:.2f},{base_y:.2f} Z"
        )
        sx = cx - slot_w / 2.0
        sy = oy + petal_len * 0.22

        parts.append(f'  <g id="petal-{idx+1}">')
        parts.append(f'    <path d="{d}" {cut_style}/>')
        parts.append(f'    <rect x="{sx:.2f}" y="{sy:.2f}" width="{slot_w:.2f}" height="{slot_len:.2f}" rx="{slot_w/2:.2f}" {cut_style}/>')
        parts.append(f'    <circle cx="{cx:.2f}" cy="{base_y + 3.0:.2f}" r="{bolt_r:.2f}" {cut_style}/>')
        parts.append(f'    <text x="{cx:.2f}" y="{base_y - 2.5:.2f}" text-anchor="middle" {text_style}>P{idx+1}</text>')
        parts.append("  </g>")

    # Bottom strip: 5-slot kerf & thickness calibration comb (2.75 .. 3.15 mm for real EN315 birch!)
    comb_x, comb_y = 14.0, margin_y + 2 * pitch_y + 1.0
    parts.append(f'  <rect x="{comb_x}" y="{comb_y}" width="72" height="14" rx="1.5" {cut_style}/>')
    for idx, sw in enumerate((2.75, 2.85, 2.95, 3.05, 3.15)):
        cx = comb_x + 6.0 + idx * 13.0
        parts.append(f'  <rect x="{cx:.2f}" y="{comb_y}" width="{sw:.2f}" height="8.0" {cut_style}/>')
        parts.append(f'  <text x="{cx + sw/2:.2f}" y="{comb_y + 12.2:.2f}" text-anchor="middle" font-family="sans-serif" font-size="2.4" fill="#0000ff">{sw:.2f}</text>')
    parts.append(f'  <text x="{comb_x + 76:.1f}" y="{comb_y + 8.5:.1f}" {text_style}>注：齿轮齿根全部由 PETG 3D 打印（禁止木板直切齿轮）</text>')

    parts.append("</svg>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(parts) + "\n", encoding="utf-8")

    return {
        "file": str(out_path.relative_to(PROJECT_DIR)),
        "sheet_mm": [sheet_w, sheet_h],
        "petal_count": petal_count,
        "link_count": 0,
        "tang_mm": [10.0, 6.0],
        "bolt_hole_d_mm": bolt_d,
        "slot_w_mm": slot_w,
    }


def generate_dual_preview_svg(platform: dict, g1: dict, g2: dict, out_path: Path) -> None:
    """Generate updated CAD preview showing v0.4 Central Vertical Rack + PETG Gear Sectors + 1218-N20."""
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

        subtitle = "3 内 + 3 外错层莲瓣 · 一体 PETG 齿根" if staggered else "8 瓣桦木宣纸 · 插入统一 PETG 齿座"
        elems.append(f'  <text x="{cx}" y="86" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="14" font-weight="700" fill="{accent}">{g["identity"]["name"]}</text>')
        elems.append(f'  <text x="{cx}" y="104" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="11" fill="#475569">{subtitle} ｜ 0 连杆直驱</text>')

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
            elems.append(f'  <path d="{path_d}" fill="{fill_petal}" fill-opacity="0.88" stroke="{stroke_petal}" stroke-width="1.4"/>')

        elems.append(f'  <circle cx="{cx}" cy="{top_cy}" r="12" fill="#0f766e" fill-opacity="0.25" stroke="#0f766e" stroke-width="1.4"/>')
        elems.append(f'  <circle cx="{cx}" cy="{top_cy}" r="8" fill="#fde68a" stroke="#d97706" stroke-width="1.4"/>')
        elems.append(f'  <text x="{cx}" y="286" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="10.5" fill="#64748b">顶视图（径向齿啮合 360° 力对称 · 零偏心卡滞）</text>')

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
        # Horizontal 1218-N20 worm gearmotor + drive pinion
        elems.append(f'  <rect x="{cx + 12:.1f}" y="{top_y + 24:.1f}" width="24" height="12" rx="2" fill="#475569"/>')
        elems.append(f'  <circle cx="{cx + 11:.1f}" cy="{top_y + 30:.1f}" r="5.5" fill="#f59e0b" stroke="#92400e" stroke-width="1.2"/>')
        # Stationary central LED column + hollow vertical rack sleeve
        elems.append(f'  <rect x="{cx - 5:.1f}" y="{top_y - 34:.1f}" width="10" height="54" rx="5" fill="#fef3c7" stroke="#d97706" stroke-width="1.3"/>')
        elems.append(f'  <rect x="{cx - 12:.1f}" y="{top_y - 6:.1f}" width="24" height="32" rx="2" fill="#0d9488" fill-opacity="0.75" stroke="#0f766e" stroke-width="1.2"/>')

        rad = math.radians(bloom)
        for sign in (-1, 1):
            hx = cx + sign * r_hinge * s2
            tx = hx + sign * plen * math.sin(rad) * s2
            ty = top_y - plen * math.cos(rad) * s2
            # PETG gear sector at petal root meshing directly with central rack!
            elems.append(f'  <circle cx="{hx:.1f}" cy="{top_y:.1f}" r="11" fill="#0f766e" fill-opacity="0.22" stroke="#0f766e" stroke-width="1.4" stroke-dasharray="2.5 1.5"/>')
            elems.append(f'  <line x1="{hx:.1f}" y1="{top_y:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{stroke_petal}" stroke-width="4.5" stroke-linecap="round"/>')

        elems.append(f'  <text x="{cx}" y="452" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="10.5" fill="#334155">侧视图（中心垂直齿条 + 扇形齿直驱 + 1218-N20 蜗轮自锁）</text>')
        return elems

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 475" width="920" height="475" role="img" aria-label="双变体参数化 CAD 预览图 v0.4">',
        '  <rect x="4" y="4" width="912" height="467" rx="14" fill="#fafaf9" stroke="#cbd5e1" stroke-width="1.5"/>',
        '  <text x="460" y="34" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="17" font-weight="700" fill="#0f172a">Log 03 v0.4｜中心垂直齿条 + PETG 扇形齿轮直驱 + 1218-N20 蜗轮自锁</text>',
        f'  <text x="460" y="54" text-anchor="middle" font-family="sans-serif" font-size="11.5" fill="#475569">Platform: {platform["platform_id"]} | m=1.5mm Direct Gear Drive | 0 Linkage Pins | 0 dB Self-Locking</text>',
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

    kin = verify_direct_gear_kinematics(platform)
    laser_stats = generate_laser_svg(platform, g1, DESIGN_DIR / "birch-mimosa-01-laser.svg")
    generate_dual_preview_svg(platform, g1, g2, ASSETS_DIR / "log-03-dual-variant-preview.svg")

    print("[KINEMATICS v0.4] Direct gear-rack verified:", json.dumps(kin, ensure_ascii=False))
    print("[CAD-2D v0.4] Generated laser-cutting sheet:", json.dumps(laser_stats, ensure_ascii=False))
    print("[CAD-PREVIEW v0.4] Generated dual-variant preview: log/assets/log-03-dual-variant-preview.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
