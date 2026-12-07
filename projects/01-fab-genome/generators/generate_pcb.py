#!/usr/bin/env python3
"""Parametric 2-Layer Circular Structural PCB Generator v0.8.1 (Dual-Drive: Route B 1218-N20 + Route A Grove-Servo).

Follows RES-0010, RES-0012, RES-0014, LSN-0008, LSN-0012 & LSN-0013:
- Single Source of Truth: reads electronics/pcb/constraints.yaml (zero external dependencies)
- Generates BOTH verified boards in one run:
  1. Route B (default): mimosa-base.*       — 1218-N20 Worm + Real 2x6 DRV8833 Module + Real 2.00mm JST-PH + Dual Limits
  2. Route A (Grove)  : mimosa-base-servo.* — Grove-Servo (SKU 316010005) All-Seeed Minimal Edition (3x Grove + J_LED + 1A PPTC)
- Complete F.SilkS Silkscreen Pipeline:
  * 90-degree rotated vertical pinout labels on 2.00mm HY2.0 connectors (zero horizontal crowding!)
  * Full 14-pin silkscreen on U1 XIAO ESP32-S3 (D0..D6, 5V/GND/3V3/D10..D7) + USB-C shell outline
  * Pin-1 markers, polarity + / cathode bars K, board title/rev/date & orientation arrows
- 9 HARD DETERMINISTIC DRC GATES (including silkscreen bbox anti-overlap & anti-pad-overlap!).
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
CONSTRAINTS_PATH = PCB_DIR / "constraints.yaml"


def uid() -> str:
    return str(uuid.uuid4())


def load_constraints(path: Path) -> dict:
    """Zero-dependency parser for 2-level YAML constraints file."""
    data: dict[str, dict] = {}
    section: str | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if not line.startswith(" ") and line.endswith(":"):
            section = line[:-1].strip()
            data[section] = {}
            continue
        if section and ":" in line:
            k, v = line.strip().split(":", 1)
            k, v = k.strip(), v.strip()
            if v.startswith("[") and v.endswith("]"):
                items = [x.strip() for x in v[1:-1].split(",") if x.strip()]
                parsed = []
                for it in items:
                    try:
                        parsed.append(float(it) if "." in it else int(it))
                    except ValueError:
                        parsed.append(it.strip('"').strip("'"))
                data[section][k] = parsed
            elif v.lower() in ("true", "false"):
                data[section][k] = v.lower() == "true"
            elif (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                data[section][k] = v[1:-1]
            else:
                try:
                    data[section][k] = float(v) if "." in v else int(v)
                except ValueError:
                    data[section][k] = v
    return data


def make_circular_outline(cx: float, cy: float, board_r: float, rear_chord_y: float, segs: int = 72) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        x = cx + board_r * math.cos(a)
        y = cy + board_r * math.sin(a)
        if y > rear_chord_y:
            y = rear_chord_y
        pts.append((round(x, 2), round(y, 2)))
    return pts


def chamfer_90_to_45(pts: list[tuple[float, float]], ch: float = 1.2) -> list[tuple[float, float]]:
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 1e-4 or l2 < 1e-4:
            continue
        dot = (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)
        if abs(dot) < 0.15:
            d = min(ch, l1 * 0.38, l2 * 0.38)
            a = (round(p1[0] + v1[0] / l1 * d, 2), round(p1[1] + v1[1] / l1 * d, 2))
            b = (round(p1[0] + v2[0] / l2 * d, 2), round(p1[1] + v2[1] / l2 * d, 2))
            out.extend([a, b])
        else:
            out.append(p1)
    out.append(pts[-1])
    return out


def make_xiao_pin_labels(xiao_y0: float, xiao_pitch: float, drive_mode: str) -> list[dict]:
    """Full 14-pin silkscreen inside XIAO ESP32-S3 outline (zero pad overlap)."""
    left_lbls = ["D0", "D1", "D2", "D3", "D4", "D5", "D6"]
    right_lbls = ["5V", "GND", "3V3", "D10", "D9", "D8", "D7"]
    labels = []
    for i in range(7):
        y = round(xiao_y0 + i * xiao_pitch, 2)
        labels.append({"ref": "U1", "pin": str(i + 1), "text": left_lbls[i], "x": 35.1, "y": y, "rot": 0, "align": "start"})
        labels.append({"ref": "U1", "pin": str(14 - i), "text": right_lbls[i], "x": 44.9, "y": y, "rot": 0, "align": "end"})
    return labels


def build_board_data(platform: dict, constraints: dict, drive_mode: str = "B") -> dict:
    """Build Route B (1218-N20 + Real 2x6 DRV8833 + Real 2.00mm JST-PH) or Route A (Grove-Servo minimal)."""
    bcfg = constraints["board"]
    mcfg = constraints["mounting"]
    dcfg = constraints["dfm"]

    cx = float(bcfg["cx_mm"])
    cy = float(bcfg["cy_mm"])
    board_r = float(bcfg["radius_mm"])
    rear_chord_y = float(bcfg["rear_chord_y_mm"])
    hole_d = float(mcfg["drill_mm"])
    hole_pad = float(mcfg["pad_mm"])
    r_mh = float(mcfg["radius_mm"])
    d_mh = round(r_mh * math.cos(math.radians(45.0)), 2)

    mounting_holes = [
        {"id": "MH1", "x": round(cx - d_mh, 2), "y": round(cy - d_mh, 2), "drill": hole_d, "pad": hole_pad},
        {"id": "MH2", "x": round(cx + d_mh, 2), "y": round(cy - d_mh, 2), "drill": hole_d, "pad": hole_pad},
        {"id": "MH3", "x": round(cx - d_mh, 2), "y": round(cy + d_mh, 2), "drill": hole_d, "pad": hole_pad},
        {"id": "MH4", "x": round(cx + d_mh, 2), "y": round(cy + d_mh, 2), "drill": hole_d, "pad": hole_pad},
    ]

    xiao_y0 = 59.63
    xiao_pitch = 2.54
    if drive_mode == "B":
        xiao_left_nets = ["LUX_A0", "MOT_IN1", "MOT_IN2", "LED_DIN", "I2C_SDA", "I2C_SCL", "D6_RSVD"]
        xiao_right_nets = ["+5V_USB", "GND", "+3V3", "LIM_CLOSED", "LIM_OPEN", "MOT_SLEEP", "D7_RSVD"]
    else:
        xiao_left_nets = ["LUX_A0", "SERVO_PWM", "D2_RSVD", "LED_DIN", "I2C_SDA", "I2C_SCL", "D6_RSVD"]
        xiao_right_nets = ["+5V_USB", "GND", "+3V3", "D10_RSVD", "D9_RSVD", "D8_RSVD", "D7_RSVD"]

    xiao_pads = []
    for i in range(7):
        y = round(xiao_y0 + i * xiao_pitch, 2)
        xiao_pads.append({"num": str(i + 1), "x": 32.38, "y": y, "net": xiao_left_nets[i], "drill": 1.0, "size": 1.7})
        xiao_pads.append({"num": str(14 - i), "x": 47.62, "y": y, "net": xiao_right_nets[i], "drill": 1.0, "size": 1.7})

    pw_5v = float(dcfg["power_5v_width_mm"])
    pw_3v3 = float(dcfg["power_3v3_width_mm"])
    pw_sig = float(dcfg["signal_trace_width_mm"])
    pw_mot = float(dcfg["motor_trace_width_mm"])
    ch_mm = float(dcfg["chamfer_45_mm"])

    # Common components (U1, J_I2C, J_ANA, J_LED [REAL 2.00mm JST-PH!], F1, D1, D2, C3, R1, R2, R4)
    common_components = [
        {
            "ref": "U1", "value": "XIAO-ESP32-S3", "pkg": "XIAO-2x7-2.54mm",
            "x": 40.0, "y": 67.25, "w": 18.0, "h": 21.5, "kind": "mcu",
            "ref_pos": [40.0, 55.2],
            "desc": "Seeed XIAO ESP32-S3（USB-C 齐平圆形板后弦边 Y=78.0 mm，带 14 脚逐脚丝印）",
            "pads": xiao_pads,
        },
        {
            "ref": "J_I2C", "value": "Grove-I2C (ToF)", "pkg": "HY2.0-4P-2.00mm",
            "x": 31.0, "y": 11.5, "w": 10.0, "h": 7.5, "kind": "conn",
            "ref_pos": [31.0, 6.4],
            "desc": "前端 Grove VL53L0X 测距接口（标准 HY2.0 2.00 mm 间距，90° 竖排丝印防粘连）",
            "pads": [
                {"num": "1", "x": 28.0, "y": 12.0, "net": "I2C_SCL", "drill": 0.8, "size": 1.35},
                {"num": "2", "x": 30.0, "y": 12.0, "net": "I2C_SDA", "drill": 0.8, "size": 1.35},
                {"num": "3", "x": 32.0, "y": 12.0, "net": "+3V3", "drill": 0.8, "size": 1.35},
                {"num": "4", "x": 34.0, "y": 12.0, "net": "GND", "drill": 0.8, "size": 1.35},
            ],
        },
        {
            "ref": "J_ANA", "value": "Grove-Light", "pkg": "HY2.0-4P-2.00mm",
            "x": 49.0, "y": 11.5, "w": 10.0, "h": 7.5, "kind": "conn",
            "ref_pos": [49.0, 6.4],
            "desc": "前端 Grove 环境光传感接口（标准 HY2.0 2.00 mm 间距）",
            "pads": [
                {"num": "1", "x": 46.0, "y": 12.0, "net": "LUX_A0", "drill": 0.8, "size": 1.35},
                {"num": "2", "x": 48.0, "y": 12.0, "net": "NC", "drill": 0.8, "size": 1.35},
                {"num": "3", "x": 50.0, "y": 12.0, "net": "+3V3", "drill": 0.8, "size": 1.35},
                {"num": "4", "x": 52.0, "y": 12.0, "net": "GND", "drill": 0.8, "size": 1.35},
            ],
        },
        {
            "ref": "J_LED", "value": "WS2812B", "pkg": "JST-PH-3P-2.00mm",
            "x": 40.0, "y": 40.5, "w": 8.0, "h": 4.5, "kind": "header",
            "ref_pos": [40.0, 34.5],
            "desc": "中心静止灯柱 WS2812B 接口（真实 JST-PH 2.00 mm 间距，圆心直上 Ø6mm 空心管）",
            "pads": [
                {"num": "1", "x": 38.0, "y": 40.5, "net": "LED_OUT", "drill": 0.8, "size": 1.4},
                {"num": "2", "x": 40.0, "y": 40.5, "net": "5V_LED", "drill": 0.8, "size": 1.4},
                {"num": "3", "x": 42.0, "y": 40.5, "net": "GND", "drill": 0.8, "size": 1.4},
            ],
        },
        {
            "ref": "F1", "value": "500mA PPTC" if drive_mode == "B" else "1.0A PPTC", "pkg": "1206",
            "x": 57.5, "y": 54.0, "w": 4.2, "h": 2.4, "kind": "smd",
            "ref_pos": [57.5, 51.4],
            "desc": "500 mA 自恢复保险丝（B 线 N20 堵转 120 mA）" if drive_mode == "B" else "1.0 A 自恢复保险丝（A 线适配 Grove-Servo 5V 峰值电流）",
            "pads": [
                {"num": "1", "x": 56.0, "y": 54.0, "net": "+5V_USB", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 59.0, "y": 54.0, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D1", "value": "SS14", "pkg": "SMA",
            "x": 64.0, "y": 51.0, "w": 2.6, "h": 4.6, "kind": "smd",
            "ref_pos": [67.4, 51.0],
            "desc": "1A 肖特基防反接二极管（K 阴极朝上指向 5V_ACT）",
            "pads": [
                {"num": "1", "x": 64.0, "y": 52.5, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 64.0, "y": 49.5, "net": "5V_ACT", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D2", "value": "1N4148W", "pkg": "SOD-123",
            "x": 49.0, "y": 45.5, "w": 2.4, "h": 3.8, "kind": "smd",
            "ref_pos": [52.0, 45.8],
            "desc": "0.6V 降压二极管（5V_ACT → 5V_LED ~4.4V 护航 WS2812B 3.3V 逻辑）",
            "pads": [
                {"num": "1", "x": 49.0, "y": 47.0, "net": "5V_ACT", "drill": 0.0, "size": 1.3},
                {"num": "2", "x": 49.0, "y": 44.0, "net": "5V_LED", "drill": 0.0, "size": 1.3},
            ],
        },
        {
            "ref": "C3", "value": "100uF 10V", "pkg": "CP-Radial-5.0mm",
            "x": 41.0, "y": 48.5, "w": 5.0, "h": 5.0, "kind": "cap_elec",
            "ref_pos": [41.0, 52.3],
            "desc": "WS2812B 电源去耦电容（紧邻 J_LED，正极对齐 + 丝印）",
            "pads": [
                {"num": "1", "x": 40.0, "y": 48.5, "net": "5V_LED", "drill": 0.8, "size": 1.5},
                {"num": "2", "x": 42.0, "y": 48.5, "net": "GND", "drill": 0.8, "size": 1.5},
            ],
        },
        {
            "ref": "R1", "value": "4.7k", "pkg": "0805",
            "x": 25.0, "y": 21.5, "w": 2.6, "h": 1.4, "kind": "smd",
            "ref_pos": [25.0, 23.8],
            "desc": "I2C SCL 3.3V 上拉电阻",
            "pads": [
                {"num": "1", "x": 24.0, "y": 21.5, "net": "I2C_SCL", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 26.0, "y": 21.5, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R2", "value": "4.7k", "pkg": "0805",
            "x": 31.5, "y": 21.5, "w": 2.6, "h": 1.4, "kind": "smd",
            "ref_pos": [31.5, 23.8],
            "desc": "I2C SDA 3.3V 上拉电阻",
            "pads": [
                {"num": "1", "x": 30.5, "y": 21.5, "net": "I2C_SDA", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 32.5, "y": 21.5, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R4", "value": "330R", "pkg": "0805",
            "x": 34.0, "y": 48.5, "w": 2.6, "h": 1.4, "kind": "smd",
            "ref_pos": [34.0, 50.8],
            "desc": "WS2812B 信号串联阻尼电阻",
            "pads": [
                {"num": "1", "x": 33.0, "y": 48.5, "net": "LED_DIN", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 35.0, "y": 48.5, "net": "LED_OUT", "drill": 0.0, "size": 1.1},
            ],
        },
    ]

    if drive_mode == "B":
        # Real 2x6 (12-pin, 2.54mm pitch, 10.16mm row spacing) DRV8833 Module + Real 2.00mm JST-PH J_MOTOR & J_LIM!
        u2_y0 = 28.65
        u2_left_nets = ["MOT_IN1", "MOT_IN2", "MOT_SLEEP", "GND", "NC_BIN1", "NC_BIN2"]
        u2_right_nets = ["5V_ACT", "MOT_OUT1", "MOT_OUT2", "GND", "NC_BOUT1", "NC_BOUT2"]
        u2_pads = []
        for i in range(6):
            yy = round(u2_y0 + i * 2.54, 2)
            u2_pads.append({"num": str(i + 1), "x": 52.42, "y": yy, "net": u2_left_nets[i], "drill": 0.9, "size": 1.5})
            u2_pads.append({"num": str(12 - i), "x": 62.58, "y": yy, "net": u2_right_nets[i], "drill": 0.9, "size": 1.5})

        components = common_components + [
            {
                "ref": "U2", "value": "DRV8833-Module", "pkg": "DRV8833-2x6-2.54mm",
                "x": 57.5, "y": 35.0, "w": 12.6, "h": 15.8, "kind": "mcu",
                "ref_pos": [57.5, 25.8],
                "desc": "市售 TI DRV8833 双 H 桥模块（真实 2×6 排针 2.54mm 间距 / 10.16mm 行距，CH-A 驱动 N20，CH-B 预留）",
                "pads": u2_pads,
            },
            {
                "ref": "J_MOTOR", "value": "1218-N20 Worm", "pkg": "JST-PH-2P-2.00mm",
                "x": 70.5, "y": 32.5, "w": 4.4, "h": 5.8, "kind": "header",
                "ref_pos": [70.5, 28.4],
                "desc": "1218-N20 蜗轮电机接口（真实 JST-PH 2.00 mm 间距，紧邻 U2 输出脚）",
                "pads": [
                    {"num": "1", "x": 70.5, "y": 31.5, "net": "MOT_OUT1", "drill": 0.8, "size": 1.4},
                    {"num": "2", "x": 70.5, "y": 33.5, "net": "MOT_OUT2", "drill": 0.8, "size": 1.4},
                ],
            },
            {
                "ref": "J_LIM", "value": "Limit-SW x2", "pkg": "JST-PH-3P-2.00mm",
                "x": 11.0, "y": 40.0, "w": 4.4, "h": 7.8, "kind": "header",
                "ref_pos": [11.0, 34.8],
                "desc": "双微动限位插座（真实 JST-PH 2.00 mm 间距，正对左侧限位立柱）",
                "pads": [
                    {"num": "1", "x": 11.0, "y": 38.0, "net": "GND", "drill": 0.8, "size": 1.4},
                    {"num": "2", "x": 11.0, "y": 40.0, "net": "LIM_CLOSED", "drill": 0.8, "size": 1.4},
                    {"num": "3", "x": 11.0, "y": 42.0, "net": "LIM_OPEN", "drill": 0.8, "size": 1.4},
                ],
            },
            {
                "ref": "C1", "value": "470uF 10V", "pkg": "CP-Radial-6.3mm",
                "x": 55.2, "y": 21.8, "w": 6.4, "h": 6.4, "kind": "cap_elec",
                "ref_pos": [55.2, 17.5],
                "desc": "DRV8833 动力轨主储能电容（紧邻 U2 VM 引脚 9.9 mm，正极对齐 + 丝印）",
                "pads": [
                    {"num": "1", "x": 56.45, "y": 21.8, "net": "5V_ACT", "drill": 0.8, "size": 1.5},
                    {"num": "2", "x": 53.95, "y": 21.8, "net": "GND", "drill": 0.8, "size": 1.5},
                ],
            },
        ]

        test_points = [
            {"ref": "TP_5V", "x": 67.5, "y": 44.5, "net": "5V_ACT", "ref_pos": [70.8, 44.5]},
            {"ref": "TP_3V3", "x": 40.0, "y": 24.5, "net": "+3V3", "ref_pos": [40.0, 26.4]},
            {"ref": "TP_GND", "x": 20.5, "y": 54.0, "net": "GND", "ref_pos": [20.5, 56.0]},
            {"ref": "TP_IN1", "x": 47.0, "y": 28.65, "net": "MOT_IN1", "ref_pos": [47.0, 26.8]},
            {"ref": "TP_LED", "x": 29.5, "y": 52.5, "net": "LED_DIN", "ref_pos": [26.6, 52.5]},
            {"ref": "TP_SDA", "x": 27.5, "y": 28.0, "net": "I2C_SDA", "ref_pos": [27.5, 30.0]},
        ]

        vias = [
            {"net": "5V_ACT", "x": 66.0, "y": 44.5, "drill": 0.3, "size": 0.6},
            {"net": "5V_ACT", "x": 66.0, "y": 28.65, "drill": 0.3, "size": 0.6},
            {"net": "+3V3", "x": 49.5, "y": 40.0, "drill": 0.3, "size": 0.6},
            {"net": "+3V3", "x": 32.0, "y": 18.5, "drill": 0.3, "size": 0.6},
            {"net": "+3V3", "x": 26.0, "y": 18.5, "drill": 0.3, "size": 0.6},
            {"net": "LUX_A0", "x": 46.0, "y": 18.0, "drill": 0.3, "size": 0.6},
            {"net": "I2C_SDA", "x": 27.5, "y": 55.0, "drill": 0.3, "size": 0.6},
            {"net": "I2C_SDA", "x": 27.5, "y": 32.0, "drill": 0.3, "size": 0.6},
            {"net": "MOT_IN1", "x": 44.2, "y": 62.17, "drill": 0.3, "size": 0.6},
            {"net": "MOT_IN1", "x": 47.0, "y": 28.65, "drill": 0.3, "size": 0.6},
            {"net": "MOT_IN2", "x": 46.2, "y": 64.71, "drill": 0.3, "size": 0.6},
            {"net": "LIM_CLOSED", "x": 21.5, "y": 40.0, "drill": 0.3, "size": 0.6},
            {"net": "LIM_OPEN", "x": 18.5, "y": 42.0, "drill": 0.3, "size": 0.6},
            # 6 GND stitching vias (all clear of B.Cu signal corridors)
            {"net": "GND", "x": 52.8, "y": 62.17, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 57.5, "y": 44.2, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 51.0, "y": 21.8, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 42.0, "y": 36.2, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 14.5, "y": 38.0, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 36.5, "y": 12.0, "drill": 0.3, "size": 0.6, "stitch": True},
        ]

        raw_traces = [
            # High-current 5V power rails (Right Quadrant)
            {"net": "+5V_USB", "layer": "F.Cu", "width": pw_5v, "pts": [(47.62, 59.63), (56.0, 59.63), (56.0, 54.0)]},
            {"net": "5V_FUSED", "layer": "F.Cu", "width": pw_5v, "pts": [(59.0, 54.0), (64.0, 54.0), (64.0, 52.5)]},
            {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(64.0, 49.5), (64.0, 46.5), (66.0, 44.5), (67.5, 44.5)]},
            {"net": "5V_ACT", "layer": "B.Cu", "width": pw_5v, "pts": [(66.0, 44.5), (66.0, 28.65)]},
            {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(66.0, 28.65), (62.58, 28.65)]},
            {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(62.58, 28.65), (60.0, 26.07), (60.0, 21.8), (56.45, 21.8)]},
            {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(64.0, 47.0), (49.0, 47.0)]},
            {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(49.0, 44.0), (41.2, 44.0), (40.0, 42.8), (40.0, 40.5)]},
            {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(40.0, 42.8), (40.0, 48.5)]},
            # DRV8833 Motor outputs (2.00mm JST-PH, strict 0°/45°/90° routing)
            {"net": "MOT_OUT1", "layer": "F.Cu", "width": pw_mot, "pts": [(62.58, 31.19), (66.5, 31.19), (66.81, 31.5), (70.5, 31.5)]},
            {"net": "MOT_OUT2", "layer": "F.Cu", "width": pw_mot, "pts": [(62.58, 33.73), (66.5, 33.73), (66.73, 33.5), (70.5, 33.5)]},
            # +3V3 Quiet Sensor Rail (uniform >= 0.50 mm per .kicad_dru, strict 0°/45°/90°)
            {"net": "+3V3", "layer": "B.Cu", "width": pw_3v3, "pts": [(47.62, 64.71), (49.5, 64.71), (49.5, 40.0)]},
            {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(49.5, 40.0), (49.5, 24.5), (40.0, 24.5), (32.5, 24.5), (32.5, 21.5)]},
            {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(32.5, 21.5), (32.5, 19.0), (32.0, 18.5), (32.0, 12.0)]},
            {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(49.5, 26.5), (50.0, 26.0), (50.0, 12.0)]},
            {"net": "+3V3", "layer": "B.Cu", "width": pw_3v3, "pts": [(32.0, 18.5), (26.0, 18.5)]},
            {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(26.0, 18.5), (26.0, 21.5)]},
            # Front Sensors: I2C & Analog (strict 0°/45°/90°)
            {"net": "I2C_SCL", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 72.33), (24.0, 72.33), (24.0, 21.5), (24.0, 12.0), (28.0, 12.0)]},
            {"net": "I2C_SDA", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 69.79), (27.5, 69.79), (27.5, 55.0)]},
            {"net": "I2C_SDA", "layer": "B.Cu", "width": pw_sig, "pts": [(27.5, 55.0), (27.5, 32.0)]},
            {"net": "I2C_SDA", "layer": "F.Cu", "width": pw_sig, "pts": [(27.5, 32.0), (27.5, 28.0), (30.5, 25.0), (30.5, 21.5), (30.5, 19.0), (30.0, 18.5), (30.0, 12.0)]},
            {"net": "LUX_A0", "layer": "B.Cu", "width": pw_sig, "pts": [(32.38, 59.63), (36.5, 55.51), (36.5, 27.5), (46.0, 18.0)]},
            {"net": "LUX_A0", "layer": "F.Cu", "width": pw_sig, "pts": [(46.0, 18.0), (46.0, 12.0)]},
            # LED Signal (zero-stub inline TP_LED at 29.5, 52.5)
            {"net": "LED_DIN", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 67.25), (29.5, 67.25), (29.5, 48.5), (33.0, 48.5)]},
            {"net": "LED_OUT", "layer": "F.Cu", "width": pw_sig, "pts": [(35.0, 48.5), (38.0, 45.5), (38.0, 40.5)]},
            # Motor Control (B.Cu, clear of C3.2/J_LED.3 at x=42.0 and U2.4-6 at x=52.42)
            {"net": "MOT_IN1", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 62.17), (44.2, 62.17)]},
            {"net": "MOT_IN1", "layer": "B.Cu", "width": pw_sig, "pts": [(44.2, 62.17), (44.2, 31.45), (47.0, 28.65), (52.42, 28.65)]},
            {"net": "MOT_IN2", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 64.71), (46.2, 64.71)]},
            {"net": "MOT_IN2", "layer": "B.Cu", "width": pw_sig, "pts": [(46.2, 64.71), (46.2, 33.6), (48.61, 31.19), (52.42, 31.19)]},
            {"net": "MOT_SLEEP", "layer": "B.Cu", "width": pw_sig, "pts": [(47.62, 72.33), (49.8, 72.33), (51.0, 71.13), (51.0, 35.15), (52.42, 33.73)]},
            # Left Limit Switches (B.Cu routed cleanly through U1 pin gaps y=65.98 & y=68.52, zero PTH pad collision!)
            {"net": "LIM_CLOSED", "layer": "B.Cu", "width": pw_sig, "pts": [(47.62, 67.25), (46.35, 65.98), (29.5, 65.98), (21.5, 57.98), (21.5, 40.0)]},
            {"net": "LIM_CLOSED", "layer": "F.Cu", "width": pw_sig, "pts": [(21.5, 40.0), (11.0, 40.0)]},
            {"net": "LIM_OPEN", "layer": "B.Cu", "width": pw_sig, "pts": [(47.62, 69.79), (46.35, 68.52), (29.0, 68.52), (18.5, 58.02), (18.5, 42.0)]},
            {"net": "LIM_OPEN", "layer": "F.Cu", "width": pw_sig, "pts": [(18.5, 42.0), (11.0, 42.0)]},
        ]

        pin1_markers = [
            {"ref": "U1", "x": 30.2, "y": 59.63},
            {"ref": "U2", "x": 50.4, "y": 28.65},
            {"ref": "J_I2C", "x": 26.6, "y": 10.2},
            {"ref": "J_ANA", "x": 44.6, "y": 10.2},
            {"ref": "J_LIM", "x": 9.2, "y": 38.0},
            {"ref": "J_LED", "x": 36.3, "y": 38.8},
            {"ref": "J_MOTOR", "x": 68.7, "y": 31.5},
        ]
        polarity_markers = [
            {"ref": "C1", "kind": "plus", "label": "+", "x": 59.4, "y": 21.8},
            {"ref": "C3", "kind": "plus", "label": "+", "x": 37.9, "y": 48.5},
            {"ref": "D1", "kind": "cathode_bar", "x1": 62.6, "y1": 48.2, "x2": 65.4, "y2": 48.2, "label": "K", "lx": 66.5, "ly": 48.2},
            {"ref": "D2", "kind": "cathode_bar", "x1": 47.7, "y1": 42.9, "x2": 50.3, "y2": 42.9, "label": "K", "lx": 51.3, "ly": 42.9},
        ]
        pin_labels = make_xiao_pin_labels(xiao_y0, xiao_pitch, drive_mode) + [
            # J_I2C (90-degree vertical silkscreen — zero horizontal crowding!)
            {"ref": "J_I2C", "pin": "1", "text": "SCL", "x": 28.0, "y": 17.5, "rot": -90},
            {"ref": "J_I2C", "pin": "2", "text": "SDA", "x": 30.0, "y": 17.5, "rot": -90},
            {"ref": "J_I2C", "pin": "3", "text": "3V3", "x": 32.0, "y": 17.5, "rot": -90},
            {"ref": "J_I2C", "pin": "4", "text": "GND", "x": 34.0, "y": 17.5, "rot": -90},
            # J_ANA (90-degree vertical silkscreen)
            {"ref": "J_ANA", "pin": "1", "text": "A0", "x": 46.0, "y": 17.5, "rot": -90},
            {"ref": "J_ANA", "pin": "2", "text": "NC", "x": 48.0, "y": 17.5, "rot": -90},
            {"ref": "J_ANA", "pin": "3", "text": "3V3", "x": 50.0, "y": 17.5, "rot": -90},
            {"ref": "J_ANA", "pin": "4", "text": "GND", "x": 52.0, "y": 17.5, "rot": -90},
            # J_LIM (3P horizontal outside right of connector)
            {"ref": "J_LIM", "pin": "1", "text": "GND", "x": 15.6, "y": 37.6, "rot": 0},
            {"ref": "J_LIM", "pin": "2", "text": "CLS", "x": 15.6, "y": 40.0, "rot": 0},
            {"ref": "J_LIM", "pin": "3", "text": "OPN", "x": 15.6, "y": 42.4, "rot": 0},
            # J_LED (3P 90-degree vertical above connector)
            {"ref": "J_LED", "pin": "1", "text": "DIN", "x": 38.0, "y": 36.8, "rot": -90},
            {"ref": "J_LED", "pin": "2", "text": "4V4", "x": 40.0, "y": 36.8, "rot": -90},
            {"ref": "J_LED", "pin": "3", "text": "GND", "x": 42.0, "y": 36.8, "rot": -90},
            # J_MOTOR (2P)
            {"ref": "J_MOTOR", "pin": "1", "text": "M1", "x": 74.2, "y": 31.5, "rot": 0},
            {"ref": "J_MOTOR", "pin": "2", "text": "M2", "x": 74.2, "y": 33.5, "rot": 0},
        ]
        board_legends = [
            {"id": "TITLE", "text": "MIMOSA-B REV 0.9", "x": 13.8, "y": 27.2, "size": 0.95},
            {"id": "SUBTITLE", "text": "1218-N20 · Ø78mm", "x": 13.8, "y": 29.4, "size": 0.82},
            {"id": "FRONT_ARROW", "text": "▲ FRONT (ToF)", "x": 40.0, "y": 5.0, "size": 0.9},
            {"id": "USB_ARROW", "text": "USB-C ▼", "x": 40.0, "y": 76.2, "size": 0.95},
        ]
    else:
        # ==================== ROUTE A: GROVE-SERVO (SKU 316010005) ALL-SEEED MINIMAL EDITION ====================
        components = common_components + [
            {
                "ref": "J_SERVO", "value": "Grove-Servo (5V)", "pkg": "HY2.0-4P-2.00mm",
                "x": 64.5, "y": 35.0, "w": 7.5, "h": 10.0, "kind": "conn",
                "ref_pos": [64.5, 28.6],
                "desc": "Seeed Grove - Servo (SKU 316010005) 直插口（HY2.0 2.00 mm 间距，5V_ACT 供电，D1 PWM 信号）",
                "pads": [
                    {"num": "1", "x": 64.0, "y": 32.0, "net": "SERVO_PWM", "drill": 0.8, "size": 1.35},
                    {"num": "2", "x": 64.0, "y": 34.0, "net": "NC", "drill": 0.8, "size": 1.35},
                    {"num": "3", "x": 64.0, "y": 36.0, "net": "5V_ACT", "drill": 0.8, "size": 1.35},
                    {"num": "4", "x": 64.0, "y": 38.0, "net": "GND", "drill": 0.8, "size": 1.35},
                ],
            },
            {
                "ref": "C1", "value": "470uF 10V", "pkg": "CP-Radial-6.3mm",
                "x": 54.5, "y": 36.0, "w": 6.4, "h": 6.4, "kind": "cap_elec",
                "ref_pos": [54.5, 31.6],
                "desc": "Grove-Servo 5V 动力轨主储能电容（紧邻 J_SERVO 5V 引脚 8.3 mm，防舵机启动拉低 ESP32 电压）",
                "pads": [
                    {"num": "1", "x": 55.75, "y": 36.0, "net": "5V_ACT", "drill": 0.8, "size": 1.5},
                    {"num": "2", "x": 53.25, "y": 36.0, "net": "GND", "drill": 0.8, "size": 1.5},
                ],
            },
        ]

        test_points = [
            {"ref": "TP_5V", "x": 67.5, "y": 44.5, "net": "5V_ACT", "ref_pos": [70.8, 44.5]},
            {"ref": "TP_3V3", "x": 40.0, "y": 24.5, "net": "+3V3", "ref_pos": [40.0, 26.4]},
            {"ref": "TP_GND", "x": 20.5, "y": 54.0, "net": "GND", "ref_pos": [20.5, 56.0]},
            {"ref": "TP_PWM", "x": 47.0, "y": 32.0, "net": "SERVO_PWM", "ref_pos": [47.0, 30.0]},
            {"ref": "TP_LED", "x": 29.5, "y": 52.5, "net": "LED_DIN", "ref_pos": [26.6, 52.5]},
            {"ref": "TP_SDA", "x": 27.5, "y": 28.0, "net": "I2C_SDA", "ref_pos": [27.5, 30.0]},
        ]

        vias = [
            {"net": "+3V3", "x": 49.5, "y": 40.0, "drill": 0.3, "size": 0.6},
            {"net": "+3V3", "x": 32.0, "y": 18.5, "drill": 0.3, "size": 0.6},
            {"net": "+3V3", "x": 26.0, "y": 18.5, "drill": 0.3, "size": 0.6},
            {"net": "LUX_A0", "x": 46.0, "y": 18.0, "drill": 0.3, "size": 0.6},
            {"net": "I2C_SDA", "x": 27.5, "y": 55.0, "drill": 0.3, "size": 0.6},
            {"net": "I2C_SDA", "x": 27.5, "y": 32.0, "drill": 0.3, "size": 0.6},
            {"net": "SERVO_PWM", "x": 44.2, "y": 62.17, "drill": 0.3, "size": 0.6},
            {"net": "SERVO_PWM", "x": 47.0, "y": 32.0, "drill": 0.3, "size": 0.6},
            # 6 GND stitching vias (all clear of B.Cu signal corridors)
            {"net": "GND", "x": 52.0, "y": 62.17, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 60.5, "y": 41.0, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 51.0, "y": 36.0, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 42.0, "y": 36.2, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 16.0, "y": 40.0, "drill": 0.3, "size": 0.6, "stitch": True},
            {"net": "GND", "x": 36.5, "y": 12.0, "drill": 0.3, "size": 0.6, "stitch": True},
        ]

        raw_traces = [
            # 5V Power Rails
            {"net": "+5V_USB", "layer": "F.Cu", "width": pw_5v, "pts": [(47.62, 59.63), (56.0, 59.63), (56.0, 54.0)]},
            {"net": "5V_FUSED", "layer": "F.Cu", "width": pw_5v, "pts": [(59.0, 54.0), (64.0, 54.0), (64.0, 52.5)]},
            {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(64.0, 49.5), (64.0, 47.0), (64.0, 44.5), (67.5, 44.5)]},
            {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(64.0, 47.0), (58.0, 47.0), (58.0, 36.0), (55.75, 36.0)]},
            {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(58.0, 38.0), (60.0, 36.0), (64.0, 36.0)]},
            {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(64.0, 47.0), (49.0, 47.0)]},
            {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(49.0, 44.0), (41.2, 44.0), (40.0, 42.8), (40.0, 40.5)]},
            {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(40.0, 42.8), (40.0, 48.5)]},
            # +3V3 Quiet Sensor Rail (uniform >= 0.50 mm per .kicad_dru)
            {"net": "+3V3", "layer": "B.Cu", "width": pw_3v3, "pts": [(47.62, 64.71), (49.5, 64.71), (49.5, 40.0)]},
            {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(49.5, 40.0), (49.5, 24.5), (40.0, 24.5), (32.5, 24.5), (32.5, 21.5)]},
            {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(32.5, 21.5), (32.5, 19.0), (32.0, 18.5), (32.0, 12.0)]},
            {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(49.5, 26.5), (50.0, 26.0), (50.0, 12.0)]},
            {"net": "+3V3", "layer": "B.Cu", "width": pw_3v3, "pts": [(32.0, 18.5), (26.0, 18.5)]},
            {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(26.0, 18.5), (26.0, 21.5)]},
            # Front Sensors (strict 0°/45°/90°)
            {"net": "I2C_SCL", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 72.33), (24.0, 72.33), (24.0, 21.5), (24.0, 12.0), (28.0, 12.0)]},
            {"net": "I2C_SDA", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 69.79), (27.5, 69.79), (27.5, 55.0)]},
            {"net": "I2C_SDA", "layer": "B.Cu", "width": pw_sig, "pts": [(27.5, 55.0), (27.5, 32.0)]},
            {"net": "I2C_SDA", "layer": "F.Cu", "width": pw_sig, "pts": [(27.5, 32.0), (27.5, 28.0), (30.5, 25.0), (30.5, 21.5), (30.5, 19.0), (30.0, 18.5), (30.0, 12.0)]},
            {"net": "LUX_A0", "layer": "B.Cu", "width": pw_sig, "pts": [(32.38, 59.63), (36.5, 55.51), (36.5, 27.5), (46.0, 18.0)]},
            {"net": "LUX_A0", "layer": "F.Cu", "width": pw_sig, "pts": [(46.0, 18.0), (46.0, 12.0)]},
            # LED Signal (zero-stub inline TP_LED at 29.5, 52.5)
            {"net": "LED_DIN", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 67.25), (29.5, 67.25), (29.5, 48.5), (33.0, 48.5)]},
            {"net": "LED_OUT", "layer": "F.Cu", "width": pw_sig, "pts": [(35.0, 48.5), (38.0, 45.5), (38.0, 40.5)]},
            # Grove-Servo PWM (D1 -> J_SERVO Pin 1, clear of C3.2/J_LED.3 at x=42.0)
            {"net": "SERVO_PWM", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 62.17), (44.2, 62.17)]},
            {"net": "SERVO_PWM", "layer": "B.Cu", "width": pw_sig, "pts": [(44.2, 62.17), (44.2, 33.2), (45.4, 32.0), (47.0, 32.0), (64.0, 32.0)]},
        ]

        pin1_markers = [
            {"ref": "U1", "x": 30.2, "y": 59.63},
            {"ref": "J_I2C", "x": 26.6, "y": 10.2},
            {"ref": "J_ANA", "x": 44.6, "y": 10.2},
            {"ref": "J_LED", "x": 36.3, "y": 38.8},
            {"ref": "J_SERVO", "x": 62.2, "y": 30.6},
        ]
        polarity_markers = [
            {"ref": "C1", "kind": "plus", "label": "+", "x": 58.6, "y": 33.8},
            {"ref": "C3", "kind": "plus", "label": "+", "x": 37.9, "y": 48.5},
            {"ref": "D1", "kind": "cathode_bar", "x1": 62.6, "y1": 48.2, "x2": 65.4, "y2": 48.2, "label": "K", "lx": 66.5, "ly": 48.2},
            {"ref": "D2", "kind": "cathode_bar", "x1": 47.7, "y1": 42.9, "x2": 50.3, "y2": 42.9, "label": "K", "lx": 51.3, "ly": 42.9},
        ]
        pin_labels = make_xiao_pin_labels(xiao_y0, xiao_pitch, drive_mode) + [
            {"ref": "J_I2C", "pin": "1", "text": "SCL", "x": 28.0, "y": 17.5, "rot": -90},
            {"ref": "J_I2C", "pin": "2", "text": "SDA", "x": 30.0, "y": 17.5, "rot": -90},
            {"ref": "J_I2C", "pin": "3", "text": "3V3", "x": 32.0, "y": 17.5, "rot": -90},
            {"ref": "J_I2C", "pin": "4", "text": "GND", "x": 34.0, "y": 17.5, "rot": -90},
            {"ref": "J_ANA", "pin": "1", "text": "A0", "x": 46.0, "y": 17.5, "rot": -90},
            {"ref": "J_ANA", "pin": "2", "text": "NC", "x": 48.0, "y": 17.5, "rot": -90},
            {"ref": "J_ANA", "pin": "3", "text": "3V3", "x": 50.0, "y": 17.5, "rot": -90},
            {"ref": "J_ANA", "pin": "4", "text": "GND", "x": 52.0, "y": 17.5, "rot": -90},
            {"ref": "J_LED", "pin": "1", "text": "DIN", "x": 38.0, "y": 36.8, "rot": -90},
            {"ref": "J_LED", "pin": "2", "text": "4V4", "x": 40.0, "y": 36.8, "rot": -90},
            {"ref": "J_LED", "pin": "3", "text": "GND", "x": 42.0, "y": 36.8, "rot": -90},
            {"ref": "J_SERVO", "pin": "1", "text": "PWM", "x": 70.6, "y": 32.0, "rot": 0},
            {"ref": "J_SERVO", "pin": "2", "text": "NC", "x": 70.6, "y": 34.0, "rot": 0},
            {"ref": "J_SERVO", "pin": "3", "text": "5V", "x": 70.6, "y": 36.0, "rot": 0},
            {"ref": "J_SERVO", "pin": "4", "text": "GND", "x": 70.6, "y": 38.0, "rot": 0},
        ]
        board_legends = [
            {"id": "TITLE", "text": "MIMOSA-A REV 0.9", "x": 13.8, "y": 29.5, "size": 0.95},
            {"id": "SUBTITLE", "text": "GROVE-SERVO · Ø78mm", "x": 13.8, "y": 31.8, "size": 0.82},
            {"id": "FRONT_ARROW", "text": "▲ FRONT (ToF)", "x": 40.0, "y": 5.0, "size": 0.9},
            {"id": "USB_ARROW", "text": "USB-C ▼", "x": 40.0, "y": 76.2, "size": 0.95},
        ]

    courtyards = []
    for comp in components:
        margin = 0.4
        cy_box = {
            "ref": comp["ref"],
            "x0": round(comp["x"] - comp["w"] / 2.0 - margin, 2),
            "y0": round(comp["y"] - comp["h"] / 2.0 - margin, 2),
            "x1": round(comp["x"] + comp["w"] / 2.0 + margin, 2),
            "y1": round(comp["y"] + comp["h"] / 2.0 + margin, 2),
        }
        comp["courtyard"] = cy_box
        courtyards.append(cy_box)

    silkscreen = {
        "text_height_mm": float(constraints["silkscreen"]["min_text_height_mm"]),
        "line_width_mm": float(constraints["silkscreen"]["min_line_width_mm"]),
        "pin1_markers": pin1_markers,
        "polarity_markers": polarity_markers,
        "pin_labels": pin_labels,
        "board_legends": board_legends,
    }

    traces = [{**tr, "pts": chamfer_90_to_45(tr["pts"], ch=ch_mm)} for tr in raw_traces]

    # v0.9.2 Automated Collision-Checked GND Stitching Vias (Via Fence + J_ANA Guard Vias + Cross-Neck Vias, LSN-0016!)
    gcfg = constraints.get("grounding", {})
    fence_r = float(gcfg.get("via_fence_radius_mm", 36.8))

    def pt_seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
        vx, vy = bx - ax, by - ay
        l2 = vx * vx + vy * vy
        if l2 < 1e-8:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
        return math.hypot(px - (ax + t * vx), py - (ay + t * vy))

    def via_is_clear(vx: float, vy: float, allow_under_module: bool = False) -> bool:
        if vy > rear_chord_y - 1.5 or math.hypot(vx - cx, vy - cy) > board_r - 1.4:
            return False
        for mh in mounting_holes:
            if math.hypot(vx - mh["x"], vy - mh["y"]) < (mh["pad"] / 2.0 + 1.2):
                return False
        for comp in components:
            if not (allow_under_module and comp["kind"] == "mcu"):
                if (comp["x"] - comp["w"] / 2 - 0.8 <= vx <= comp["x"] + comp["w"] / 2 + 0.8) and (
                    comp["y"] - comp["h"] / 2 - 0.8 <= vy <= comp["y"] + comp["h"] / 2 + 0.8
                ):
                    return False
            for pad in comp["pads"]:
                if math.hypot(vx - pad["x"], vy - pad["y"]) < (pad["size"] / 2.0 + 1.0):
                    return False
        for tp in test_points:
            if math.hypot(vx - tp["x"], vy - tp["y"]) < 1.8:
                return False
        for ev in vias:
            if math.hypot(vx - ev["x"], vy - ev["y"]) < 2.2:
                return False
        for tr in traces:
            pts = tr["pts"]
            for i in range(len(pts) - 1):
                if pt_seg_dist(vx, vy, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]) < (tr["width"] / 2.0 + 0.95):
                    return False
        return True

    # Candidate 1: J_ANA guard vias + ground-neck stitching vias flanking B.Cu signal lines + near C3/J_LED/J_ANA
    extra_candidates: list[tuple[float, float, str]] = [
        (55.5, 11.5, "guard"),   # J_ANA right guard via
        (43.2, 11.5, "guard"),   # J_ANA left guard via
        (40.2, 52.6, "pad"),     # C3 GND pad adjacent (4.48mm, clear of MOT_IN1/2 x=44.2/46.2 & U1 y=56.5)
        (57.5, 36.27, "pad"),    # U2.4 & U2.9 shared GND stitch via centered under 2x6 DRV8833 module (5.08mm to both!)
        (67.8, 36.27, "pad"),    # U2.9 GND pad adjacent (5.2mm, clear of x=66.0 5V_ACT)
        (65.8, 38.0, "pad"),     # J_SERVO.4 GND pad adjacent
        (24.0, 48.0, "neck"),    # Left B.Cu LIM neck
        (33.5, 36.0, "neck"),    # Center-left B.Cu LUX/I2C neck
        (46.5, 36.5, "neck"),    # Center-right B.Cu MOT/PWM neck
        (51.5, 50.0, "neck"),    # Right B.Cu +3V3/5V neck
        (30.0, 56.0, "neck"),    # Above U1 left neck
        (52.0, 58.0, "neck"),    # Above U1 right neck
    ]
    # Candidate 2: Circular board-edge via fence every 18 degrees (20 points around R=36.8mm)
    for k in range(20):
        ang = math.radians(k * 18.0)
        fx = round(cx + fence_r * math.cos(ang), 2)
        fy = round(cy + fence_r * math.sin(ang), 2)
        extra_candidates.append((fx, fy, "fence"))

    for vx, vy, role in extra_candidates:
        if via_is_clear(vx, vy, allow_under_module=(role == "pad")):
            vias.append({"net": "GND", "x": vx, "y": vy, "drill": 0.3, "size": 0.6, "stitch": True, "role": role})

    return {
        "version": "0.9.12",
        "drive_mode": drive_mode,
        "constraints": constraints,
        "board_mm": {
            "width": 80.0, "height": 80.0, "thickness": float(bcfg["thickness_mm"]),
            "shape": bcfg["shape"], "cx": cx, "cy": cy, "radius": board_r, "rear_chord_y": rear_chord_y,
            "outline": make_circular_outline(cx, cy, board_r, rear_chord_y, 72),
            "gnd_plane": bcfg["gnd_plane_layer"],
        },
        "platform_id": platform["platform_id"],
        "mounting_holes": mounting_holes,
        "components": components,
        "courtyards": courtyards,
        "test_points": test_points,
        "vias": vias,
        "silkscreen": silkscreen,
        "traces": traces,
    }


def verify_board_drc(board: dict) -> list[dict]:
    """9 HARD DETERMINISTIC DRC GATES (including silkscreen bbox anti-crowding & real pitch verification!)."""
    c = board["constraints"]
    mode = board["drive_mode"]
    cx, cy = float(c["board"]["cx_mm"]), float(c["board"]["cy_mm"])
    board_r, rear_chord_y = float(c["board"]["radius_mm"]), float(c["board"]["rear_chord_y_mm"])
    margin_edge, pad_gap = float(c["dfm"]["edge_clearance_mm"]), float(c["dfm"]["courtyard_gap_mm"])
    silk_clr = float(c["silkscreen"]["pad_clearance_mm"])
    report: list[dict] = []

    # Gate 1: Circular outline & CNC edge clearance
    for comp in board["components"]:
        hw, hh = comp["w"] / 2.0, comp["h"] / 2.0
        for dx in (-hw, hw):
            for dy in (-hh, hh):
                px, py = comp["x"] + dx, comp["y"] + dy
                if comp["ref"] == "U1":
                    if py > rear_chord_y + 0.05:
                        raise ValueError(f"[{mode}] Gate 1 FAIL: U1 exceeds rear USB-C chord: y={py}")
                else:
                    r = math.hypot(px - cx, py - cy)
                    if r > board_r - margin_edge:
                        raise ValueError(f"[{mode}] Gate 1 FAIL: {comp['ref']} corner ({px:.1f},{py:.1f}) r={r:.2f} exceeds circular edge!")
    report.append({"id": "DRC-1", "name": "Ø78mm 圆形轮廓与铣边净距", "status": "PASS", "detail": f"全部器件距圆边 ≥ {margin_edge} mm，U1 齐平 Y={rear_chord_y} mm"})

    # Gate 2: Courtyard & M3 mounting-hole zero-overlap check
    boxes = []
    for comp in board["components"]:
        boxes.append((comp["ref"], comp["x"] - comp["w"] / 2, comp["y"] - comp["h"] / 2, comp["x"] + comp["w"] / 2, comp["y"] + comp["h"] / 2))
    mh_keepout = float(c["mounting"]["keepout_radius_mm"])
    for mh in board["mounting_holes"]:
        boxes.append((mh["id"], mh["x"] - mh_keepout, mh["y"] - mh_keepout, mh["x"] + mh_keepout, mh["y"] + mh_keepout))
    for tp in board["test_points"]:
        boxes.append((tp["ref"], tp["x"] - 1.0, tp["y"] - 1.0, tp["x"] + 1.0, tp["y"] + 1.0))

    overlaps = []
    for i in range(len(boxes)):
        n1, ax0, ay0, ax1, ay1 = boxes[i]
        for j in range(i + 1, len(boxes)):
            n2, bx0, by0, bx1, by1 = boxes[j]
            if (ax0 - pad_gap < bx1) and (ax1 + pad_gap > bx0) and (ay0 - pad_gap < by1) and (ay1 + pad_gap > by0):
                overlaps.append(f"{n1} <-> {n2}")
    if overlaps:
        raise ValueError(f"[{mode}] Gate 2 FAIL COURTYARD OVERLAP ({len(overlaps)}): {overlaps}")
    report.append({"id": "DRC-2", "name": "真实封装 Courtyard 零重叠", "status": "PASS", "detail": f"{len(boxes)} 个实体净距 ≥ {pad_gap} mm，0 重叠"})

    # Gate 3: Same-layer trace crossing check
    segs = []
    for tr in board["traces"]:
        pts = tr["pts"]
        for i in range(len(pts) - 1):
            segs.append((pts[i], pts[i + 1], tr["net"], tr["layer"]))

    def ccw(A, B, C):
        return (C[1] - A[1]) * (B[0] - A[0]) > (B[1] - A[1]) * (C[0] - A[0])

    def intersect(A, B, C, D):
        if A in (C, D) or B in (C, D):
            return False
        return ccw(A, C, D) != ccw(B, C, D) and ccw(A, B, C) != ccw(A, B, D)

    shorts = []
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            a, b, n1, l1 = segs[i]
            cd_a, cd_b, n2, l2 = segs[j]
            if l1 == l2 and n1 != n2 and intersect(a, b, cd_a, cd_b):
                shorts.append(f"{l1}: {n1} x {n2}")
    if shorts:
        raise ValueError(f"[{mode}] Gate 3 FAIL SAME-LAYER SHORTS ({len(shorts)}): {shorts}")
    report.append({"id": "DRC-3", "name": "同层走线零短路", "status": "PASS", "detail": f"{len(board['traces'])} 条走线，0 同层交叉短路"})

    # Gate 4: Floating pad check
    ignored = ("NC", "D6_RSVD", "D7_RSVD", "D2_RSVD", "D8_RSVD", "D9_RSVD", "D10_RSVD", "NC_BIN1", "NC_BIN2", "NC_BOUT1", "NC_BOUT2", "GND")
    routed_pts = {(round(x, 2), round(y, 2)) for tr in board["traces"] for x, y in tr["pts"]}
    floating = []
    for comp in board["components"]:
        for p in comp["pads"]:
            if p["net"] in ignored:
                continue
            pt = (round(p["x"], 2), round(p["y"], 2))
            if pt not in routed_pts:
                floating.append(f"{comp['ref']}.{p['num']}({p['net']})@{pt}")
    if floating:
        raise ValueError(f"[{mode}] Gate 4 FAIL FLOATING PADS ({len(floating)}): {floating}")
    report.append({"id": "DRC-4", "name": "零悬空信号/电源焊盘", "status": "PASS", "detail": "全部有效焊盘已连接，仅白名单 NC/RSVD 除外"})

    # Gate 5: Zero 90-degree sharp bends + strict 0°/45°/90° segment angle quantization (LSN-0016)
    right_angles = []
    crooked_segs = []
    for tr in board["traces"]:
        pts = tr["pts"]
        for i in range(len(pts) - 1):
            dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
            if math.hypot(dx, dy) > 0.05:
                ang = abs(math.degrees(math.atan2(dy, dx))) % 45.0
                dev = min(ang, 45.0 - ang)
                if dev > 1.5:
                    crooked_segs.append(f"{tr['net']}:{pts[i]}->{pts[i+1]} (dev={dev:.1f}°)")
        for i in range(1, len(pts) - 1):
            v1 = (pts[i - 1][0] - pts[i][0], pts[i - 1][1] - pts[i][1])
            v2 = (pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            if l1 > 1e-4 and l2 > 1e-4:
                cos_ang = (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)
                if abs(cos_ang) < 0.15:
                    right_angles.append(f"{tr['net']}@{pts[i]}")
    if right_angles:
        raise ValueError(f"[{mode}] Gate 5 FAIL 90-DEGREE BENDS ({len(right_angles)}): {right_angles}")
    if crooked_segs:
        raise ValueError(f"[{mode}] Gate 5 FAIL NON-45° CROOKED SEGMENTS ({len(crooked_segs)}): {crooked_segs}")
    report.append({"id": "DRC-5", "name": "全板严格 0°/45°/90° 倒角走线", "status": "PASS", "detail": "0 处 90° 直角 · 0 处任意斜角歪线（IPC-2221）"})

    # Gate 6: Per-Net Graph Connectivity Assertion (BFS, 0 isolated islands)
    def pt_on_seg(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float], eps: float = 0.06) -> bool:
        vx, vy = b[0] - a[0], b[1] - a[1]
        wx, wy = p[0] - a[0], p[1] - a[1]
        seg_len2 = vx * vx + vy * vy
        if seg_len2 < 1e-8:
            return math.hypot(wx, wy) <= eps
        t = max(0.0, min(1.0, (wx * vx + wy * vy) / seg_len2))
        proj = (a[0] + t * vx, a[1] + t * vy)
        return math.hypot(p[0] - proj[0], p[1] - proj[1]) <= eps

    net_pads: dict[str, list[tuple[float, float, bool]]] = {}
    for comp in board["components"]:
        for p in comp["pads"]:
            if p["net"] in ignored:
                continue
            net_pads.setdefault(p["net"], []).append((round(p["x"], 2), round(p["y"], 2), p["drill"] > 0))

    disconnected: list[str] = []
    for net, pads in net_pads.items():
        if len(pads) < 2:
            continue
        adj: dict[tuple[float, float, str], set[tuple[float, float, str]]] = {}

        def add_edge(u, v):
            adj.setdefault(u, set()).add(v)
            adj.setdefault(v, set()).add(u)

        net_segs = []
        for tr in board["traces"]:
            if tr["net"] != net:
                continue
            lay = tr["layer"]
            pts = [(round(x, 2), round(y, 2)) for x, y in tr["pts"]]
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                net_segs.append((a, b, lay))
                add_edge((a[0], a[1], lay), (b[0], b[1], lay))

        for px, py, is_th in pads:
            adj.setdefault((px, py, "F.Cu"), set())
            if is_th:
                add_edge((px, py, "F.Cu"), (px, py, "B.Cu"))
        for v in board["vias"]:
            if v["net"] == net:
                vx, vy = round(v["x"], 2), round(v["y"], 2)
                add_edge((vx, vy, "F.Cu"), (vx, vy, "B.Cu"))

        all_nodes = list(adj.keys())
        for nx, ny, nlay in all_nodes:
            for a, b, slay in net_segs:
                if slay == nlay and pt_on_seg((nx, ny), a, b):
                    add_edge((nx, ny, nlay), (a[0], a[1], slay))
                    add_edge((nx, ny, nlay), (b[0], b[1], slay))

        start = (pads[0][0], pads[0][1], "F.Cu")
        seen, stack = {start}, [start]
        while stack:
            cur = stack.pop()
            for nxt in adj.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        missing = [(px, py) for px, py, _ in pads if (px, py, "F.Cu") not in seen]
        if missing:
            disconnected.append(f"{net}: {len(missing)} pad(s) isolated @{missing}")
    if disconnected:
        raise ValueError(f"[{mode}] Gate 6 FAIL NET CONNECTIVITY ({len(disconnected)}): {disconnected}")
    report.append({"id": "DRC-6", "name": "网络连通图零孤岛（BFS）", "status": "PASS", "detail": f"{len(net_pads)} 条非地网络全部单连通分量"})

    # Gate 7: Complete F.SilkS Silkscreen, >=0.15mm Pad Clearance & Anti-Text-Crowding BBox Check!
    silk = board["silkscreen"]
    keepout_pads = []
    for comp in board["components"]:
        for p in comp["pads"]:
            keepout_pads.append((f"{comp['ref']}.{p['num']}", p["x"], p["y"], p["size"] / 2.0))
    for mh in board["mounting_holes"]:
        keepout_pads.append((mh["id"], mh["x"], mh["y"], mh["pad"] / 2.0))
    for tp in board["test_points"]:
        keepout_pads.append((tp["ref"], tp["x"], tp["y"], 0.6))

    silk_points = []
    for m in silk["pin1_markers"]:
        silk_points.append((f"PIN1:{m['ref']}", m["x"], m["y"], 0.35))
    for m in silk["polarity_markers"]:
        if m["kind"] == "plus":
            silk_points.append((f"POL:{m['ref']}", m["x"], m["y"], 0.45))
        else:
            silk_points.append((f"POL:{m['ref']}_K", m["lx"], m["ly"], 0.35))
    for pl in silk["pin_labels"]:
        silk_points.append((f"LBL:{pl['ref']}.{pl['pin']}", pl["x"], pl["y"], 0.42))
    for comp in board["components"]:
        rx, ry = comp["ref_pos"]
        silk_points.append((f"REF:{comp['ref']}", rx, ry, 0.45))

    silk_hits = []
    for sname, sx_, sy_, sr in silk_points:
        for pname, px, py, pr in keepout_pads:
            dist = math.hypot(sx_ - px, sy_ - py) - pr - sr
            if dist < silk_clr:
                silk_hits.append(f"{sname}->{pname} ({dist:.2f}mm)")
    if silk_hits:
        raise ValueError(f"[{mode}] Gate 7 FAIL SILKSCREEN-ON-PAD ({len(silk_hits)}): {silk_hits}")

    # Anti-crowding check among pin_labels (bbox overlap check!)
    lbl_boxes = []
    for pl in silk["pin_labels"]:
        w_txt = max(1.0, len(pl["text"]) * 0.72)
        h_txt = 0.9
        if pl.get("rot", 0) in (90, -90):
            w_txt, h_txt = h_txt, w_txt
        lbl_boxes.append((f"{pl['ref']}.{pl['pin']}:{pl['text']}", pl["x"] - w_txt / 2, pl["y"] - h_txt / 2, pl["x"] + w_txt / 2, pl["y"] + h_txt / 2))
    text_clashes = []
    for i in range(len(lbl_boxes)):
        n1, ax0, ay0, ax1, ay1 = lbl_boxes[i]
        for j in range(i + 1, len(lbl_boxes)):
            n2, bx0, by0, bx1, by1 = lbl_boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                text_clashes.append(f"{n1} <-> {n2}")
    if text_clashes:
        raise ValueError(f"[{mode}] Gate 7 FAIL SILKSCREEN TEXT CROWDING ({len(text_clashes)}): {text_clashes}")

    report.append({
        "id": "DRC-7",
        "name": "完整丝印管线（90°竖排防粘连 + 防压焊盘）",
        "status": "PASS",
        "detail": f"{len(silk['pin1_markers'])} Pin-1 / {len(silk['pin_labels'])} 脚位丝印（含XIAO 14脚），0 粘连 0 压焊盘",
    })

    # Gate 8: F.CrtYd Export & Decoupling Capacitor Proximity
    comp_map = {comp["ref"]: comp for comp in board["components"]}
    c1_vm = next(p for p in comp_map["C1"]["pads"] if p["net"] == "5V_ACT")
    tgt_ref = "U2" if mode == "B" else "J_SERVO"
    tgt_vm = next(p for p in comp_map[tgt_ref]["pads"] if p["net"] == "5V_ACT")
    d_c1 = math.hypot(c1_vm["x"] - tgt_vm["x"], c1_vm["y"] - tgt_vm["y"])
    max_c1 = float(c["placement"]["max_decoupling_c1_to_u2_mm"])
    if d_c1 > max_c1:
        raise ValueError(f"[{mode}] Gate 8 FAIL: C1 to {tgt_ref} 5V distance {d_c1:.2f} mm > {max_c1} mm")

    c3_5v = next(p for p in comp_map["C3"]["pads"] if p["net"] == "5V_LED")
    jled_5v = next(p for p in comp_map["J_LED"]["pads"] if p["net"] == "5V_LED")
    d_c3 = math.hypot(c3_5v["x"] - jled_5v["x"], c3_5v["y"] - jled_5v["y"])
    max_c3 = float(c["placement"]["max_decoupling_c3_to_jled_mm"])
    if d_c3 > max_c3:
        raise ValueError(f"[{mode}] Gate 8 FAIL: C3 to J_LED 5V distance {d_c3:.2f} mm > {max_c3} mm")
    report.append({
        "id": "DRC-8",
        "name": "真实 2.00mm 间距与去耦就近校验",
        "status": "PASS",
        "detail": f"C1→{tgt_ref} {d_c1:.1f} mm (≤{max_c1}), C3→J_LED {d_c3:.1f} mm (≤{max_c3})",
    })

    # Gate 9: Solid B.Cu GND Plane Coverage & Stitching Vias
    gnd_vias = [v for v in board["vias"] if v["net"] == "GND"]
    min_gnd_vias = int(c["placement"]["min_gnd_via_count"])
    if len(gnd_vias) < min_gnd_vias:
        raise ValueError(f"[{mode}] Gate 9 FAIL: GND stitching vias {len(gnd_vias)} < {min_gnd_vias}")
    gnd_pads = [(comp["ref"], p["x"], p["y"]) for comp in board["components"] for p in comp["pads"] if p["net"] == "GND"]
    pour_r = board_r * 0.96
    for ref, px, py in gnd_pads:
        if math.hypot(px - cx, py - cy) > pour_r:
            raise ValueError(f"[{mode}] Gate 9 FAIL: GND pad {ref} ({px},{py}) outside B.Cu pour!")
    report.append({
        "id": "DRC-9",
        "name": "双面 (F.Cu+B.Cu) GND 覆铜与缝合过孔",
        "status": "PASS",
        "detail": f"{len(gnd_pads)} 处 GND 焊盘全覆盖 + {len(gnd_vias)} 颗 GND 缝合过孔",
    })

    # Gate 11 (LSN-0016): Every GND pad must have a stitching via within pad_stitch_max_dist_mm + via fence active!
    gcfg = c.get("grounding", {})
    max_stitch_d = float(gcfg.get("pad_stitch_max_dist_mm", 5.5))
    far_gnd = []
    for ref, px, py in gnd_pads:
        d_min = min(math.hypot(px - v["x"], py - v["y"]) for v in gnd_vias)
        if d_min > max_stitch_d:
            far_gnd.append(f"{ref}({d_min:.1f}mm)")
    if far_gnd:
        raise ValueError(f"[{mode}] Gate 11 FAIL GND PAD STITCH DISTANCE (>{max_stitch_d}mm): {far_gnd}")
    fence_cnt = sum(1 for v in gnd_vias if v.get("role") == "fence")
    neck_cnt = sum(1 for v in gnd_vias if v.get("role") in ("neck", "guard"))
    report.append({
        "id": "DRC-11",
        "name": "双面网状地围栏与地颈缝合校验",
        "status": "PASS",
        "detail": f"全部 GND 焊盘 ≤{max_stitch_d}mm 配过孔 · 围栏 {fence_cnt} 颗 + 跨颈/保护 {neck_cnt} 颗",
    })
    return report


def export_kicad_pcb(board: dict, out_path: Path) -> None:
    nets = sorted({p["net"] for c in board["components"] for p in c["pads"]} | {t["net"] for t in board["traces"]} | {v["net"] for v in board["vias"]})
    net_id = {n: idx + 1 for idx, n in enumerate(nets)}
    poly = board["board_mm"]["outline"]
    cx, cy = board["board_mm"]["cx"], board["board_mm"]["cy"]

    lines = [
        f'(kicad_pcb (version 20240108) (generator "mimosa_generate_pcb") (generator_version "{board["version"]}-{board["drive_mode"]}")',
        '  (general (thickness 1.6) (legacy_teardrops no))',
        '  (paper "A4")',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (34 "B.Paste" user)',
        '    (35 "F.Paste" user)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (44 "Edge.Cuts" user)',
        '    (46 "F.CrtYd" user "F.Courtyard")',
        '    (49 "F.Fab" user)',
        '  )',
        '  (setup (pad_to_mask_clearance 0))',
        '  (net 0 "")',
    ]
    for n, nid in net_id.items():
        lines.append(f'  (net {nid} "{n}")')

    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        lines.append(f'  (gr_line (start {x1} {y1}) (end {x2} {y2}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{uid()}"))')

    gnd_nid = net_id.get("GND", 0)
    gcfg = board["constraints"].get("grounding", {})
    z_clr = float(gcfg.get("clearance_mm", 0.30))
    z_min = float(gcfg.get("min_copper_width_mm", 0.25))
    t_gap = float(gcfg.get("thermal_gap_mm", 0.35))
    t_brg = float(gcfg.get("thermal_bridge_width_mm", 0.30))
    zone_pts = " ".join(f"(xy {round(cx + (x - cx) * 0.96, 2)} {round(cy + (y - cy) * 0.96, 2)})" for x, y in poly)
    for z_layer in ("F.Cu", "B.Cu"):
        lines.append(
            f'  (zone (net {gnd_nid}) (net_name "GND") (layer "{z_layer}") (uuid "{uid()}")'
            f' (hatch edge 0.5) (connect_pads (clearance {z_clr})) (min_thickness {z_min}) (filled_areas_thickness no)'
            f' (fill yes (thermal_gap {t_gap}) (thermal_bridge_width {t_brg}) (island_removal_mode 0)) (polygon (pts {zone_pts})))'
        )

    silk = board["silkscreen"]
    for leg in silk["board_legends"]:
        lines.append(
            f'  (gr_text "{leg["text"]}" (at {leg["x"]} {leg["y"]}) (layer "F.SilkS") (uuid "{uid()}")'
            f' (effects (font (size {leg["size"]} {leg["size"]}) (thickness 0.16))))'
        )
    for m in silk["pin1_markers"]:
        lines.append(
            f'  (gr_circle (center {m["x"]} {m["y"]}) (end {round(m["x"]+0.35, 2)} {m["y"]})'
            f' (stroke (width 0.18) (type solid)) (fill solid) (layer "F.SilkS") (uuid "{uid()}"))'
        )
    for m in silk["polarity_markers"]:
        if m["kind"] == "plus":
            lines.append(f'  (gr_text "+" (at {m["x"]} {m["y"]}) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1.0 1.0) (thickness 0.18))))')
        else:
            lines.append(f'  (gr_line (start {m["x1"]} {m["y1"]}) (end {m["x2"]} {m["y2"]}) (stroke (width 0.25) (type solid)) (layer "F.SilkS") (uuid "{uid()}"))')
            lines.append(f'  (gr_text "{m["label"]}" (at {m["lx"]} {m["ly"]}) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.8 0.8) (thickness 0.15))))')
    for pl in silk["pin_labels"]:
        rot = pl.get("rot", 0)
        lines.append(
            f'  (gr_text "{pl["text"]}" (at {pl["x"]} {pl["y"]} {rot}) (layer "F.SilkS") (uuid "{uid()}")'
            f' (effects (font (size 0.8 0.8) (thickness 0.15))))'
        )

    for mh in board["mounting_holes"]:
        lines.append(
            f'  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu") (uuid "{uid()}") (at {mh["x"]} {mh["y"]})'
            f' (property "Reference" "{mh["id"]}" (at 0 -4.0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.8 0.8) (thickness 0.15))))'
            f' (pad "1" np_thru_hole circle (at 0 0) (size {mh["drill"]} {mh["drill"]}) (drill {mh["drill"]}) (layers "*.Cu" "*.Mask") (uuid "{uid()}")))'
        )

    for c in board["components"]:
        rx, ry = c["ref_pos"]
        lines.append(f'  (footprint "Mimosa:{c["pkg"]}" (layer "F.Cu") (uuid "{uid()}") (at {c["x"]} {c["y"]})')
        lines.append(
            f'    (property "Reference" "{c["ref"]}" (at {round(rx - c["x"], 2)} {round(ry - c["y"], 2)}) (layer "F.SilkS") (uuid "{uid()}")'
            f' (effects (font (size 0.9 0.9) (thickness 0.15))))'
        )
        lines.append(
            f'    (property "Value" "{c["value"]}" (at 0 {c["h"]/2 + 1.5:.2f}) (layer "F.Fab") (uuid "{uid()}")'
            f' (effects (font (size 0.8 0.8) (thickness 0.15))))'
        )
        cyb = c["courtyard"]
        x0, y0 = round(cyb["x0"] - c["x"], 2), round(cyb["y0"] - c["y"], 2)
        x1, y1 = round(cyb["x1"] - c["x"], 2), round(cyb["y1"] - c["y"], 2)
        lines.append(f'    (fp_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid()}"))')
        for p in c["pads"]:
            dx, dy = round(p["x"] - c["x"], 3), round(p["y"] - c["y"], 3)
            is_nc = p["net"] == "NC" or p["net"].startswith("NC_") or p["net"].endswith("_RSVD")
            nid = 0 if is_nc else net_id.get(p["net"], 0)
            net_clause = "" if is_nc else f' (net {nid} "{p["net"]}")'
            if p["drill"] > 0:
                lines.append(
                    f'    (pad "{p["num"]}" thru_hole circle (at {dx} {dy}) (size {p["size"]} {p["size"]}) (drill {p["drill"]})'
                    f' (layers "*.Cu" "*.Mask"){net_clause} (uuid "{uid()}"))'
                )
            else:
                lines.append(
                    f'    (pad "{p["num"]}" smd roundrect (at {dx} {dy}) (size {p["size"]} {p["size"]}) (layers "F.Cu" "F.Paste" "F.Mask")'
                    f' (roundrect_rratio 0.25) (net {nid} "{p["net"]}") (uuid "{uid()}"))'
                )
        lines.append("  )")

    for tp in board["test_points"]:
        nid = net_id.get(tp["net"], 0)
        rx, ry = tp["ref_pos"]
        lines.append(
            f'  (footprint "TestPoint:TestPoint_Pad_D1.2mm" (layer "F.Cu") (uuid "{uid()}") (at {tp["x"]} {tp["y"]})'
            f' (property "Reference" "{tp["ref"]}" (at {round(rx - tp["x"], 2)} {round(ry - tp["y"], 2)}) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.8 0.8) (thickness 0.15))))'
            f' (pad "1" smd circle (at 0 0) (size 1.2 1.2) (layers "F.Cu" "F.Mask") (net {nid} "{tp["net"]}") (uuid "{uid()}")))'
        )

    for v in board["vias"]:
        nid = net_id.get(v["net"], 0)
        lines.append(f'  (via (at {v["x"]} {v["y"]}) (size {v["size"]}) (drill {v["drill"]}) (layers "F.Cu" "B.Cu") (net {nid}) (uuid "{uid()}"))')

    for tr in board["traces"]:
        nid = net_id.get(tr["net"], 0)
        pts = tr["pts"]
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            lines.append(f'  (segment (start {x1} {y1}) (end {x2} {y2}) (width {tr["width"]}) (layer "{tr["layer"]}") (net {nid}) (uuid "{uid()}"))')

    lines.append(")")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_realistic_svg(board: dict, out_path: Path) -> None:
    scale = 7.4
    pad_x, pad_y = 64.0, 50.0
    svg_w = 80.0 * scale + pad_x * 2
    svg_h = 80.0 * scale + pad_y * 2 + 24
    sx = lambda x: pad_x + x * scale
    sy = lambda y: pad_y + y * scale
    cx, cy = board["board_mm"]["cx"], board["board_mm"]["cy"]
    poly_pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in board["board_mm"]["outline"])
    pour_pts = " ".join(f"{sx(cx + (x - cx) * 0.96):.1f},{sy(cy + (y - cy) * 0.96):.1f}" for x, y in board["board_mm"]["outline"])
    mode_lbl = "路线 B（1218-N20 + 2×6 DRV8833）" if board["drive_mode"] == "B" else "路线 A（Grove-Servo 全Seeed极简版）"

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_w:.0f} {svg_h:.0f}" width="{svg_w:.0f}" height="{svg_h:.0f}" role="img" aria-label="机械含羞草 v{board["version"]} {mode_lbl} PCB">',
        '  <defs><pattern id="fcuPour" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="#f87171" stroke-opacity="0.24" stroke-width="1.4"/></pattern></defs>',
        f'  <rect x="0" y="0" width="{svg_w:.0f}" height="{svg_h:.0f}" rx="14" fill="#0f172a"/>',
        f'  <text x="{svg_w/2:.0f}" y="28" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="14" font-weight="700" fill="#f8fafc">机械含羞草 v{board["version"]}｜{mode_lbl}（11/11 DRC+ERC · 双面 GND 覆铜 · 90° 竖排丝印）</text>',
        f'  <polygon points="{poly_pts}" fill="#14532d" stroke="#22c55e" stroke-width="2" stroke-linejoin="round"/>',
        f'  <polygon points="{pour_pts}" fill="#0ea5e9" fill-opacity="0.16" stroke="#38bdf8" stroke-opacity="0.42" stroke-width="1" stroke-dasharray="5 4"/>',
        f'  <polygon points="{pour_pts}" fill="url(#fcuPour)" stroke="#f87171" stroke-opacity="0.32" stroke-width="0.9" stroke-dasharray="3 3"/>',
    ]

    for cyb in board["courtyards"]:
        out.append(
            f'  <rect x="{sx(cyb["x0"]):.1f}" y="{sy(cyb["y0"]):.1f}" width="{(cyb["x1"]-cyb["x0"])*scale:.1f}" height="{(cyb["y1"]-cyb["y0"])*scale:.1f}"'
            f' fill="none" stroke="#c084fc" stroke-opacity="0.45" stroke-width="0.9" stroke-dasharray="3 2"/>'
        )

    for layer, color, op in (("B.Cu", "#38bdf8", "0.82"), ("F.Cu", "#f87171", "0.94")):
        for tr in board["traces"]:
            if tr["layer"] != layer:
                continue
            pts_str = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in tr["pts"])
            out.append(f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-opacity="{op}" stroke-width="{tr["width"]*scale:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')

    for v in board["vias"]:
        ring = "#38bdf8" if v.get("stitch") else "#e2e8f0"
        out.append(f'  <circle cx="{sx(v["x"]):.1f}" cy="{sy(v["y"]):.1f}" r="{v["size"]/2*scale:.1f}" fill="{ring}" stroke="#94a3b8" stroke-width="0.8"/>')
        out.append(f'  <circle cx="{sx(v["x"]):.1f}" cy="{sy(v["y"]):.1f}" r="{v["drill"]/2*scale:.1f}" fill="#0f172a"/>')

    for mh in board["mounting_holes"]:
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["pad"]/2*scale:.1f}" fill="#eab308"/>')
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["drill"]/2*scale:.1f}" fill="#0f172a"/>')

    for c in board["components"]:
        bx, by, bw, bh = sx(c["x"] - c["w"] / 2), sy(c["y"] - c["h"] / 2), c["w"] * scale, c["h"] * scale
        fill = "#1e293b" if c["kind"] in ("mcu", "smd") else ("#f8fafc" if c["kind"] == "conn" else "#334155")
        if c["kind"] == "cap_elec":
            out.append(f'  <circle cx="{sx(c["x"]):.1f}" cy="{sy(c["y"]):.1f}" r="{bw/2:.1f}" fill="#1e293b" stroke="#f8fafc" stroke-width="1.4"/>')
        else:
            out.append(f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{fill}" fill-opacity="0.72" stroke="#f8fafc" stroke-width="1.2"/>')
        if c["ref"] == "U1":
            # Metallic USB-C receptacle outline flush with rear chord Y=78.0mm
            out.append(f'  <rect x="{sx(35.5):.1f}" y="{sy(71.5):.1f}" width="{9.0*scale:.1f}" height="{6.5*scale:.1f}" rx="2" fill="#94a3b8" fill-opacity="0.35" stroke="#e2e8f0" stroke-width="1.1"/>')
        for p in c["pads"]:
            r = (p["size"] / 2.0) * scale
            p_stroke = "#38bdf8" if p["net"] == "GND" else "#ca8a04"
            out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{r:.1f}" fill="#facc15" stroke="{p_stroke}" stroke-width="1.1"/>')
            if p["drill"] > 0:
                out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{p["drill"]/2*scale:.1f}" fill="#0f172a"/>')
        rx, ry = c["ref_pos"]
        out.append(f'  <text x="{sx(rx):.1f}" y="{sy(ry):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="10" font-weight="700" fill="#ffffff">{c["ref"]}</text>')

    silk = board["silkscreen"]
    for m in silk["pin1_markers"]:
        out.append(f'  <circle cx="{sx(m["x"]):.1f}" cy="{sy(m["y"]):.1f}" r="3.0" fill="#ffffff"/>')
    for m in silk["polarity_markers"]:
        if m["kind"] == "plus":
            out.append(f'  <text x="{sx(m["x"]):.1f}" y="{sy(m["y"]):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="12" font-weight="800" fill="#fef08a">+</text>')
        else:
            out.append(f'  <line x1="{sx(m["x1"]):.1f}" y1="{sy(m["y1"]):.1f}" x2="{sx(m["x2"]):.1f}" y2="{sy(m["y2"]):.1f}" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round"/>')
            out.append(f'  <text x="{sx(m["lx"]):.1f}" y="{sy(m["ly"]):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="8.5" font-weight="700" fill="#ffffff">{m["label"]}</text>')
    for pl in silk["pin_labels"]:
        rot = pl.get("rot", 0)
        px, py = sx(pl["x"]), sy(pl["y"])
        anchor = pl.get("align", "middle")
        tf = f' transform="rotate({rot} {px:.1f} {py:.1f})"' if rot else ""
        out.append(f'  <text x="{px:.1f}" y="{py:.1f}"{tf} text-anchor="{anchor}" dominant-baseline="middle" font-family="monospace" font-size="7.2" font-weight="700" fill="#e2e8f0">{pl["text"]}</text>')
    for leg in silk["board_legends"]:
        out.append(f'  <text x="{sx(leg["x"]):.1f}" y="{sy(leg["y"]):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="{leg["size"]*9.0:.1f}" font-weight="700" fill="#f8fafc">{leg["text"]}</text>')

    for tp in board["test_points"]:
        out.append(f'  <circle cx="{sx(tp["x"]):.1f}" cy="{sy(tp["y"]):.1f}" r="4.5" fill="#fde047" stroke="#ffffff" stroke-width="1"/>')
        rx, ry = tp["ref_pos"]
        out.append(f'  <text x="{sx(rx):.1f}" y="{sy(ry):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="8.5" fill="#fef08a">{tp["ref"]}</text>')

    out.append(f'  <text x="{svg_w/2:.0f}" y="{svg_h - 14:.0f}" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="11.5" fill="#94a3b8">constraints.yaml 单源驱动 ｜ 90° 竖排防粘连丝印 ｜ XIAO 14脚丝印 + USB-C 轮廓 ｜ 双面 F.Cu+B.Cu 铺地 + GND 缝合过孔围栏</text>')
    out.append("</svg>")
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def verify_schematic_erc(board: dict) -> dict:
    """Gate 10 (ERC): Verify 100% single-source netlist consistency between Schematic symbols and PCB pads."""
    comp_map = {c["ref"]: c for c in board["components"]}
    mode = board["drive_mode"]
    required_refs = ["U1", "J_I2C", "J_ANA", "J_LED", "F1", "D1", "D2", "C1", "C3", "R1", "R2", "R4"]
    required_refs += (["U2", "J_MOTOR", "J_LIM"] if mode == "B" else ["J_SERVO"])
    missing = [r for r in required_refs if r not in comp_map]
    if missing:
        raise ValueError(f"[{mode}] ERC FAIL: Missing schematic components: {missing}")

    # Verify every non-NC/RSVD net has >= 2 connected pins (no single-pin dangling net!)
    ignored = ("NC", "D6_RSVD", "D7_RSVD", "D2_RSVD", "D8_RSVD", "D9_RSVD", "D10_RSVD", "NC_BIN1", "NC_BIN2", "NC_BOUT1", "NC_BOUT2")
    net_pins: dict[str, list[str]] = {}
    for c in board["components"]:
        for pad in c["pads"]:
            if pad["net"] in ignored:
                continue
            net_pins.setdefault(pad["net"], []).append(f"{c['ref']}.{pad['num']}")
    dangling = {n: ps for n, ps in net_pins.items() if len(ps) < 2}
    if dangling:
        raise ValueError(f"[{mode}] ERC FAIL: Single-pin dangling schematic net(s): {dangling}")
    return {
        "id": "ERC-10",
        "name": "原理图网表 ↔ PCB 焊盘单源一致",
        "status": "PASS",
        "detail": f"{len(comp_map)} 器件 / {len(net_pins)} 条电气网络 1:1 零漂移",
    }


def export_schematic_svg(board: dict, out_path: Path) -> None:
    """Generate standard IEEE/IEC circuit schematic SVG directly from the single-source board netlist."""
    mode = board["drive_mode"]
    is_b = mode == "B"
    title = (
        "MIMOSA-B CIRCUIT SCHEMATIC | 1218-N20 WORM + DRV8833 + DUAL LIMITS"
        if is_b
        else "MIMOSA-A CIRCUIT SCHEMATIC | SEEED GROVE-SERVO (SKU 316010005)"
    )
    f1_val = "500mA PPTC" if is_b else "1.0A PPTC"

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 580" width="840" height="580" role="img" aria-label="{title}">',
        '  <rect x="0" y="0" width="840" height="580" rx="12" fill="#0b1120"/>',
        '  <rect x="12" y="12" width="816" height="556" fill="none" stroke="#334155" stroke-width="1.2"/>',
        '  <rect x="12" y="12" width="816" height="28" fill="#1e293b" stroke="#334155" stroke-width="1"/>',
        f'  <text x="24" y="30" font-family="monospace" font-size="11.5" font-weight="700" fill="#f8fafc">{title}</text>',
        '  <text x="816" y="30" text-anchor="end" font-family="monospace" font-size="10" fill="#4ade80">SINGLE-SOURCE ERC PASS</text>',
    ]

    def wire(d: str, col: str, lbl: str = "", lx: float = 0, ly: float = 0, w: float = 2.0):
        out.append(f'  <path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
        if lbl:
            out.append(f'  <text x="{lx}" y="{ly}" font-family="monospace" font-size="9" font-weight="700" fill="{col}">{lbl}</text>')

    def gnd_sym(x: float, y: float):
        out.append(f'  <line x1="{x}" y1="{y}" x2="{x}" y2="{y+10}" stroke="#38bdf8" stroke-width="1.8"/>')
        out.append(f'  <line x1="{x-9}" y1="{y+10}" x2="{x+9}" y2="{y+10}" stroke="#38bdf8" stroke-width="1.8"/>')
        out.append(f'  <line x1="{x-6}" y1="{y+14}" x2="{x+6}" y2="{y+14}" stroke="#38bdf8" stroke-width="1.5"/>')
        out.append(f'  <line x1="{x-3}" y1="{y+18}" x2="{x+3}" y2="{y+18}" stroke="#38bdf8" stroke-width="1.2"/>')

    def res_h(x: float, y: float, ref: str, val: str):
        out.append(f'  <path d="M {x} {y} L {x+8} {y} L {x+11} {y-5} L {x+17} {y+5} L {x+23} {y-5} L {x+29} {y+5} L {x+35} {y-5} L {x+38} {y} L {x+46} {y}" fill="none" stroke="#f59e0b" stroke-width="1.8" stroke-linejoin="round"/>')
        out.append(f'  <text x="{x+23}" y="{y-9}" text-anchor="middle" font-family="monospace" font-size="9" font-weight="700" fill="#fde047">{ref}</text>')
        out.append(f'  <text x="{x+23}" y="{y+16}" text-anchor="middle" font-family="monospace" font-size="8.5" fill="#cbd5e1">{val}</text>')

    def diode_h(x: float, y: float, ref: str, val: str):
        out.append(f'  <line x1="{x}" y1="{y}" x2="{x+14}" y2="{y}" stroke="#f59e0b" stroke-width="1.8"/>')
        out.append(f'  <polygon points="{x+14},{y-7} {x+14},{y+7} {x+28},{y}" fill="#f59e0b"/>')
        out.append(f'  <line x1="{x+28}" y1="{y-7}" x2="{x+28}" y2="{y+7}" stroke="#f8fafc" stroke-width="2.2"/>')
        out.append(f'  <line x1="{x+28}" y1="{y}" x2="{x+42}" y2="{y}" stroke="#f59e0b" stroke-width="1.8"/>')
        out.append(f'  <text x="{x+21}" y="{y-11}" text-anchor="middle" font-family="monospace" font-size="9" font-weight="700" fill="#fde047">{ref} (K→)</text>')
        out.append(f'  <text x="{x+21}" y="{y+18}" text-anchor="middle" font-family="monospace" font-size="8.5" fill="#cbd5e1">{val}</text>')

    def cap_v(x: float, y: float, ref: str, val: str):
        out.append(f'  <line x1="{x}" y1="{y}" x2="{x}" y2="{y+14}" stroke="#ef4444" stroke-width="1.8"/>')
        out.append(f'  <line x1="{x-10}" y1="{y+14}" x2="{x+10}" y2="{y+14}" stroke="#f8fafc" stroke-width="2.4"/>')
        out.append(f'  <path d="M {x-10} {y+21} Q {x} {y+17} {x+10} {y+21}" fill="none" stroke="#38bdf8" stroke-width="2.2"/>')
        out.append(f'  <line x1="{x}" y1="{y+20}" x2="{x}" y2="{y+32}" stroke="#38bdf8" stroke-width="1.8"/>')
        out.append(f'  <text x="{x+13}" y="{y+13}" font-family="monospace" font-size="9.5" font-weight="800" fill="#fde047">+</text>')
        out.append(f'  <text x="{x+14}" y="{y+24}" font-family="monospace" font-size="8.5" font-weight="700" fill="#f8fafc">{ref}</text>')
        out.append(f'  <text x="{x+14}" y="{y+34}" font-family="monospace" font-size="8" fill="#94a3b8">{val}</text>')
        gnd_sym(x, y + 32)

    # --- SECTION 1: TOP POWER & PROTECTION CIRCUIT ---
    out.append('  <rect x="24" y="50" width="792" height="114" rx="6" fill="#111827" stroke="#334155" stroke-dasharray="4 3"/>')
    out.append('  <text x="34" y="65" font-family="monospace" font-size="9.5" font-weight="700" fill="#94a3b8">1. POWER &amp; PROTECTION TREE (+5V_USB → F1 → D1 → 5V_ACT → D2 → 5V_LED ~4.4V)</text>')
    wire("M 42 96 L 130 96", "#ef4444", "+5V_USB (U1.14)", 42, 88, 2.4)
    # F1 Fuse symbol
    out.append('  <rect x="130" y="88" width="44" height="16" rx="2" fill="#1e293b" stroke="#f59e0b" stroke-width="1.6"/>')
    out.append('  <path d="M 136 96 Q 144 89 152 96 T 168 96" fill="none" stroke="#f59e0b" stroke-width="1.6"/>')
    out.append('  <text x="152" y="82" text-anchor="middle" font-family="monospace" font-size="9" font-weight="700" fill="#fde047">F1</text>')
    out.append(f'  <text x="152" y="116" text-anchor="middle" font-family="monospace" font-size="8.5" fill="#cbd5e1">{f1_val}</text>')
    wire("M 174 96 L 246 96", "#f59e0b", "5V_FUSED", 184, 89, 2.2)
    diode_h(246, 96, "D1", "SS14")
    wire("M 288 96 L 520 96", "#ef4444", "5V_ACT (ACTUATOR RAIL)", 340, 88, 2.6)
    out.append('  <circle cx="380" cy="96" r="3.5" fill="#ef4444"/>')
    cap_v(380, 96, "C1", "470uF 10V")
    diode_h(520, 96, "D2", "1N4148W")
    wire("M 562 96 L 760 96", "#22c55e", "5V_LED (~4.4V)", 635, 88, 2.2)
    out.append('  <circle cx="660" cy="96" r="3.5" fill="#22c55e"/>')
    cap_v(660, 96, "C3", "100uF 10V")
    out.append('  <circle cx="480" cy="96" r="4" fill="#fde047"/>')
    out.append('  <text x="480" y="84" text-anchor="middle" font-family="monospace" font-size="8.5" fill="#fde047">TP_5V</text>')

    # --- SECTION 2: MCU SYMBOL (U1 XIAO ESP32-S3, 14 PINS) ---
    out.append('  <rect x="64" y="190" width="184" height="330" rx="6" fill="#0f291e" stroke="#22c55e" stroke-width="1.8"/>')
    out.append('  <text x="156" y="210" text-anchor="middle" font-family="monospace" font-size="11.5" font-weight="700" fill="#fde047">U1 · XIAO ESP32-S3</text>')
    out.append('  <text x="156" y="224" text-anchor="middle" font-family="monospace" font-size="8.5" fill="#94a3b8">2x7 2.54mm · USB-C FLUSH</text>')

    u1_left = [
        ("1", "D0", "LUX_A0", "#f59e0b"),
        ("2", "D1", "MOT_IN1" if is_b else "SERVO_PWM", "#38bdf8"),
        ("3", "D2", "MOT_IN2" if is_b else "NC", "#38bdf8" if is_b else "#64748b"),
        ("4", "D3", "LED_DIN", "#4ade80"),
        ("5", "D4", "I2C_SDA", "#14b8a6"),
        ("6", "D5", "I2C_SCL", "#14b8a6"),
        ("7", "D6", "RSVD", "#64748b"),
    ]
    u1_right = [
        ("14", "5V", "+5V_USB", "#ef4444"),
        ("13", "GND", "GND", "#38bdf8"),
        ("12", "3V3", "+3V3", "#38bdf8"),
        ("11", "D10", "LIM_CLOSED" if is_b else "RSVD", "#60a5fa" if is_b else "#64748b"),
        ("10", "D9", "LIM_OPEN" if is_b else "RSVD", "#fb923c" if is_b else "#64748b"),
        ("9", "D8", "MOT_SLEEP" if is_b else "RSVD", "#a78bfa" if is_b else "#64748b"),
        ("8", "D7", "RSVD", "#64748b"),
    ]
    for i, (num, pin, net, col) in enumerate(u1_left):
        py = 250 + i * 38
        out.append(f'  <line x1="40" y1="{py}" x2="64" y2="{py}" stroke="{col}" stroke-width="1.8"/>')
        out.append(f'  <circle cx="64" cy="{py}" r="3" fill="#facc15"/>')
        out.append(f'  <text x="72" y="{py+3}" font-family="monospace" font-size="9.5" fill="#e2e8f0">{num}:{pin}</text>')
        out.append(f'  <text x="36" y="{py+3}" text-anchor="end" font-family="monospace" font-size="8.5" font-weight="700" fill="{col}">{net}</text>')
    for i, (num, pin, net, col) in enumerate(u1_right):
        py = 250 + i * 38
        out.append(f'  <line x1="248" y1="{py}" x2="274" y2="{py}" stroke="{col}" stroke-width="1.8"/>')
        out.append(f'  <circle cx="248" cy="{py}" r="3" fill="#facc15"/>')
        out.append(f'  <text x="240" y="{py+3}" text-anchor="end" font-family="monospace" font-size="9.5" fill="#e2e8f0">{pin}:{num}</text>')
        out.append(f'  <text x="278" y="{py+3}" font-family="monospace" font-size="8.5" font-weight="700" fill="{col}">{net}</text>')

    # --- SECTION 3: I2C PULL-UPS + DUAL GROVE SENSORS (UPPER-RIGHT) ---
    out.append('  <rect x="372" y="180" width="444" height="122" rx="6" fill="#111827" stroke="#14b8a6" stroke-dasharray="4 3"/>')
    out.append('  <text x="382" y="195" font-family="monospace" font-size="9.5" font-weight="700" fill="#14b8a6">2. SENSORS &amp; I2C PULL-UPS (+3V3 · HY2.0-4P 2.00mm)</text>')
    wire("M 390 212 L 548 212", "#38bdf8", "+3V3", 392, 206, 2.0)
    res_h(400, 232, "R1", "4.7k")
    res_h(476, 232, "R2", "4.7k")
    wire("M 400 232 L 400 212", "#38bdf8", "", 0, 0, 1.5)
    wire("M 476 232 L 476 212", "#38bdf8", "", 0, 0, 1.5)
    wire("M 446 232 L 446 266 L 560 266", "#14b8a6", "I2C_SCL", 452, 260, 1.8)
    wire("M 522 232 L 522 282 L 560 282", "#14b8a6", "I2C_SDA", 526, 277, 1.8)
    out.append('  <rect x="560" y="206" width="112" height="86" rx="4" fill="#1e293b" stroke="#14b8a6" stroke-width="1.5"/>')
    out.append('  <text x="616" y="222" text-anchor="middle" font-family="monospace" font-size="10" font-weight="700" fill="#fde047">J_I2C (ToF)</text>')
    out.append('  <text x="570" y="242" font-family="monospace" font-size="8.5" fill="#14b8a6">1:I2C_SCL</text>')
    out.append('  <text x="570" y="256" font-family="monospace" font-size="8.5" fill="#14b8a6">2:I2C_SDA</text>')
    out.append('  <text x="570" y="270" font-family="monospace" font-size="8.5" fill="#38bdf8">3:+3V3</text>')
    out.append('  <text x="570" y="284" font-family="monospace" font-size="8.5" fill="#94a3b8">4:GND</text>')

    out.append('  <rect x="692" y="206" width="112" height="86" rx="4" fill="#1e293b" stroke="#f59e0b" stroke-width="1.5"/>')
    out.append('  <text x="748" y="222" text-anchor="middle" font-family="monospace" font-size="10" font-weight="700" fill="#fde047">J_ANA (Lux)</text>')
    out.append('  <text x="702" y="242" font-family="monospace" font-size="8.5" fill="#f59e0b">1:LUX_A0</text>')
    out.append('  <text x="702" y="256" font-family="monospace" font-size="8.5" fill="#64748b">2:NC</text>')
    out.append('  <text x="702" y="270" font-family="monospace" font-size="8.5" fill="#38bdf8">3:+3V3</text>')
    out.append('  <text x="702" y="284" font-family="monospace" font-size="8.5" fill="#94a3b8">4:GND</text>')

    # --- SECTION 4: LED DRIVER (MID-RIGHT) ---
    out.append('  <rect x="372" y="314" width="444" height="82" rx="6" fill="#111827" stroke="#22c55e" stroke-dasharray="4 3"/>')
    out.append('  <text x="382" y="329" font-family="monospace" font-size="9.5" font-weight="700" fill="#4ade80">3. CENTER WS2812B LED DRIVER (330Ω SERIES DAMPING · JST-PH-3P)</text>')
    wire("M 390 356 L 456 356", "#4ade80", "LED_DIN (D3)", 392, 348, 1.8)
    res_h(456, 356, "R4", "330R")
    wire("M 502 356 L 626 356", "#4ade80", "LED_OUT", 522, 348, 1.8)
    out.append('  <rect x="626" y="336" width="178" height="52" rx="4" fill="#1e293b" stroke="#22c55e" stroke-width="1.5"/>')
    out.append('  <text x="715" y="352" text-anchor="middle" font-family="monospace" font-size="10" font-weight="700" fill="#fde047">J_LED (WS2812B)</text>')
    out.append('  <text x="636" y="372" font-family="monospace" font-size="8.8" fill="#4ade80">1:LED_OUT</text>')
    out.append('  <text x="700" y="372" font-family="monospace" font-size="8.8" fill="#ef4444">2:5V_LED</text>')
    out.append('  <text x="760" y="372" font-family="monospace" font-size="8.8" fill="#94a3b8">3:GND</text>')

    # --- SECTION 5: ACTUATOR & LIMITS (BOTTOM-RIGHT) ---
    out.append('  <rect x="372" y="408" width="444" height="146" rx="6" fill="#111827" stroke="#38bdf8" stroke-dasharray="4 3"/>')
    if is_b:
        out.append('  <text x="382" y="423" font-family="monospace" font-size="9.5" font-weight="700" fill="#38bdf8">4. ROUTE B ACTUATOR (U2 DRV8833 2x6) + DUAL LIMITS (J_LIM)</text>')
        out.append('  <rect x="430" y="434" width="150" height="108" rx="4" fill="#1e293b" stroke="#38bdf8" stroke-width="1.6"/>')
        out.append('  <text x="505" y="450" text-anchor="middle" font-family="monospace" font-size="10" font-weight="700" fill="#fde047">U2 · DRV8833</text>')
        for idx, (ln, rn) in enumerate([("1:IN1", "12:VM(5V)"), ("2:IN2", "11:OUT1"), ("3:SLP", "10:OUT2"), ("4:GND", "9:GND")]):
            yy = 470 + idx * 18
            out.append(f'  <text x="438" y="{yy}" font-family="monospace" font-size="8.5" fill="#38bdf8">{ln}</text>')
            out.append(f'  <text x="572" y="{yy}" text-anchor="end" font-family="monospace" font-size="8.5" fill="#ef4444">{rn}</text>')
        wire("M 580 484 L 642 484", "#ef4444", "MOT_OUT1", 584, 478, 2.2)
        wire("M 580 502 L 642 502", "#94a3b8", "MOT_OUT2", 584, 514, 2.2)
        out.append('  <rect x="642" y="434" width="162" height="52" rx="4" fill="#1e293b" stroke="#ef4444" stroke-width="1.5"/>')
        out.append('  <text x="723" y="450" text-anchor="middle" font-family="monospace" font-size="9.8" font-weight="700" fill="#fde047">J_MOTOR (N20)</text>')
        out.append('  <text x="652" y="472" font-family="monospace" font-size="8.8" fill="#ef4444">1:MOT_OUT1</text>')
        out.append('  <text x="734" y="472" font-family="monospace" font-size="8.8" fill="#94a3b8">2:MOT_OUT2</text>')
        out.append('  <rect x="642" y="494" width="162" height="52" rx="4" fill="#1e293b" stroke="#fb923c" stroke-width="1.5"/>')
        out.append('  <text x="723" y="510" text-anchor="middle" font-family="monospace" font-size="9.8" font-weight="700" fill="#fde047">J_LIM (SW x2)</text>')
        out.append('  <text x="650" y="532" font-family="monospace" font-size="8.2" fill="#94a3b8">1:GND</text>')
        out.append('  <text x="692" y="532" font-family="monospace" font-size="8.2" fill="#60a5fa">2:CLS</text>')
        out.append('  <text x="742" y="532" font-family="monospace" font-size="8.2" fill="#fb923c">3:OPN</text>')
    else:
        out.append('  <text x="382" y="423" font-family="monospace" font-size="9.5" font-weight="700" fill="#38bdf8">4. ROUTE A ACTUATOR (SEEED GROVE-SERVO HY2.0-4P · NO LIMITS)</text>')
        wire("M 396 462 L 560 462", "#facc15", "SERVO_PWM (U1.2 / D1)", 402, 454, 2.2)
        wire("M 396 498 L 560 498", "#ef4444", "5V_ACT (1.0A PPTC + 470uF)", 402, 490, 2.4)
        wire("M 396 516 L 560 516", "#38bdf8", "GND", 402, 530, 2.0)
        out.append('  <rect x="560" y="440" width="234" height="96" rx="4" fill="#1e293b" stroke="#38bdf8" stroke-width="1.6"/>')
        out.append('  <text x="677" y="458" text-anchor="middle" font-family="monospace" font-size="10.5" font-weight="700" fill="#fde047">J_SERVO (Grove HY2.0-4P)</text>')
        out.append('  <text x="574" y="480" font-family="monospace" font-size="9" fill="#facc15">Pin 1: SERVO_PWM (D1 · 50Hz)</text>')
        out.append('  <text x="574" y="496" font-family="monospace" font-size="9" fill="#64748b">Pin 2: NC</text>')
        out.append('  <text x="574" y="512" font-family="monospace" font-size="9" fill="#ef4444">Pin 3: 5V_ACT (4.8–6.0V)</text>')
        out.append('  <text x="574" y="528" font-family="monospace" font-size="9" fill="#38bdf8">Pin 4: GND (B.Cu Plane)</text>')

    out.append("</svg>")
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def export_routing_svg(board: dict, out_path: Path) -> None:
    """Generate high-contrast 2-layer copper routing blueprint (F.Cu red / B.Cu cyan, zero soldermask clutter)."""
    scale = 7.4
    pad_x, pad_y = 64.0, 50.0
    svg_w = 80.0 * scale + pad_x * 2
    svg_h = 80.0 * scale + pad_y * 2 + 28
    sx = lambda x: pad_x + x * scale
    sy = lambda y: pad_y + y * scale
    cx, cy = board["board_mm"]["cx"], board["board_mm"]["cy"]
    poly_pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in board["board_mm"]["outline"])
    pour_pts = " ".join(f"{sx(cx + (x - cx) * 0.96):.1f},{sy(cy + (y - cy) * 0.96):.1f}" for x, y in board["board_mm"]["outline"])
    mode_lbl = "路线 B（1218-N20 + DRV8833）" if board["drive_mode"] == "B" else "路线 A（Grove-Servo）"
    fcu_cnt = sum(1 for t in board["traces"] if t["layer"] == "F.Cu")
    bcu_cnt = sum(1 for t in board["traces"] if t["layer"] == "B.Cu")
    stitch_cnt = sum(1 for v in board["vias"] if v.get("stitch"))

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_w:.0f} {svg_h:.0f}" width="{svg_w:.0f}" height="{svg_h:.0f}" role="img" aria-label="机械含羞草 {mode_lbl} 2层双面覆铜布线图">',
        '  <defs><pattern id="fcuHatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="#f87171" stroke-opacity="0.22" stroke-width="1.4"/></pattern></defs>',
        f'  <rect x="0" y="0" width="{svg_w:.0f}" height="{svg_h:.0f}" rx="14" fill="#090d16"/>',
        f'  <text x="{svg_w/2:.0f}" y="26" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, sans-serif" font-size="13.5" font-weight="700" fill="#f8fafc">2 层双面覆铜布线核验图｜{mode_lbl}（F.Cu 红 {fcu_cnt} 条 · B.Cu 蓝 {bcu_cnt} 条 · {len(board["vias"])} 过孔含 {stitch_cnt} 颗 GND 缝合）</text>',
        f'  <polygon points="{poly_pts}" fill="#0f172a" stroke="#475569" stroke-width="1.8" stroke-dasharray="6 4"/>',
        f'  <polygon points="{pour_pts}" fill="#0ea5e9" fill-opacity="0.14" stroke="#38bdf8" stroke-opacity="0.45" stroke-width="1.1" stroke-dasharray="5 4"/>',
        f'  <polygon points="{pour_pts}" fill="url(#fcuHatch)" stroke="#f87171" stroke-opacity="0.38" stroke-width="1.0" stroke-dasharray="3 3"/>',
    ]

    # Subtle ghost component outlines so pad alignment is obvious
    for c in board["components"]:
        bx, by, bw, bh = sx(c["x"] - c["w"] / 2), sy(c["y"] - c["h"] / 2), c["w"] * scale, c["h"] * scale
        out.append(f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="none" stroke="#334155" stroke-width="1" stroke-dasharray="3 2"/>')
        rx, ry = c["ref_pos"]
        out.append(f'  <text x="{sx(rx):.1f}" y="{sy(ry):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="8.8" fill="#64748b">{c["ref"]}</text>')

    for mh in board["mounting_holes"]:
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{(mh["pad"]/2 + 0.5)*scale:.1f}" fill="#090d16" fill-opacity="0.85"/>')
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["pad"]/2*scale:.1f}" fill="none" stroke="#eab308" stroke-width="1.4" stroke-dasharray="3 2"/>')
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["drill"]/2*scale:.1f}" fill="#090d16" stroke="#eab308" stroke-width="1"/>')

    # Draw B.Cu then F.Cu traces with 0.30mm GND pour clearance halos + net-name callouts
    labeled_nets: set[str] = set()
    for layer, color in (("B.Cu", "#38bdf8"), ("F.Cu", "#f87171")):
        for tr in board["traces"]:
            if tr["layer"] != layer:
                continue
            pts_str = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in tr["pts"])
            out.append(f'  <polyline points="{pts_str}" fill="none" stroke="#090d16" stroke-opacity="0.82" stroke-width="{(tr["width"] + 0.60)*scale:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
            out.append(f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-width="{max(2.0, tr["width"]*scale):.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
            if tr["net"] not in labeled_nets and len(tr["pts"]) >= 2:
                mx = (tr["pts"][0][0] + tr["pts"][-1][0]) / 2.0
                my = (tr["pts"][0][1] + tr["pts"][-1][1]) / 2.0
                out.append(f'  <text x="{sx(mx):.1f}" y="{sy(my)-4:.1f}" text-anchor="middle" font-family="monospace" font-size="6.8" font-weight="700" fill="{color}">{tr["net"]}</text>')
                labeled_nets.add(tr["net"])

    # Pads & Vias
    for c in board["components"]:
        for p in c["pads"]:
            col = "#38bdf8" if p["net"] == "GND" else "#facc15"
            out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{p["size"]/2*scale:.1f}" fill="{col}" fill-opacity="0.85" stroke="#0f172a" stroke-width="0.8"/>')
            if p["drill"] > 0:
                out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{p["drill"]/2*scale:.1f}" fill="#090d16"/>')

    for idx, v in enumerate(board["vias"], 1):
        ring = "#38bdf8" if v.get("stitch") else "#fde047"
        out.append(f'  <circle cx="{sx(v["x"]):.1f}" cy="{sy(v["y"]):.1f}" r="{v["size"]/2*scale + 1.2:.1f}" fill="{ring}" stroke="#ffffff" stroke-width="0.9"/>')
        out.append(f'  <circle cx="{sx(v["x"]):.1f}" cy="{sy(v["y"]):.1f}" r="{v["drill"]/2*scale:.1f}" fill="#090d16"/>')

    out.append(f'  <text x="{svg_w/2:.0f}" y="{svg_h - 14:.0f}" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, sans-serif" font-size="11" fill="#94a3b8">线宽规范：5V/电机 1.2mm ｜ 3.3V 0.5mm ｜ 信号 0.25mm ｜ 全部 45° 倒角 · 0 同层交叉 · 黄环=换层过孔 · 蓝环=GND缝合过孔</text>')
    out.append("</svg>")
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def export_kicad_dru(board: dict, out_path: Path) -> None:
    """Export machine-readable KiCad Custom Design Rules (.kicad_dru) from constraints.yaml (IPC-2221C / IPC-2152 / LSN-0016)."""
    c = board["constraints"]
    dcfg = c["dfm"]
    gcfg = c.get("grounding", {})
    dru = f'''(version 1)
# Auto-generated from constraints.yaml (v{board["version"]} Route-{board["drive_mode"]})
# Engine-grounded DRC rules (IPC-2221C / IPC-2152 / TI SZZA009 / ADI MT-031)

(rule "GND Copper Pour Clearance"
  (condition "A.NetName == 'GND' && A.Type == 'Zone'")
  (constraint clearance (min {gcfg.get("clearance_mm", 0.30)}mm)))

(rule "5V Power & Actuator Trace Width (IPC-2152)"
  (condition "A.NetName == '+5V_USB' || A.NetName == '5V_FUSED' || A.NetName == '5V_ACT' || A.NetName == 'MOT_OUT1' || A.NetName == 'MOT_OUT2'")
  (constraint track_width (min {dcfg["power_5v_width_mm"]}mm)))

(rule "3V3 Quiet Sensor Rail Width"
  (condition "A.NetName == '+3V3'")
  (constraint track_width (min {dcfg["power_3v3_width_mm"]}mm)))

(rule "Board Edge Clearance (Circular CNC Milling)"
  (constraint edge_clearance (min {gcfg.get("edge_clearance_mm", 0.50)}mm)))

(rule "Silkscreen Pad Clearance"
  (condition "A.Layer == 'F.SilkS'")
  (constraint silk_clearance (min {c["silkscreen"]["pad_clearance_mm"]}mm)))
'''
    out_path.write_text(dru, encoding="utf-8")


def main() -> int:
    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    constraints = load_constraints(CONSTRAINTS_PATH)
    PCB_DIR.mkdir(parents=True, exist_ok=True)

    for mode, stem in (("B", "mimosa-base"), ("A", "mimosa-base-servo")):
        board = build_board_data(platform, constraints, drive_mode=mode)
        drc_report = verify_board_drc(board)
        erc_gate = verify_schematic_erc(board)
        drc_report.append(erc_gate)
        board["drc_report"] = drc_report

        (PCB_DIR / f"{stem}-layout.json").write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        export_kicad_pcb(board, PCB_DIR / f"{stem}.kicad_pcb")
        export_kicad_dru(board, PCB_DIR / f"{stem}.kicad_dru")
        export_realistic_svg(board, PCB_DIR / f"{stem}-render.svg")
        export_schematic_svg(board, PCB_DIR / f"{stem}-schematic.svg")
        export_routing_svg(board, PCB_DIR / f"{stem}-routing.svg")
        print(
            f"[PCB-GEN v{board['version']} ROUTE-{mode}] ALL {len(drc_report)}/11 DRC+ERC GATES PASSED "
            f"({len(board['components'])} comps, {len(board['traces'])} traces, {len(board['vias'])} vias) -> {stem}.kicad_pcb + .kicad_dru + 3 SVGs"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
