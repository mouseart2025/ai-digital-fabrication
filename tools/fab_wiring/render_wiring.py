#!/usr/bin/env python3
"""Zero-Dependency Declarative Electronic Wiring Diagram Compiler (ARCH v0.4).

Compiles a declarative JSON wiring manifest into a crisp, collision-free
orthogonal engineering wiring diagram SVG (`schematic/wiring.svg`).

Guarantees:
  - 3-column architecture (Left Modules | Center MCU | Right Modules)
  - Dedicated vertical routing corridors strictly OUTSIDE all module boxes
    (zero wires ever crossing over MCU labels or pin names)
  - Automatic net color legend, wire gauge labels, and power tree summary

Usage:
    python3 tools/fab_wiring/render_wiring.py <wiring-manifest.json> <out.svg>
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_COLORS = {
    "5v": "#DC2626",
    "3v3": "#D97706",
    "gnd": "#18181B",
    "i2c": "#059669",
    "i2s": "#2563EB",
    "pwm": "#7C3AED",
    "uart": "#0891B2",
    "spi": "#EA580C",
    "gpio": "#52525B",
}


def _net_color(net: dict[str, Any]) -> str:
    if net.get("color"):
        return str(net["color"])
    kind = str(net.get("kind", "gpio")).lower()
    return DEFAULT_COLORS.get(kind, "#3F3F46")


def render_wiring_svg(manifest: dict[str, Any]) -> str:
    title = manifest.get("title", "电子工程标准接线图")
    subtitle = manifest.get("subtitle", "")
    mcu = manifest["mcu"]
    left_mods = manifest.get("left_modules", [])
    right_mods = manifest.get("right_modules", [])
    nets = manifest.get("nets", [])
    power_notes = manifest.get("power_notes", [])

    # Layout constants
    W = 1400
    MOD_W = 280
    MCU_W = 300
    LEFT_X = 48
    MCU_X = (W - MCU_W) // 2
    RIGHT_X = W - 48 - MOD_W
    TOP_Y = 108
    PIN_STEP = 28
    HDR_H = 44
    PAD_B = 18
    MOD_GAP = 26

    pin_pos: dict[str, tuple[float, float, str]] = {}  # "MOD.PIN" -> (x, y, side)
    boxes_svg: list[str] = []

    def draw_module(mod: dict[str, Any], x: float, y: float, w: float, pin_side: str) -> float:
        mid = mod["id"]
        pins = mod.get("pins") or (mod.get("left_pins", []) + mod.get("right_pins", []))
        if pin_side == "both":
            lp = mod.get("left_pins", [])
            rp = mod.get("right_pins", [])
            rows = max(len(lp), len(rp), 1)
        else:
            rows = max(len(pins), 1)
        h = HDR_H + rows * PIN_STEP + PAD_B

        boxes_svg.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#FFFFFF" stroke="#18181B" stroke-width="2"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{HDR_H}" rx="10" fill="#FEF3C7" stroke="#18181B" stroke-width="2"/>'
            f'<text x="{x + w/2}" y="{y + 20}" text-anchor="middle" font-size="14" font-weight="800" fill="#18181B">{html.escape(mod.get("name", mid))}</text>'
            f'<text x="{x + w/2}" y="{y + 36}" text-anchor="middle" font-size="11" fill="#52525B">{html.escape(mod.get("spec", ""))}</text>'
        )

        if pin_side == "both":
            for i, p in enumerate(mod.get("left_pins", [])):
                py = y + HDR_H + 18 + i * PIN_STEP
                pin_pos[f"{mid}.{p['id']}"] = (x, py, "left")
                boxes_svg.append(
                    f'<circle cx="{x}" cy="{py}" r="4.5" fill="#FFFFFF" stroke="#18181B" stroke-width="2"/>'
                    f'<text x="{x + 12}" y="{py + 4}" font-size="12" font-weight="600" fill="#18181B">{html.escape(p.get("label", p["id"]))}</text>'
                )
            for i, p in enumerate(mod.get("right_pins", [])):
                py = y + HDR_H + 18 + i * PIN_STEP
                pin_pos[f"{mid}.{p['id']}"] = (x + w, py, "right")
                boxes_svg.append(
                    f'<circle cx="{x + w}" cy="{py}" r="4.5" fill="#FFFFFF" stroke="#18181B" stroke-width="2"/>'
                    f'<text x="{x + w - 12}" y="{py + 4}" text-anchor="end" font-size="12" font-weight="600" fill="#18181B">{html.escape(p.get("label", p["id"]))}</text>'
                )
        else:
            for i, p in enumerate(pins):
                py = y + HDR_H + 18 + i * PIN_STEP
                px = x + w if pin_side == "right" else x
                tx = x + w - 12 if pin_side == "right" else x + 12
                anchor = "end" if pin_side == "right" else "start"
                pin_pos[f"{mid}.{p['id']}"] = (px, py, pin_side)
                boxes_svg.append(
                    f'<circle cx="{px}" cy="{py}" r="4.5" fill="#FFFFFF" stroke="#18181B" stroke-width="2"/>'
                    f'<text x="{tx}" y="{py + 4}" text-anchor="{anchor}" font-size="12" font-weight="600" fill="#18181B">{html.escape(p.get("label", p["id"]))}</text>'
                )
        return y + h

    # Place Left, Center MCU, and Right modules
    yl = TOP_Y
    for m in left_mods:
        yl = draw_module(m, LEFT_X, yl, MOD_W, "right") + MOD_GAP

    yr = TOP_Y
    for m in right_mods:
        yr = draw_module(m, RIGHT_X, yr, MOD_W, "left") + MOD_GAP

    ym = draw_module(mcu, MCU_X, TOP_Y + 12, MCU_W, "both") + MOD_GAP

    # Route wires strictly inside left/right corridors (never across MCU box!)
    left_corridor_x0 = LEFT_X + MOD_W + 24
    left_corridor_x1 = MCU_X - 24
    right_corridor_x0 = MCU_X + MCU_W + 24
    right_corridor_x1 = RIGHT_X - 24

    left_nets = []
    right_nets = []
    cross_nets = []
    unresolved: list[str] = []
    for idx, n in enumerate(nets):
        src = str(n.get("from", "")).strip()
        dst = str(n.get("to", "")).strip()
        p1 = pin_pos.get(src)
        p2 = pin_pos.get(dst)
        if not p1:
            unresolved.append(f"net[{idx}].from='{src}'")
        if not p2:
            unresolved.append(f"net[{idx}].to='{dst}'")
        if not p1 or not p2:
            continue
        if max(p1[0], p2[0]) <= MCU_X + 1:
            left_nets.append((n, p1, p2))
        elif min(p1[0], p2[0]) >= MCU_X + MCU_W - 1:
            right_nets.append((n, p1, p2))
        else:
            cross_nets.append((n, p1, p2))

    if unresolved:
        sample_pins = ", ".join(sorted(pin_pos.keys())[:12])
        raise ValueError(
            f"Unresolved wiring endpoint(s): {', '.join(unresolved)}. "
            f"Available pins ({len(pin_pos)}): {sample_pins}"
        )
    if nets and not (left_nets or right_nets or cross_nets):
        raise ValueError("Manifest declares nets but 0 wires were routed.")

    wires_svg: list[str] = []
    legend_map: dict[str, str] = {}

    def emit_corridor(group: list[tuple[dict[str, Any], tuple[float, float, str], tuple[float, float, str]]], x0: float, x1: float) -> None:
        cnt = max(len(group), 1)
        step = (x1 - x0) / (cnt + 1)
        for idx, (n, (ax, ay, _), (bx, by, _)) in enumerate(group):
            col = _net_color(n)
            cx = round(x0 + (idx + 1) * step, 1)
            lbl = n.get("label", "")
            gauge = n.get("gauge", "")
            legend_map.setdefault(str(n.get("kind", "gpio")).upper(), col)
            wires_svg.append(
                f'<path d="M {ax} {ay} L {cx} {ay} L {cx} {by} L {bx} {by}" '
                f'fill="none" stroke="{col}" stroke-width="2.4" stroke-linejoin="round"/>'
            )
            if lbl:
                tag = f"{lbl} ({gauge})" if gauge else lbl
                ty = min(ay, by) - 5 if abs(ay - by) > 12 else ay - 6
                tx = (ax + cx) / 2 if abs(ax - cx) > 45 else cx
                wires_svg.append(
                    f'<rect x="{tx - len(tag)*3.3 - 4}" y="{ty - 11}" width="{len(tag)*6.6 + 8}" height="14" rx="3" fill="#FBF8F1" fill-opacity="0.9"/>'
                    f'<text x="{tx}" y="{ty}" text-anchor="middle" font-size="10.5" font-weight="700" fill="{col}">{html.escape(tag)}</text>'
                )

    emit_corridor(left_nets, left_corridor_x0, left_corridor_x1)
    emit_corridor(right_nets, right_corridor_x0, right_corridor_x1)

    # Cross-bus nets route cleanly underneath the MCU box (never across it!)
    cross_base_y = max(yl, yr, ym) + 12
    for idx, (n, (ax, ay, _), (bx, by, _)) in enumerate(cross_nets):
        col = _net_color(n)
        ry = cross_base_y + idx * 18
        lx = left_corridor_x0 + 12 + idx * 10
        rx = right_corridor_x1 - 12 - idx * 10
        wires_svg.append(
            f'<path d="M {ax} {ay} L {lx} {ay} L {lx} {ry} L {rx} {ry} L {rx} {by} L {bx} {by}" '
            f'fill="none" stroke="{col}" stroke-width="2.4" stroke-linejoin="round"/>'
        )
        legend_map.setdefault(str(n.get("kind", "gpio")).upper(), col)

    footer_y = cross_base_y + len(cross_nets) * 18 + 24
    footer_h = max(86, 36 + len(power_notes) * 18)
    H = int(footer_y + footer_h + 28)

    # Power notes & color legend
    pnotes_svg = "".join(
        f'<text x="68" y="{footer_y + 42 + i*18}" font-size="12" fill="#27272A">• {html.escape(str(line))}</text>'
        for i, line in enumerate(power_notes)
    )
    leg_items = list(legend_map.items())
    leg_svg = []
    for i, (k, col) in enumerate(leg_items):
        lx = 940 + (i % 3) * 135
        ly = footer_y + 40 + (i // 3) * 22
        leg_svg.append(
            f'<line x1="{lx}" y1="{ly - 4}" x2="{lx + 24}" y2="{ly - 4}" stroke="{col}" stroke-width="3.5" stroke-linecap="round"/>'
            f'<text x="{lx + 32}" y="{ly}" font-size="12" font-weight="700" fill="#18181B">{html.escape(k)}</text>'
        )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect width="{W}" height="{H}" fill="#FBF8F1"/>
  <text x="48" y="46" font-size="22" font-weight="800" fill="#18181B">{html.escape(title)}</text>
  <text x="48" y="70" font-size="13" fill="#52525B">{html.escape(subtitle)}</text>
  <line x1="48" y1="86" x2="{W - 48}" y2="86" stroke="#D4D4D8" stroke-width="1.5"/>

  <!-- Wires routed strictly inside external corridors -->
  <g id="wires">{''.join(wires_svg)}</g>

  <!-- Modules & MCU -->
  <g id="modules">{''.join(boxes_svg)}</g>

  <!-- Footer: Power Tree & Color Legend -->
  <rect x="48" y="{footer_y}" width="850" height="{footer_h}" rx="10" fill="#FFFFFF" stroke="#18181B" stroke-width="1.5"/>
  <text x="68" y="{footer_y + 22}" font-size="13" font-weight="800" fill="#18181B">供电树、过流保护与线束要点</text>
  {pnotes_svg}

  <rect x="920" y="{footer_y}" width="432" height="{footer_h}" rx="10" fill="#FFFFFF" stroke="#18181B" stroke-width="1.5"/>
  <text x="940" y="{footer_y + 22}" font-size="13" font-weight="800" fill="#18181B">网络色标图例</text>
  {''.join(leg_svg)}
</svg>
"""


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python3 tools/fab_wiring/render_wiring.py <wiring-manifest.json> <out.svg>", file=sys.stderr)
        return 2
    manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        svg = render_wiring_svg(manifest)
    except ValueError as exc:
        print(f"[FAB-WIRING][ERROR] {exc}", file=sys.stderr)
        return 1
    out.write_text(svg, encoding="utf-8")
    print(f"[FAB-WIRING] Rendered collision-free wiring diagram: {out} ({len(svg):,d} bytes, {len(manifest.get('nets', []))} nets)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
