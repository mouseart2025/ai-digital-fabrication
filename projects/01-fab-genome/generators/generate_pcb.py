#!/usr/bin/env python3
"""Parametric 2-Layer PCB Generator, KiCad S-Expr Exporter & Realistic SVG Renderer.

Zero external dependencies (Python 3 stdlib only).
Reads:
- projects/01-fab-genome/genomes/platform-v0.1.json

Outputs:
1. projects/01-fab-genome/electronics/pcb/mimosa-base.kicad_pcb
   - Native KiCad 8/9/10 S-expression 2-layer board (60x45 mm, 4x M3 holes,
     real footprints/pads, F.Cu & B.Cu copper traces, silkscreen).
   - Ready to open in KiCad for human ERC/DRC sign-off & Gerber export.
2. projects/01-fab-genome/electronics/pcb/mimosa-base-layout.json
   - Exact millimeter layout data for interactive browser PCB layer viewer.
3. projects/01-fab-genome/electronics/pcb/mimosa-base-render.svg
   - High-precision realistic green FR-4 + ENIG gold pads + F.Cu/B.Cu SVG preview.
"""

from __future__ import annotations

import json
import math
import sys
import uuid
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
GENOMES_DIR = PROJECT_DIR / "genomes"
PCB_DIR = PROJECT_DIR / "electronics" / "pcb"


def uid() -> str:
    return str(uuid.uuid4())


def build_board_data(platform: dict) -> dict:
    elec = platform["electronics"]
    w = float(elec["pcb_outline_mm"]["width"])   # 60.0
    h = float(elec["pcb_outline_mm"]["depth"])   # 45.0
    hole_d = float(elec["mounting_holes_mm"]["diameter"])  # 3.2

    # Coordinate system: (0, 0) = top-left (front-left), (60, 45) = bottom-right (rear-right)
    # Front sensor window at Y = 0; Rear USB-C at Y = 45.
    mounting_holes = [
        {"id": "MH1", "x": 4.0, "y": 4.0, "drill": hole_d, "pad": 5.8},
        {"id": "MH2", "x": w - 4.0, "y": 4.0, "drill": hole_d, "pad": 5.8},
        {"id": "MH3", "x": 4.0, "y": h - 4.0, "drill": hole_d, "pad": 5.8},
        {"id": "MH4", "x": w - 4.0, "y": h - 4.0, "drill": hole_d, "pad": 5.8},
    ]

    # XIAO ESP32-S3: 2x7 2.54mm headers spaced 15.24mm (600 mil) apart, centered at X=30.0
    # Left header X=22.38 (pins 1..7: D0..D6 top->bottom), Right header X=37.62 (pins 14..8: 5V,GND,3V3,D10,D9,D8,D7)
    xiao_y0 = 23.0
    xiao_pitch = 2.54
    xiao_left_nets = ["LUX_A0", "D1_NC", "SERVO_PWM", "LED_DIN", "I2C_SDA", "I2C_SCL", "D6_RSVD"]
    xiao_right_nets = ["+5V_USB", "GND", "+3V3", "D10_NC", "D9_NC", "D8_NC", "D7_RSVD"]

    xiao_pads = []
    for i in range(7):
        y = round(xiao_y0 + i * xiao_pitch, 2)
        xiao_pads.append({"num": str(i + 1), "dx": -7.62, "dy": round(y - 30.62, 2), "x": 22.38, "y": y, "net": xiao_left_nets[i], "drill": 1.0, "size": 1.7})
        xiao_pads.append({"num": str(14 - i), "dx": 7.62, "dy": round(y - 30.62, 2), "x": 37.62, "y": y, "net": xiao_right_nets[i], "drill": 1.0, "size": 1.7})

    components = [
        {
            "ref": "U1", "value": "XIAO-ESP32-S3", "pkg": "XIAO-2x7-2.54mm",
            "x": 30.0, "y": 30.62, "w": 18.0, "h": 21.5, "kind": "mcu",
            "desc": "主控模块（2×7 可插拔排母，USB-C 朝向后侧板边 Y=45）",
            "pads": xiao_pads,
        },
        {
            "ref": "J_I2C", "value": "Grove-I2C (ToF)", "pkg": "HY2.0-4P",
            "x": 20.0, "y": 6.5, "w": 10.0, "h": 7.5, "kind": "conn",
            "desc": "Grove VL53L0X 距离传感器接口（SCL/SDA/3V3/GND）",
            "pads": [
                {"num": "1", "x": 17.0, "y": 7.0, "net": "I2C_SCL", "drill": 0.8, "size": 1.4},
                {"num": "2", "x": 19.0, "y": 7.0, "net": "I2C_SDA", "drill": 0.8, "size": 1.4},
                {"num": "3", "x": 21.0, "y": 7.0, "net": "+3V3", "drill": 0.8, "size": 1.4},
                {"num": "4", "x": 23.0, "y": 7.0, "net": "GND", "drill": 0.8, "size": 1.4},
            ],
        },
        {
            "ref": "J_ANA", "value": "Grove-Light", "pkg": "HY2.0-4P",
            "x": 40.0, "y": 6.5, "w": 10.0, "h": 7.5, "kind": "conn",
            "desc": "Grove 环境光传感器接口（D0/NC/3V3/GND）",
            "pads": [
                {"num": "1", "x": 37.0, "y": 7.0, "net": "LUX_A0", "drill": 0.8, "size": 1.4},
                {"num": "2", "x": 39.0, "y": 7.0, "net": "NC", "drill": 0.8, "size": 1.4},
                {"num": "3", "x": 41.0, "y": 7.0, "net": "+3V3", "drill": 0.8, "size": 1.4},
                {"num": "4", "x": 43.0, "y": 7.0, "net": "GND", "drill": 0.8, "size": 1.4},
            ],
        },
        {
            "ref": "J_SERVO", "value": "SG90-Servo", "pkg": "PinHeader-1x3",
            "x": 51.5, "y": 17.5, "w": 4.0, "h": 9.0, "kind": "header",
            "desc": "微型舵机接口（GND / 5V_ACT / PWM，经 220Ω 保护）",
            "pads": [
                {"num": "1", "x": 51.5, "y": 15.0, "net": "GND", "drill": 1.0, "size": 1.7},
                {"num": "2", "x": 51.5, "y": 17.54, "net": "5V_ACT", "drill": 1.0, "size": 1.7},
                {"num": "3", "x": 51.5, "y": 20.08, "net": "SERVO_OUT", "drill": 1.0, "size": 1.7},
            ],
        },
        {
            "ref": "J_LED", "value": "WS2812B", "pkg": "PinHeader-1x3",
            "x": 51.5, "y": 30.5, "w": 4.0, "h": 9.0, "kind": "header",
            "desc": "WS2812B 中心柔光灯核接口（5V_ACT / DIN / GND）",
            "pads": [
                {"num": "1", "x": 51.5, "y": 28.0, "net": "5V_ACT", "drill": 1.0, "size": 1.7},
                {"num": "2", "x": 51.5, "y": 30.54, "net": "LED_OUT", "drill": 1.0, "size": 1.7},
                {"num": "3", "x": 51.5, "y": 33.08, "net": "GND", "drill": 1.0, "size": 1.7},
            ],
        },
        {
            "ref": "F1", "value": "500mA PPTC", "pkg": "1206",
            "x": 11.0, "y": 16.0, "w": 4.2, "h": 2.4, "kind": "smd",
            "desc": "500 mA 自恢复保险丝，防止舵机堵转拉垮 USB 口",
            "pads": [
                {"num": "1", "x": 9.5, "y": 16.0, "net": "+5V_USB", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 12.5, "y": 16.0, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D1", "value": "SS14", "pkg": "SMA",
            "x": 11.0, "y": 21.5, "w": 5.2, "h": 2.8, "kind": "smd",
            "desc": "1A 肖特基防反接二极管",
            "pads": [
                {"num": "1", "x": 9.0, "y": 21.5, "net": "5V_FUSED", "drill": 0.0, "size": 1.6},
                {"num": "2", "x": 13.0, "y": 21.5, "net": "5V_ACT", "drill": 0.0, "size": 1.6},
            ],
        },
        {
            "ref": "C1", "value": "470uF 10V", "pkg": "CP-Radial-6.3mm",
            "x": 11.0, "y": 30.0, "w": 6.6, "h": 6.6, "kind": "cap_elec",
            "desc": "舵机动力轨主储能电解电容，防止 ESP32 欠压复位",
            "pads": [
                {"num": "1", "x": 9.75, "y": 30.0, "net": "5V_ACT", "drill": 0.8, "size": 1.6},
                {"num": "2", "x": 12.25, "y": 30.0, "net": "GND", "drill": 0.8, "size": 1.6},
            ],
        },
        {
            "ref": "C3", "value": "100uF 10V", "pkg": "CP-Radial-5.0mm",
            "x": 45.0, "y": 35.5, "w": 5.2, "h": 5.2, "kind": "cap_elec",
            "desc": "WS2812B 电源去耦电解电容",
            "pads": [
                {"num": "1", "x": 44.0, "y": 35.5, "net": "5V_ACT", "drill": 0.8, "size": 1.5},
                {"num": "2", "x": 46.0, "y": 35.5, "net": "GND", "drill": 0.8, "size": 1.5},
            ],
        },
        {
            "ref": "R1", "value": "4.7k", "pkg": "0805",
            "x": 18.0, "y": 13.0, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "I2C SCL 3.3V 上拉电阻（0805 手焊）",
            "pads": [
                {"num": "1", "x": 17.0, "y": 13.0, "net": "I2C_SCL", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 19.0, "y": 13.0, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R2", "value": "4.7k", "pkg": "0805",
            "x": 23.0, "y": 13.0, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "I2C SDA 3.3V 上拉电阻（0805 手焊）",
            "pads": [
                {"num": "1", "x": 22.0, "y": 13.0, "net": "I2C_SDA", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 24.0, "y": 13.0, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R3", "value": "220R", "pkg": "0805",
            "x": 45.0, "y": 20.08, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "舵机 PWM 串联限流保护电阻",
            "pads": [
                {"num": "1", "x": 44.0, "y": 20.08, "net": "SERVO_PWM", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 46.0, "y": 20.08, "net": "SERVO_OUT", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R4", "value": "330R", "pkg": "0805",
            "x": 45.0, "y": 30.54, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "WS2812B 信号阻抗匹配电阻",
            "pads": [
                {"num": "1", "x": 44.0, "y": 30.54, "net": "LED_DIN", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 46.0, "y": 30.54, "net": "LED_OUT", "drill": 0.0, "size": 1.1},
            ],
        },
    ]

    test_points = [
        {"ref": "TP_5V", "x": 16.0, "y": 21.5, "net": "5V_ACT"},
        {"ref": "TP_3V3", "x": 30.0, "y": 14.5, "net": "+3V3"},
        {"ref": "TP_GND", "x": 16.0, "y": 36.5, "net": "GND"},
        {"ref": "TP_PWM", "x": 44.0, "y": 16.5, "net": "SERVO_PWM"},
        {"ref": "TP_LED", "x": 44.0, "y": 26.5, "net": "LED_DIN"},
        {"ref": "TP_SDA", "x": 27.0, "y": 14.5, "net": "I2C_SDA"},
    ]

    # Copper traces: (net, layer, width_mm, [(x1,y1), (x2,y2), ...])
    traces = [
        # +5V USB -> F1 -> D1 -> 5V_ACT power backbone (0.7 mm = ~28 mil)
        {"net": "+5V_USB", "layer": "B.Cu", "width": 0.7, "pts": [(37.62, 23.0), (37.62, 16.0), (9.5, 16.0)]},
        {"net": "5V_FUSED", "layer": "F.Cu", "width": 0.7, "pts": [(12.5, 16.0), (12.5, 18.5), (9.0, 18.5), (9.0, 21.5)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.7, "pts": [(13.0, 21.5), (16.0, 21.5), (9.75, 25.0), (9.75, 30.0)]},
        {"net": "5V_ACT", "layer": "B.Cu", "width": 0.7, "pts": [(16.0, 21.5), (48.0, 21.5), (48.0, 17.54), (51.5, 17.54)]},
        {"net": "5V_ACT", "layer": "B.Cu", "width": 0.7, "pts": [(48.0, 21.5), (48.0, 28.0), (51.5, 28.0)]},
        {"net": "5V_ACT", "layer": "B.Cu", "width": 0.7, "pts": [(48.0, 28.0), (44.0, 35.5)]},
        # +3V3 sensor rail (0.4 mm)
        {"net": "+3V3", "layer": "F.Cu", "width": 0.4, "pts": [(37.62, 28.08), (33.0, 28.08), (33.0, 14.5), (30.0, 14.5), (21.0, 14.5), (21.0, 7.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.4, "pts": [(33.0, 14.5), (41.0, 14.5), (41.0, 7.0)]},
        # I2C SDA / SCL (0.25 mm)
        {"net": "I2C_SDA", "layer": "F.Cu", "width": 0.25, "pts": [(22.38, 33.16), (19.0, 33.16), (19.0, 7.0)]},
        {"net": "I2C_SCL", "layer": "B.Cu", "width": 0.25, "pts": [(22.38, 35.7), (17.0, 35.7), (17.0, 7.0)]},
        # Analog Light D0 (0.25 mm)
        {"net": "LUX_A0", "layer": "F.Cu", "width": 0.25, "pts": [(22.38, 23.0), (26.0, 19.0), (37.0, 19.0), (37.0, 7.0)]},
        # Servo PWM D2 -> R3 -> J_SERVO (0.25 mm)
        {"net": "SERVO_PWM", "layer": "B.Cu", "width": 0.25, "pts": [(22.38, 28.08), (44.0, 28.08), (44.0, 20.08)]},
        {"net": "SERVO_OUT", "layer": "F.Cu", "width": 0.25, "pts": [(46.0, 20.08), (51.5, 20.08)]},
        # LED DIN D3 -> R4 -> J_LED (0.25 mm)
        {"net": "LED_DIN", "layer": "B.Cu", "width": 0.25, "pts": [(22.38, 30.62), (44.0, 30.62), (44.0, 30.54)]},
        {"net": "LED_OUT", "layer": "F.Cu", "width": 0.25, "pts": [(46.0, 30.54), (51.5, 30.54)]},
        # GND star return (0.6 mm on B.Cu)
        {"net": "GND", "layer": "B.Cu", "width": 0.6, "pts": [(37.62, 25.54), (37.62, 39.5), (16.0, 39.5), (16.0, 36.5), (12.25, 30.0)]},
        {"net": "GND", "layer": "B.Cu", "width": 0.6, "pts": [(37.62, 39.5), (46.0, 39.5), (46.0, 35.5), (51.5, 33.08)]},
    ]

    return {
        "board_mm": {"width": w, "height": h, "thickness": 1.6},
        "platform_id": platform["platform_id"],
        "mounting_holes": mounting_holes,
        "components": components,
        "test_points": test_points,
        "traces": traces,
    }


def verify_board_geometry(board: dict) -> None:
    w = board["board_mm"]["width"]
    h = board["board_mm"]["height"]
    for c in board["components"]:
        if not (1.5 <= c["x"] - c["w"] / 2 and c["x"] + c["w"] / 2 <= w - 1.5):
            raise ValueError(f"Component {c['ref']} exceeds X board margin")
        if not (1.5 <= c["y"] - c["h"] / 2 and c["y"] + c["h"] / 2 <= h - 1.5):
            raise ValueError(f"Component {c['ref']} exceeds Y board margin")


def export_kicad_pcb(board: dict, out_path: Path) -> None:
    """Export a clean KiCad 8/9/10 S-expression .kicad_pcb draft."""
    w = board["board_mm"]["width"]
    h = board["board_mm"]["height"]
    nets = sorted({p["net"] for c in board["components"] for p in c["pads"]} | {t["net"] for t in board["traces"]})
    net_id = {n: idx + 1 for idx, n in enumerate(nets)}

    lines = [
        '(kicad_pcb (version 20240108) (generator "mimosa_generate_pcb") (generator_version "0.2")',
        '  (general (thickness 1.6) (legacy_teardrops no))',
        '  (paper "A4")',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (44 "Edge.Cuts" user)',
        '  )',
        '  (net 0 "")',
    ]
    for n, nid in net_id.items():
        lines.append(f'  (net {nid} "{n}")')

    # Board outline on Edge.Cuts
    lines.append(f'  (gr_rect (start 0 0) (end {w} {h}) (stroke (width 0.15) (type default)) (fill none) (layer "Edge.Cuts") (uuid "{uid()}"))')

    # Mounting holes
    for mh in board["mounting_holes"]:
        lines.append(
            f'  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu") (at {mh["x"]} {mh["y"]})'
            f' (pad "1" np_thru_hole circle (at 0 0) (size {mh["drill"]} {mh["drill"]}) (drill {mh["drill"]}) (layers "*.Cu" "*.Mask") (uuid "{uid()}")))'
        )

    # Components & pads
    for c in board["components"]:
        lines.append(f'  (footprint "Mimosa:{c["pkg"]}" (layer "F.Cu") (at {c["x"]} {c["y"]})')
        lines.append(f'    (property "Reference" "{c["ref"]}" (at 0 {-c["h"]/2 - 1.5:.2f}) (layer "F.SilkS") (uuid "{uid()}"))')
        lines.append(f'    (property "Value" "{c["value"]}" (at 0 {c["h"]/2 + 1.5:.2f}) (layer "F.Fab") (uuid "{uid()}"))')
        for p in c["pads"]:
            dx = round(p["x"] - c["x"], 3)
            dy = round(p["y"] - c["y"], 3)
            nid = net_id.get(p["net"], 0)
            if p["drill"] > 0:
                lines.append(
                    f'    (pad "{p["num"]}" thru_hole circle (at {dx} {dy}) (size {p["size"]} {p["size"]}) (drill {p["drill"]})'
                    f' (layers "*.Cu" "*.Mask") (net {nid} "{p["net"]}") (uuid "{uid()}"))'
                )
            else:
                lines.append(
                    f'    (pad "{p["num"]}" smd roundrect (at {dx} {dy}) (size {p["size"]} {p["size"]}) (layers "F.Cu" "F.Paste" "F.Mask")'
                    f' (roundrect_rratio 0.25) (net {nid} "{p["net"]}") (uuid "{uid()}"))'
                )
        lines.append("  )")

    # Test points
    for tp in board["test_points"]:
        nid = net_id.get(tp["net"], 0)
        lines.append(
            f'  (footprint "TestPoint:TestPoint_Pad_D1.2mm" (layer "F.Cu") (at {tp["x"]} {tp["y"]})'
            f' (property "Reference" "{tp["ref"]}" (at 0 -1.4) (layer "F.SilkS") (uuid "{uid()}"))'
            f' (pad "1" smd circle (at 0 0) (size 1.2 1.2) (layers "F.Cu" "F.Mask") (net {nid} "{tp["net"]}") (uuid "{uid()}")))'
        )

    # Copper traces
    for tr in board["traces"]:
        nid = net_id.get(tr["net"], 0)
        pts = tr["pts"]
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            lines.append(
                f'  (segment (start {x1} {y1}) (end {x2} {y2}) (width {tr["width"]}) (layer "{tr["layer"]}") (net {nid}) (uuid "{uid()}"))'
            )

    lines.append(")")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_realistic_svg(board: dict, out_path: Path) -> None:
    """Render a realistic FR-4 green PCB top/bottom visualization SVG."""
    w = board["board_mm"]["width"]
    h = board["board_mm"]["height"]
    scale = 11.0
    pad_x, pad_y = 45.0, 52.0
    svg_w = w * scale + pad_x * 2
    svg_h = h * scale + pad_y * 2 + 24

    def sx(x: float) -> float: return pad_x + x * scale
    def sy(y: float) -> float: return pad_y + y * scale

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_w:.0f} {svg_h:.0f}" width="{svg_w:.0f}" height="{svg_h:.0f}" role="img" aria-label="机械含羞草 2层 PCB 1:1 渲染图">',
        f'  <rect x="0" y="0" width="{svg_w:.0f}" height="{svg_h:.0f}" rx="14" fill="#0f172a"/>',
        f'  <text x="{svg_w/2:.0f}" y="28" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="16" font-weight="700" fill="#f8fafc">机械含羞草｜60 × 45 mm 2 层自制 PCB 渲染图（红=顶层 F.Cu · 蓝=底层 B.Cu · 金=焊盘）</text>',
        # FR-4 Green Solder Mask
        f'  <rect x="{sx(0):.1f}" y="{sy(0):.1f}" width="{w*scale:.1f}" height="{h*scale:.1f}" rx="{3*scale:.1f}" fill="#14532d" stroke="#22c55e" stroke-width="2"/>',
    ]

    # B.Cu traces (blue) then F.Cu traces (red/copper)
    for layer, color, op in (("B.Cu", "#38bdf8", "0.72"), ("F.Cu", "#f87171", "0.88")):
        for tr in board["traces"]:
            if tr["layer"] != layer:
                continue
            pts_str = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in tr["pts"])
            out.append(
                f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-opacity="{op}" stroke-width="{tr["width"]*scale:.1f}" stroke-linecap="round" stroke-linejoin="round"/>'
            )

    # Mounting holes (silver plated rings)
    for mh in board["mounting_holes"]:
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["pad"]/2*scale:.1f}" fill="#eab308" stroke="#fef08a" stroke-width="1"/>')
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["drill"]/2*scale:.1f}" fill="#0f172a"/>')

    # Components
    for c in board["components"]:
        bx = sx(c["x"] - c["w"] / 2)
        by = sy(c["y"] - c["h"] / 2)
        bw, bh = c["w"] * scale, c["h"] * scale
        fill = "#1e293b" if c["kind"] in ("mcu", "smd") else ("#f8fafc" if c["kind"] == "conn" else "#334155")
        if c["kind"] == "cap_elec":
            out.append(f'  <circle cx="{sx(c["x"]):.1f}" cy="{sy(c["y"]):.1f}" r="{bw/2:.1f}" fill="#1e293b" stroke="#cbd5e1" stroke-width="1.5"/>')
        else:
            out.append(f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{fill}" fill-opacity="0.72" stroke="#e2e8f0" stroke-width="1.3"/>')
        # ENIG Gold Pads
        for p in c["pads"]:
            r = (p["size"] / 2.0) * scale
            out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{r:.1f}" fill="#facc15" stroke="#ca8a04" stroke-width="0.8"/>')
            if p["drill"] > 0:
                out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{p["drill"]/2*scale:.1f}" fill="#0f172a"/>')
        out.append(f'  <text x="{sx(c["x"]):.1f}" y="{by - 4:.1f}" text-anchor="middle" font-family="monospace" font-size="11" font-weight="700" fill="#f8fafc">{c["ref"]}</text>')

    # Test points
    for tp in board["test_points"]:
        out.append(f'  <circle cx="{sx(tp["x"]):.1f}" cy="{sy(tp["y"]):.1f}" r="6.5" fill="#fde047" stroke="#ffffff" stroke-width="1"/>')
        out.append(f'  <text x="{sx(tp["x"]):.1f}" y="{sy(tp["y"]) - 9:.1f}" text-anchor="middle" font-family="monospace" font-size="9.5" fill="#fef08a">{tp["ref"]}</text>')

    out.append(f'  <text x="{svg_w/2:.0f}" y="{svg_h - 14:.0f}" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="11.5" fill="#94a3b8">▲ 前端传感器口（J_I2C / J_ANA） ｜ ▼ 后侧 USB-C（U1 XIAO） ｜ 四角 M3 孔距 52 × 37 mm</text>')
    out.append("</svg>")
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    board = build_board_data(platform)
    verify_board_geometry(board)

    PCB_DIR.mkdir(parents=True, exist_ok=True)
    (PCB_DIR / "mimosa-base-layout.json").write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    export_kicad_pcb(board, PCB_DIR / "mimosa-base.kicad_pcb")
    export_realistic_svg(board, PCB_DIR / "mimosa-base-render.svg")

    print(
        f"[PCB-GEN] Generated KiCad PCB, layout JSON & realistic SVG: "
        f"{len(board['components'])} components, {len(board['traces'])} traces, {len(board['test_points'])} test points."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
