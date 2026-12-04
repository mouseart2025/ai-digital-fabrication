#!/usr/bin/env python3
"""Parametric 2D Laser-Cut & Dual-Variant CAD Preview Generator for Mechanical Mimosa.

Zero external dependencies (Python 3 stdlib only). Reads:
- projects/01-fab-genome/genomes/platform-v0.1.json
- projects/01-fab-genome/genomes/genome-01-birch-mimosa.json
- projects/01-fab-genome/genomes/genome-02-origami-lotus.json

Outputs:
1. projects/01-fab-genome/design/birch-mimosa-01-laser.svg
   - True 1:1 mm laser-cutting sheet (red #ff0000 = cut, blue #0000ff = engrave)
   - Kerf-compensated slotted birch ribs, all 8 rigid link arms, and a 3mm kerf test comb
2. projects/01-fab-genome/log/assets/log-03-dual-variant-preview.svg
   - Data-driven top-down & side-elevation comparison of Variant A vs Variant B
     on the shared Ø92x58 mm platform base.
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


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def generate_laser_svg(platform: dict, genome: dict, out_path: Path) -> dict:
    """Generate 1:1 mm laser-cutting SVG for birch-mimosa-01 with kerf compensation."""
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
    slot_len = round(petal_len * 0.48, 2)

    hinge_y = 8.0
    min_ligament = min(hinge_y - hole_r, (petal_w / 2.0) - hole_r)
    if min_ligament < 2.5:
        raise ValueError(f"Hinge ligament {min_ligament:.2f} mm < 2.5 mm minimum")

    sheet_w, sheet_h = 190.0, 195.0
    if sheet_w > bed_w or sheet_h > bed_h:
        raise ValueError(f"Sheet {sheet_w}x{sheet_h} mm exceeds laser bed {bed_w}x{bed_h} mm")

    cut_style = 'fill="none" stroke="#ff0000" stroke-width="0.15"'
    engrave_style = 'fill="none" stroke="#0000ff" stroke-width="0.15"'
    text_style = 'font-family="sans-serif" font-size="3.2" fill="#0000ff"'

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_w}mm" height="{sheet_h}mm" viewBox="0 0 {sheet_w} {sheet_h}">',
        f'  <!-- Generated from {genome["identity"]["genome_id"]} + {platform["platform_id"]} -->',
        f'  <!-- Units: 1 user unit = 1 mm | Red (#ff0000) = Cut | Blue (#0000ff) = Engrave -->',
        f'  <rect x="0.5" y="0.5" width="{sheet_w-1}" height="{sheet_h-1}" {engrave_style} stroke-dasharray="2,2"/>',
        f'  <text x="5" y="6.5" {text_style}>Fab Genome | {genome["identity"]["genome_id"]} | {petal_count}x Birch Ribs + {petal_count}x Links (t={fab["sheet_thickness_mm"]}mm, kerf={kerf}mm)</text>',
    ]

    # 8 Petals in 2 rows x 4 cols
    cols = 4
    margin_x, margin_y = 12.0, 11.0
    pitch_x, pitch_y = 43.0, petal_len + 7.0

    for idx in range(petal_count):
        r = idx // cols
        c = idx % cols
        ox = margin_x + c * pitch_x
        oy = margin_y + r * pitch_y

        hw = petal_w / 2.0 + kerf / 2.0
        cx = ox + hw
        d = (
            f"M {cx - 6.5:.2f},{oy + petal_len:.2f} "
            f"L {cx + 6.5:.2f},{oy + petal_len:.2f} "
            f"C {cx + hw + 2.0:.2f},{oy + petal_len * 0.65:.2f} "
            f"{cx + hw * 0.95:.2f},{oy + petal_len * 0.25:.2f} "
            f"{cx:.2f},{oy:.2f} "
            f"C {cx - hw * 0.95:.2f},{oy + petal_len * 0.25:.2f} "
            f"{cx - hw - 2.0:.2f},{oy + petal_len * 0.65:.2f} "
            f"{cx - 6.5:.2f},{oy + petal_len:.2f} Z"
        )
        sx = cx - slot_w / 2.0
        sy = oy + petal_len * 0.24
        hy_outer = oy + petal_len - hinge_y
        hy_link = oy + petal_len - hinge_y - 10.0

        parts.append(f'  <g id="petal-{idx+1}">')
        parts.append(f'    <path d="{d}" {cut_style}/>')
        parts.append(f'    <rect x="{sx:.2f}" y="{sy:.2f}" width="{slot_w:.2f}" height="{slot_len:.2f}" rx="{slot_w/2:.2f}" {cut_style}/>')
        parts.append(f'    <circle cx="{cx:.2f}" cy="{hy_outer:.2f}" r="{hole_r:.2f}" {cut_style}/>')
        parts.append(f'    <circle cx="{cx:.2f}" cy="{hy_link:.2f}" r="{hole_r:.2f}" {cut_style}/>')
        parts.append(f'    <text x="{cx:.2f}" y="{oy + petal_len - 1.8:.2f}" text-anchor="middle" {text_style}>P{idx+1}</text>')
        parts.append("  </g>")

    # Bottom strip: all 8 rigid link arms in 2 rows x 4 cols (22 mm center-to-center)
    strip_y = margin_y + 2 * pitch_y + 2.0
    link_len = 22.0
    link_w = 6.0
    for i in range(petal_count):
        lr = i // 4
        lc = i % 4
        lx = 8.0 + lc * (link_len + 8.0)
        cy = strip_y + 4.5 + lr * 8.5
        parts.append(
            f'  <rect x="{lx:.2f}" y="{cy - link_w/2:.2f}" width="{link_len + 6.0:.2f}" height="{link_w:.2f}" rx="{link_w/2:.2f}" {cut_style}/>'
        )
        parts.append(f'  <circle cx="{lx + 3.0:.2f}" cy="{cy:.2f}" r="{hole_r:.2f}" {cut_style}/>')
        parts.append(f'  <circle cx="{lx + 3.0 + link_len:.2f}" cy="{cy:.2f}" r="{hole_r:.2f}" {cut_style}/>')

    # Kerf calibration comb (right bottom)
    comb_x, comb_y = 132.0, strip_y + 1.5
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
        "hole_d_mm": hole_d,
        "slot_w_mm": slot_w,
        "min_ligament_mm": round(min_ligament, 2),
    }


def generate_dual_preview_svg(platform: dict, g1: dict, g2: dict, out_path: Path) -> None:
    """Generate a clean data-driven CAD preview comparing Variant A vs Variant B."""
    mech = platform["mechanics"]
    base_d = float(mech["base_diameter_mm"])
    base_h = float(mech["base_height_mm"])
    r_hinge = float(mech["hinge_ring_radius_mm"])

    def draw_variant(g: dict, cx: float, accent: str, fill_petal: str, stroke_petal: str) -> list[str]:
        m = g["morphology"]
        n = int(m["petal_count"])
        plen = float(m["petal_length_mm"])
        bloom = float(m["bloom_span_deg"])
        stroke = float(m["pushrod_stroke_mm"])
        env = m["overall_mm"]
        elems: list[str] = []

        elems.append(
            f'  <text x="{cx}" y="86" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="14" font-weight="700" fill="{accent}">{g["identity"]["name"]}</text>'
        )
        elems.append(
            f'  <text x="{cx}" y="104" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#475569">{m["fabrication_process"]} | {n} petals × {plen:.0f}mm | stroke {stroke}mm | bloom {bloom:.0f}°</text>'
        )

        top_cy = 205.0
        scale = 0.85
        env_r = (env[0] / 2.0) * scale
        elems.append(
            f'  <circle cx="{cx}" cy="{top_cy}" r="{env_r:.1f}" fill="none" stroke="#cbd5e1" stroke-width="1" stroke-dasharray="4 3"/>'
        )
        elems.append(
            f'  <circle cx="{cx}" cy="{top_cy}" r="{(base_d/2)*scale:.1f}" fill="#f1f5f9" stroke="#64748b" stroke-width="1.2"/>'
        )
        elems.append(
            f'  <circle cx="{cx}" cy="{top_cy}" r="{r_hinge*scale:.1f}" fill="none" stroke="#0d9488" stroke-width="1.2" stroke-dasharray="2 2"/>'
        )

        proj_len = plen * math.sin(math.radians(bloom)) * scale
        for i in range(n):
            ang = 2 * math.pi * i / n - math.pi / 2
            x0 = cx + r_hinge * scale * math.cos(ang)
            y0 = top_cy + r_hinge * scale * math.sin(ang)
            x1 = cx + (r_hinge * scale + proj_len) * math.cos(ang)
            y1 = top_cy + (r_hinge * scale + proj_len) * math.sin(ang)
            perp_x = -math.sin(ang) * (10.0 if n == 8 else 15.0)
            perp_y = math.cos(ang) * (10.0 if n == 8 else 15.0)
            mx = (x0 + x1) / 2.0
            my = (y0 + y1) / 2.0
            path_d = (
                f"M {x0:.1f},{y0:.1f} "
                f"Q {mx + perp_x:.1f},{my + perp_y:.1f} {x1:.1f},{y1:.1f} "
                f"Q {mx - perp_x:.1f},{my - perp_y:.1f} {x0:.1f},{y0:.1f} Z"
            )
            elems.append(
                f'  <path d="{path_d}" fill="{fill_petal}" fill-opacity="0.88" stroke="{stroke_petal}" stroke-width="1.4"/>'
            )

        elems.append(f'  <circle cx="{cx}" cy="{top_cy}" r="10" fill="#fde68a" stroke="#d97706" stroke-width="1.4"/>')
        elems.append(
            f'  <text x="{cx}" y="286" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="10.5" fill="#64748b">顶视图（虚线外框：Ø{env[0]:.0f} mm 展开包络）</text>'
        )

        base_bot = 430.0
        s2 = 0.95
        bw = base_d * s2
        bh = base_h * s2
        top_y = base_bot - bh
        elems.append(
            f'  <rect x="{cx - bw/2:.1f}" y="{top_y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="6" fill="#f8fafc" stroke="#334155" stroke-width="1.6"/>'
        )
        elems.append(
            f'  <rect x="{cx - 28:.1f}" y="{base_bot - 12:.1f}" width="56" height="7" rx="1.5" fill="#15803d"/>'
        )
        rad = math.radians(bloom)
        for sign in (-1, 1):
            hx = cx + sign * r_hinge * s2
            tx = hx + sign * plen * math.sin(rad) * s2
            ty = top_y - plen * math.cos(rad) * s2
            elems.append(
                f'  <line x1="{hx:.1f}" y1="{top_y:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{stroke_petal}" stroke-width="4.5" stroke-linecap="round"/>'
            )
        rod_h = 24.0 + stroke * s2
        elems.append(
            f'  <line x1="{cx}" y1="{top_y + 20:.1f}" x2="{cx}" y2="{top_y - rod_h:.1f}" stroke="#0d9488" stroke-width="3"/>'
        )
        elems.append(
            f'  <text x="{cx}" y="452" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="10.5" fill="#334155">侧视图（共用 Ø{base_d:.0f}×{base_h:.0f} mm 底座 · 总高 {env[2]:.0f} mm）</text>'
        )
        return elems

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 475" width="920" height="475" role="img" aria-label="双变体参数化 CAD 预览图">',
        '  <rect x="4" y="4" width="912" height="467" rx="14" fill="#fafaf9" stroke="#cbd5e1" stroke-width="1.5"/>',
        '  <text x="460" y="34" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="17" font-weight="700" fill="#0f172a">Log 03｜同一参数化脚本驱动的双变体几何预览（由 JSON 实时计算）</text>',
        f'  <text x="460" y="54" text-anchor="middle" font-family="sans-serif" font-size="11.5" fill="#475569">Platform: {platform["platform_id"]} | Max Envelope: {platform["limits"]["max_envelope_mm"]} mm</text>',
        '  <rect x="24" y="66" width="424" height="394" rx="10" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.2"/>',
        '  <rect x="472" y="66" width="424" height="394" rx="10" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.2"/>',
    ]
    svg.extend(draw_variant(g1, 236.0, "#9a3412", "#e7d3b7", "#78350f"))
    svg.extend(draw_variant(g2, 684.0, "#0f766e", "#f1f5f9", "#0f766e"))
    svg.append("</svg>")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(svg) + "\n", encoding="utf-8")


def main() -> int:
    platform = load_json(GENOMES_DIR / "platform-v0.1.json")
    g1 = load_json(GENOMES_DIR / "genome-01-birch-mimosa.json")
    g2 = load_json(GENOMES_DIR / "genome-02-origami-lotus.json")

    laser_stats = generate_laser_svg(platform, g1, DESIGN_DIR / "birch-mimosa-01-laser.svg")
    generate_dual_preview_svg(platform, g1, g2, ASSETS_DIR / "log-03-dual-variant-preview.svg")

    print("[CAD-2D] Generated laser-cutting sheet:", json.dumps(laser_stats, ensure_ascii=False))
    print("[CAD-PREVIEW] Generated dual-variant preview: log/assets/log-03-dual-variant-preview.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
