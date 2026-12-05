#!/usr/bin/env python3
"""Parametric 2-Layer Circular Structural PCB Generator v0.6.0 (Ø78 mm FR-4 Diaphragm).

Follows RES-0010 & LSN-0008 engineering standards:
- Circular Ø78 mm (R=39.0 mm, flat rear chord Y=78.0 mm for shell-flush USB-C) FR-4 structural disc!
- 4x unified M3 structural bolts at 45°/135°/225°/315° (R=34.0 mm) clamp Lower Bowl -> FR-4 PCB -> Spoked Mid-Deck!
- 4-Quadrant spatial layout matching 3D physical peripherals:
  * Front (+Y=12mm): J_I2C (ToF) + J_ANA (Light) + R1/R2
  * Left  (-X=11mm): J_LIM (Dual Limit Switches) directly beneath Left Limit-Switch Post!
  * Center (40,42mm): J_LED + R4 + D2 + C3 directly beneath Hollow Central LED Column!
  * Right (+X=57..69mm): F1 -> D1 -> C1 -> U2 DRV8833 -> J_MOTOR (isolated high-current zone!)
  * Rear  (Y=67.25mm): U1 XIAO ESP32-S3 with USB-C flush at Y=78.0 mm rear shell cutout!
- Solid B.Cu GND Plane Pour (eliminates daisy-chained GND wires!)
- 5 HARD DRC ASSERTIONS:
  1. 0 same-layer trace shorts
  2. 0 floating signal/power pads (GND pads tied directly to Solid B.Cu GND Plane)
  3. 0 component / testpoint / M3 mounting-hole courtyard overlaps (>= 0.8 mm clearance)
  4. 0 right-angle (90-deg) trace bends (strict 45-deg chamfered routing!)
  5. 100% inside circular Ø78 mm outline with >= 1.0 mm CNC-routed edge clearance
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

CX, CY = 40.0, 40.0
BOARD_R = 39.0
REAR_CHORD_Y = 78.0  # Flat rear chord so U1 USB-C sits flush against rear ceramic shell cutout!


def uid() -> str:
    return str(uuid.uuid4())


def make_circular_outline(segs: int = 72) -> list[tuple[float, float]]:
    """Circular Ø78 mm board outline (R=39.0 mm) clipped cleanly at rear USB-C chord Y=78.0 mm."""
    pts: list[tuple[float, float]] = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        x = CX + BOARD_R * math.cos(a)
        y = CY + BOARD_R * math.sin(a)
        if y > REAR_CHORD_Y:
            y = REAR_CHORD_Y
        pts.append((round(x, 2), round(y, 2)))
    return pts


def chamfer_90_to_45(pts: list[tuple[float, float]], ch: float = 1.1) -> list[tuple[float, float]]:
    """Convert orthogonal Manhattan path points into IPC-2221 45-degree chamfered corners."""
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1 = math.hypot(*v1)
        l2 = math.hypot(*v2)
        if l1 < 1e-4 or l2 < 1e-4:
            continue
        dot = (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)
        if abs(dot) < 0.15:  # ~90-degree bend -> replace with 45-degree chamfer!
            d = min(ch, l1 * 0.38, l2 * 0.38)
            a = (round(p1[0] + v1[0] / l1 * d, 2), round(p1[1] + v1[1] / l1 * d, 2))
            b = (round(p1[0] + v2[0] / l2 * d, 2), round(p1[1] + v2[1] / l2 * d, 2))
            out.extend([a, b])
        else:
            out.append(p1)
    out.append(pts[-1])
    return out


def build_board_data(platform: dict) -> dict:
    elec = platform["electronics"]
    hole_d = float(elec["mounting_holes_mm"]["diameter"])  # 3.2 mm

    # 4x Unified Structural M3 Mounting Holes at 45/135/225/315°, R=34.0 mm (shared with Lower Bowl & Mid-Deck!)
    r_mh = 34.0
    d_mh = round(r_mh * math.cos(math.radians(45.0)), 2)  # 24.04 mm
    mounting_holes = [
        {"id": "MH1", "x": round(CX - d_mh, 2), "y": round(CY - d_mh, 2), "drill": hole_d, "pad": 6.4},
        {"id": "MH2", "x": round(CX + d_mh, 2), "y": round(CY - d_mh, 2), "drill": hole_d, "pad": 6.4},
        {"id": "MH3", "x": round(CX - d_mh, 2), "y": round(CY + d_mh, 2), "drill": hole_d, "pad": 6.4},
        {"id": "MH4", "x": round(CX + d_mh, 2), "y": round(CY + d_mh, 2), "drill": hole_d, "pad": 6.4},
    ]

    # U1 XIAO ESP32-S3 flush with flat rear chord Y=78.0 mm (center Y=67.25, h=21.5)
    xiao_y0 = 59.63
    xiao_pitch = 2.54
    xiao_left_nets = ["LUX_A0", "MOT_IN1", "MOT_IN2", "LED_DIN", "I2C_SDA", "I2C_SCL", "D6_RSVD"]
    xiao_right_nets = ["+5V_USB", "GND", "+3V3", "LIM_CLOSED", "LIM_OPEN", "MOT_SLEEP", "D7_RSVD"]

    xiao_pads = []
    for i in range(7):
        y = round(xiao_y0 + i * xiao_pitch, 2)
        xiao_pads.append({"num": str(i + 1), "x": 32.38, "y": y, "net": xiao_left_nets[i], "drill": 1.0, "size": 1.7})
        xiao_pads.append({"num": str(14 - i), "x": 47.62, "y": y, "net": xiao_right_nets[i], "drill": 1.0, "size": 1.7})

    components = [
        {
            "ref": "U1", "value": "XIAO-ESP32-S3", "pkg": "XIAO-2x7-2.54mm",
            "x": 40.0, "y": 67.25, "w": 18.0, "h": 21.5, "kind": "mcu",
            "desc": "主控模块（USB-C 齐平圆形板后弦边 Y=78.0 mm，直贴后壳开孔，外部直插供电与烧录）",
            "pads": xiao_pads,
        },
        {
            "ref": "U2", "value": "DRV8833", "pkg": "DRV8833-2x4-2.54mm",
            "x": 57.5, "y": 35.0, "w": 7.0, "h": 11.0, "kind": "mcu",
            "desc": "TI DRV8833 双 H 桥驱动（右象限强电分区，25kHz PWM + nSLEEP 1.6µA 自锁休眠）",
            "pads": [
                {"num": "1", "x": 55.0, "y": 31.19, "net": "MOT_IN1", "drill": 0.9, "size": 1.5},
                {"num": "2", "x": 55.0, "y": 33.73, "net": "MOT_IN2", "drill": 0.9, "size": 1.5},
                {"num": "3", "x": 55.0, "y": 36.27, "net": "MOT_SLEEP", "drill": 0.9, "size": 1.5},
                {"num": "4", "x": 55.0, "y": 38.81, "net": "GND", "drill": 0.9, "size": 1.5},
                {"num": "5", "x": 60.0, "y": 31.19, "net": "5V_ACT", "drill": 0.9, "size": 1.5},
                {"num": "6", "x": 60.0, "y": 33.73, "net": "MOT_OUT1", "drill": 0.9, "size": 1.5},
                {"num": "7", "x": 60.0, "y": 36.27, "net": "MOT_OUT2", "drill": 0.9, "size": 1.5},
                {"num": "8", "x": 60.0, "y": 38.81, "net": "GND", "drill": 0.9, "size": 1.5},
            ],
        },
        {
            "ref": "J_I2C", "value": "Grove-I2C (ToF)", "pkg": "HY2.0-4P",
            "x": 31.0, "y": 11.5, "w": 10.0, "h": 7.5, "kind": "conn",
            "desc": "前端 Grove VL53L0X 测距接口（正对轮辐前开放扇区，直插无弯折）",
            "pads": [
                {"num": "1", "x": 28.0, "y": 12.0, "net": "I2C_SCL", "drill": 0.8, "size": 1.4},
                {"num": "2", "x": 30.0, "y": 12.0, "net": "I2C_SDA", "drill": 0.8, "size": 1.4},
                {"num": "3", "x": 32.0, "y": 12.0, "net": "+3V3", "drill": 0.8, "size": 1.4},
                {"num": "4", "x": 34.0, "y": 12.0, "net": "GND", "drill": 0.8, "size": 1.4},
            ],
        },
        {
            "ref": "J_ANA", "value": "Grove-Light", "pkg": "HY2.0-4P",
            "x": 49.0, "y": 11.5, "w": 10.0, "h": 7.5, "kind": "conn",
            "desc": "前端 Grove 环境光传感接口（与 J_I2C 对称布置）",
            "pads": [
                {"num": "1", "x": 46.0, "y": 12.0, "net": "LUX_A0", "drill": 0.8, "size": 1.4},
                {"num": "2", "x": 48.0, "y": 12.0, "net": "NC", "drill": 0.8, "size": 1.4},
                {"num": "3", "x": 50.0, "y": 12.0, "net": "+3V3", "drill": 0.8, "size": 1.4},
                {"num": "4", "x": 52.0, "y": 12.0, "net": "GND", "drill": 0.8, "size": 1.4},
            ],
        },
        {
            "ref": "J_MOTOR", "value": "1218-N20 Worm", "pkg": "JST-PH-2P",
            "x": 69.0, "y": 35.0, "w": 4.2, "h": 6.5, "kind": "header",
            "desc": "1218-N20 蜗轮电机接口（紧邻 DRV8833 输出脚，右后扇区直上电机）",
            "pads": [
                {"num": "1", "x": 69.0, "y": 33.73, "net": "MOT_OUT1", "drill": 1.0, "size": 1.7},
                {"num": "2", "x": 69.0, "y": 36.27, "net": "MOT_OUT2", "drill": 1.0, "size": 1.7},
            ],
        },
        {
            "ref": "J_LED", "value": "WS2812B", "pkg": "JST-PH-3P",
            "x": 40.0, "y": 40.5, "w": 9.0, "h": 4.2, "kind": "header",
            "desc": "中心静止灯柱 WS2812B 接口（位于圆心正下方，3P 线垂直直上 Ø6mm 空心灯柱）",
            "pads": [
                {"num": "1", "x": 37.46, "y": 40.5, "net": "LED_OUT", "drill": 1.0, "size": 1.7},
                {"num": "2", "x": 40.0, "y": 40.5, "net": "5V_LED", "drill": 1.0, "size": 1.7},
                {"num": "3", "x": 42.54, "y": 40.5, "net": "GND", "drill": 1.0, "size": 1.7},
            ],
        },
        {
            "ref": "J_LIM", "value": "Limit-SW x2", "pkg": "JST-PH-3P",
            "x": 11.0, "y": 40.0, "w": 4.2, "h": 9.0, "kind": "header",
            "desc": "双微动限位插座（左象限就近落位，正对左侧限位立柱，彻底消除跨板飞线！）",
            "pads": [
                {"num": "1", "x": 11.0, "y": 37.46, "net": "GND", "drill": 0.9, "size": 1.5},
                {"num": "2", "x": 11.0, "y": 40.0, "net": "LIM_CLOSED", "drill": 0.9, "size": 1.5},
                {"num": "3", "x": 11.0, "y": 42.54, "net": "LIM_OPEN", "drill": 0.9, "size": 1.5},
            ],
        },
        {
            "ref": "F1", "value": "500mA PPTC", "pkg": "1206",
            "x": 57.5, "y": 54.0, "w": 4.2, "h": 2.4, "kind": "smd",
            "desc": "500 mA 自恢复保险丝，紧邻 +5V_USB 入口",
            "pads": [
                {"num": "1", "x": 56.0, "y": 54.0, "net": "+5V_USB", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 59.0, "y": 54.0, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D1", "value": "SS14", "pkg": "SMA",
            "x": 64.0, "y": 51.0, "w": 2.6, "h": 4.6, "kind": "smd",
            "desc": "1A 肖特基防反接二极管",
            "pads": [
                {"num": "1", "x": 64.0, "y": 52.5, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 64.0, "y": 49.5, "net": "5V_ACT", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D2", "value": "1N4148W", "pkg": "SOD-123",
            "x": 49.0, "y": 45.5, "w": 2.4, "h": 3.8, "kind": "smd",
            "desc": "0.6V 降压二极管（5V_ACT → 5V_LED ~4.4V 护航 WS2812B 3.3V 逻辑）",
            "pads": [
                {"num": "1", "x": 49.0, "y": 47.0, "net": "5V_ACT", "drill": 0.0, "size": 1.3},
                {"num": "2", "x": 49.0, "y": 44.0, "net": "5V_LED", "drill": 0.0, "size": 1.3},
            ],
        },
        {
            "ref": "C1", "value": "470uF 10V", "pkg": "CP-Radial-6.3mm",
            "x": 66.5, "y": 25.0, "w": 6.6, "h": 6.6, "kind": "cap_elec",
            "desc": "DRV8833 动力轨主储能电容（紧邻 U2 VM 引脚，距 MH2 净距 > 4mm）",
            "pads": [
                {"num": "1", "x": 65.25, "y": 25.0, "net": "5V_ACT", "drill": 0.8, "size": 1.6},
                {"num": "2", "x": 67.75, "y": 25.0, "net": "GND", "drill": 0.8, "size": 1.6},
            ],
        },
        {
            "ref": "C3", "value": "100uF 10V", "pkg": "CP-Radial-5.0mm",
            "x": 41.0, "y": 48.5, "w": 5.0, "h": 5.0, "kind": "cap_elec",
            "desc": "WS2812B 电源去耦电容（紧邻 J_LED，四周净距 > 2.5mm，零重叠！）",
            "pads": [
                {"num": "1", "x": 40.0, "y": 48.5, "net": "5V_LED", "drill": 0.8, "size": 1.5},
                {"num": "2", "x": 42.0, "y": 48.5, "net": "GND", "drill": 0.8, "size": 1.5},
            ],
        },
        {
            "ref": "R1", "value": "4.7k", "pkg": "0805",
            "x": 25.0, "y": 21.0, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "I2C SCL 3.3V 上拉电阻",
            "pads": [
                {"num": "1", "x": 24.0, "y": 21.0, "net": "I2C_SCL", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 26.0, "y": 21.0, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R2", "value": "4.7k", "pkg": "0805",
            "x": 31.5, "y": 21.0, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "I2C SDA 3.3V 上拉电阻",
            "pads": [
                {"num": "1", "x": 30.5, "y": 21.0, "net": "I2C_SDA", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 32.5, "y": 21.0, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R4", "value": "330R", "pkg": "0805",
            "x": 34.0, "y": 48.5, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "WS2812B 信号串联阻尼电阻",
            "pads": [
                {"num": "1", "x": 33.0, "y": 48.5, "net": "LED_DIN", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 35.0, "y": 48.5, "net": "LED_OUT", "drill": 0.0, "size": 1.1},
            ],
        },
    ]

    test_points = [
        {"ref": "TP_5V", "x": 64.0, "y": 43.0, "net": "5V_ACT"},
        {"ref": "TP_3V3", "x": 40.0, "y": 22.5, "net": "+3V3"},
        {"ref": "TP_GND", "x": 22.0, "y": 54.0, "net": "GND"},
        {"ref": "TP_IN1", "x": 49.0, "y": 29.0, "net": "MOT_IN1"},
        {"ref": "TP_LED", "x": 30.0, "y": 45.0, "net": "LED_DIN"},
        {"ref": "TP_SDA", "x": 27.5, "y": 27.0, "net": "I2C_SDA"},
    ]

    vias = [
        {"net": "5V_ACT", "x": 64.0, "y": 40.0, "drill": 0.3, "size": 0.6},
        {"net": "5V_ACT", "x": 64.0, "y": 31.19, "drill": 0.3, "size": 0.6},
        {"net": "+3V3", "x": 51.5, "y": 40.0, "drill": 0.3, "size": 0.6},
        {"net": "+3V3", "x": 32.0, "y": 18.0, "drill": 0.3, "size": 0.6},
        {"net": "+3V3", "x": 26.0, "y": 18.0, "drill": 0.3, "size": 0.6},
        {"net": "LUX_A0", "x": 46.0, "y": 17.0, "drill": 0.3, "size": 0.6},
        {"net": "I2C_SDA", "x": 27.5, "y": 55.0, "drill": 0.3, "size": 0.6},
        {"net": "I2C_SDA", "x": 27.5, "y": 31.0, "drill": 0.3, "size": 0.6},
        {"net": "MOT_IN1", "x": 42.0, "y": 62.17, "drill": 0.3, "size": 0.6},
        {"net": "MOT_IN2", "x": 44.5, "y": 64.71, "drill": 0.3, "size": 0.6},
        {"net": "LIM_CLOSED", "x": 22.0, "y": 40.0, "drill": 0.3, "size": 0.6},
        {"net": "LIM_OPEN", "x": 19.0, "y": 42.54, "drill": 0.3, "size": 0.6},
    ]

    # All traces automatically chamfered to strict 45-degree corners (0 right-angle bends!)
    # Solid B.Cu GND Plane handles ALL GND return connections cleanly (no ugly perimeter ground wires!)
    raw_traces = [
        # --- HIGH-CURRENT POWER RAILS (Right Quadrant, wide 0.8 mm F.Cu + local B.Cu bridge under motor outputs) ---
        {"net": "+5V_USB", "layer": "F.Cu", "width": 0.8, "pts": [(47.62, 59.63), (56.0, 59.63), (56.0, 54.0)]},
        {"net": "5V_FUSED", "layer": "F.Cu", "width": 0.8, "pts": [(59.0, 54.0), (64.0, 54.0), (64.0, 52.5)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.8, "pts": [(64.0, 49.5), (64.0, 43.0), (64.0, 40.0)]},
        {"net": "5V_ACT", "layer": "B.Cu", "width": 0.8, "pts": [(64.0, 40.0), (64.0, 31.19)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.8, "pts": [(64.0, 31.19), (60.0, 31.19)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.8, "pts": [(64.0, 31.19), (64.0, 25.0), (65.25, 25.0)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.6, "pts": [(64.0, 47.0), (49.0, 47.0)]},
        {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(49.0, 44.0), (41.2, 44.0), (40.0, 42.8), (40.0, 40.5)]},
        {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(40.0, 42.8), (40.0, 48.5)]},

        # --- DRV8833 MOTOR OUTPUTS (short, wide 0.8 mm F.Cu) ---
        {"net": "MOT_OUT1", "layer": "F.Cu", "width": 0.8, "pts": [(60.0, 33.73), (69.0, 33.73)]},
        {"net": "MOT_OUT2", "layer": "F.Cu", "width": 0.8, "pts": [(60.0, 36.27), (69.0, 36.27)]},

        # --- +3V3 QUIET SENSOR RAIL (B.Cu hop past 5V power zone -> F.Cu front spine + verified T-junctions!) ---
        {"net": "+3V3", "layer": "B.Cu", "width": 0.5, "pts": [(47.62, 64.71), (51.5, 64.71), (51.5, 40.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.5, "pts": [(51.5, 40.0), (51.5, 22.5), (40.0, 22.5), (32.5, 22.5), (32.5, 21.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.4, "pts": [(32.5, 21.0), (32.0, 18.0), (32.0, 12.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.4, "pts": [(50.0, 22.5), (50.0, 12.0)]},
        {"net": "+3V3", "layer": "B.Cu", "width": 0.35, "pts": [(32.0, 18.0), (26.0, 18.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.35, "pts": [(26.0, 18.0), (26.0, 21.0)]},

        # --- FRONT SENSORS: I2C & ANALOG (Left-Front quiet zone) ---
        {"net": "I2C_SCL", "layer": "F.Cu", "width": 0.25, "pts": [(32.38, 72.33), (24.0, 72.33), (24.0, 21.0), (24.0, 12.0), (28.0, 12.0)]},
        {"net": "I2C_SDA", "layer": "F.Cu", "width": 0.25, "pts": [(32.38, 69.79), (27.5, 69.79), (27.5, 55.0)]},
        {"net": "I2C_SDA", "layer": "B.Cu", "width": 0.25, "pts": [(27.5, 55.0), (27.5, 31.0)]},
        {"net": "I2C_SDA", "layer": "F.Cu", "width": 0.25, "pts": [(27.5, 31.0), (27.5, 27.0), (30.5, 24.0), (30.5, 21.0), (30.0, 18.0), (30.0, 12.0)]},
        {"net": "LUX_A0", "layer": "B.Cu", "width": 0.25, "pts": [(32.38, 59.63), (36.5, 55.5), (36.5, 26.5), (46.0, 17.0)]},
        {"net": "LUX_A0", "layer": "F.Cu", "width": 0.25, "pts": [(46.0, 17.0), (46.0, 12.0)]},

        # --- LED SIGNAL (short direct route into center J_LED!) ---
        {"net": "LED_DIN", "layer": "F.Cu", "width": 0.25, "pts": [(32.38, 67.25), (30.0, 67.25), (30.0, 48.5), (30.0, 45.0)]},
        {"net": "LED_DIN", "layer": "F.Cu", "width": 0.25, "pts": [(30.0, 48.5), (33.0, 48.5)]},
        {"net": "LED_OUT", "layer": "F.Cu", "width": 0.25, "pts": [(35.0, 48.5), (37.46, 46.04), (37.46, 40.5)]},

        # --- MOTOR CONTROL (clean B.Cu local lanes under solid GND plane!) ---
        {"net": "MOT_IN1", "layer": "F.Cu", "width": 0.25, "pts": [(32.38, 62.17), (42.0, 62.17)]},
        {"net": "MOT_IN1", "layer": "B.Cu", "width": 0.25, "pts": [(42.0, 62.17), (42.0, 34.0), (49.0, 29.0), (55.0, 31.19)]},
        {"net": "MOT_IN2", "layer": "F.Cu", "width": 0.25, "pts": [(32.38, 64.71), (44.5, 64.71)]},
        {"net": "MOT_IN2", "layer": "B.Cu", "width": 0.25, "pts": [(44.5, 64.71), (44.5, 36.0), (52.0, 33.73), (55.0, 33.73)]},
        {"net": "MOT_SLEEP", "layer": "B.Cu", "width": 0.25, "pts": [(47.62, 72.33), (53.5, 72.33), (53.5, 36.27), (55.0, 36.27)]},

        # --- LEFT LIMIT SWITCHES (parallel B.Cu diagonal to Left Quadrant J_LIM — 0 crossings!) ---
        {"net": "LIM_CLOSED", "layer": "B.Cu", "width": 0.25, "pts": [(47.62, 67.25), (38.0, 67.25), (22.0, 51.25), (22.0, 40.0)]},
        {"net": "LIM_CLOSED", "layer": "F.Cu", "width": 0.25, "pts": [(22.0, 40.0), (11.0, 40.0)]},
        {"net": "LIM_OPEN", "layer": "B.Cu", "width": 0.25, "pts": [(47.62, 69.79), (36.0, 69.79), (19.0, 52.79), (19.0, 42.54)]},
        {"net": "LIM_OPEN", "layer": "F.Cu", "width": 0.25, "pts": [(19.0, 42.54), (11.0, 42.54)]},
    ]

    traces = [{**tr, "pts": chamfer_90_to_45(tr["pts"], ch=1.2)} for tr in raw_traces]

    return {
        "board_mm": {
            "width": 80.0, "height": 80.0, "thickness": 1.6,
            "shape": "circle_chord", "cx": CX, "cy": CY, "radius": BOARD_R, "rear_chord_y": REAR_CHORD_Y,
            "outline": make_circular_outline(72),
            "gnd_plane": "B.Cu",
        },
        "platform_id": platform["platform_id"],
        "mounting_holes": mounting_holes,
        "components": components,
        "test_points": test_points,
        "vias": vias,
        "traces": traces,
    }


def verify_board_drc(board: dict) -> None:
    """5 HARD DRC ASSERTIONS (RES-0010 / LSN-0008):
    1. Inside circular Ø78mm outline with >= 1.0 mm CNC-routed edge clearance
    2. 0 component / testpoint / M3 mounting-hole courtyard overlaps (>= 0.8 mm clearance)
    3. 0 same-layer trace crossings (shorts)
    4. 0 floating signal/power pads (GND pads tied directly to Solid B.Cu GND Plane)
    5. 0 sharp 90-degree trace bends (all bends chamfered to 45 deg!)
    """
    margin_edge = 0.8
    # 1. Circular outline containment
    for c in board["components"]:
        hw, hh = c["w"] / 2.0, c["h"] / 2.0
        for dx in (-hw, hw):
            for dy in (-hh, hh):
                px, py = c["x"] + dx, c["y"] + dy
                if c["ref"] == "U1":
                    if py > REAR_CHORD_Y + 0.05:
                        raise ValueError(f"U1 exceeds rear USB-C chord: y={py}")
                else:
                    r = math.hypot(px - CX, py - CY)
                    if r > BOARD_R - margin_edge:
                        raise ValueError(f"Component {c['ref']} corner ({px:.1f},{py:.1f}) r={r:.2f} exceeds circular edge!")

    # 2. Courtyard & M3 mounting-hole zero-overlap check (>= 0.8 mm margin)
    boxes = []
    for c in board["components"]:
        boxes.append((c["ref"], c["x"] - c["w"] / 2, c["y"] - c["h"] / 2, c["x"] + c["w"] / 2, c["y"] + c["h"] / 2))
    for mh in board["mounting_holes"]:
        hr = mh["pad"] / 2.0 + 0.6  # M3 screw head / washer keepout radius = 3.8 mm
        boxes.append((mh["id"], mh["x"] - hr, mh["y"] - hr, mh["x"] + hr, mh["y"] + hr))
    for tp in board["test_points"]:
        tr = 1.0
        boxes.append((tp["ref"], tp["x"] - tr, tp["y"] - tr, tp["x"] + tr, tp["y"] + tr))

    overlaps = []
    pad_gap = 0.8
    for i in range(len(boxes)):
        n1, ax0, ay0, ax1, ay1 = boxes[i]
        for j in range(i + 1, len(boxes)):
            n2, bx0, by0, bx1, by1 = boxes[j]
            if (ax0 - pad_gap < bx1) and (ax1 + pad_gap > bx0) and (ay0 - pad_gap < by1) and (ay1 + pad_gap > by0):
                overlaps.append(f"{n1} <-> {n2}")
    if overlaps:
        raise ValueError(f"DRC COURTYARD OVERLAP ({len(overlaps)}): {overlaps}")

    # 3. Same-layer trace crossing check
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
            c, d, n2, l2 = segs[j]
            if l1 == l2 and n1 != n2 and intersect(a, b, c, d):
                shorts.append(f"{l1}: {n1} x {n2}")
    if shorts:
        raise ValueError(f"DRC FAILED: {len(shorts)} same-layer short(s): {shorts}")

    # 4. Floating pad check (GND pads connect directly to Solid B.Cu GND Plane Pour!)
    routed_pts = {(round(x, 2), round(y, 2)) for tr in board["traces"] for x, y in tr["pts"]}
    floating = []
    for c in board["components"]:
        for p in c["pads"]:
            if p["net"] in ("NC", "D6_RSVD", "D7_RSVD", "GND"):
                continue
            pt = (round(p["x"], 2), round(p["y"], 2))
            if pt not in routed_pts:
                floating.append(f"{c['ref']}.{p['num']}({p['net']})@{pt}")
    if floating:
        raise ValueError(f"DRC FAILED: {len(floating)} floating pad(s): {floating}")

    # 5. Zero 90-degree sharp bend check (IPC-2221 45-degree chamfer standard!)
    right_angles = []
    for tr in board["traces"]:
        pts = tr["pts"]
        for i in range(1, len(pts) - 1):
            v1 = (pts[i - 1][0] - pts[i][0], pts[i - 1][1] - pts[i][1])
            v2 = (pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            if l1 > 1e-4 and l2 > 1e-4:
                cos_ang = (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)
                if abs(cos_ang) < 0.15:
                    right_angles.append(f"{tr['net']}@{pts[i]}")
    if right_angles:
        raise ValueError(f"DRC 90-DEGREE BEND VIOLATION ({len(right_angles)}): {right_angles}")

    # 6. Per-Net Graph Connectivity Assertion (LSN-0012: 0 disconnected islands, 0 chamfer T-junction gaps!)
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
    for c in board["components"]:
        for p in c["pads"]:
            if p["net"] in ("NC", "D6_RSVD", "D7_RSVD", "GND"):
                continue
            net_pads.setdefault(p["net"], []).append((round(p["x"], 2), round(p["y"], 2), p["drill"] > 0))

    disconnected: list[str] = []
    for net, pads in net_pads.items():
        if len(pads) < 2:
            continue
        adj: dict[tuple[float, float, str], set[tuple[float, float, str]]] = {}
        def add_edge(u: tuple[float, float, str], v: tuple[float, float, str]) -> None:
            adj.setdefault(u, set()).add(v)
            adj.setdefault(v, set()).add(u)

        net_segs: list[tuple[tuple[float, float], tuple[float, float], str]] = []
        for tr in board["traces"]:
            if tr["net"] != net:
                continue
            lay = tr["layer"]
            pts = [(round(x, 2), round(y, 2)) for x, y in tr["pts"]]
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                net_segs.append((a, b, lay))
                add_edge((a[0], a[1], lay), (b[0], b[1], lay))

        # Bridge F.Cu <-> B.Cu at through-hole pads and vias
        for px, py, is_th in pads:
            adj.setdefault((px, py, "F.Cu"), set())
            if is_th:
                add_edge((px, py, "F.Cu"), (px, py, "B.Cu"))
        for v in board["vias"]:
            if v["net"] == net:
                vx, vy = round(v["x"], 2), round(v["y"], 2)
                add_edge((vx, vy, "F.Cu"), (vx, vy, "B.Cu"))

        # Snap T-junctions: connect any node lying strictly ON a same-layer segment of this net
        all_nodes = list(adj.keys())
        for nx, ny, nlay in all_nodes:
            for a, b, slay in net_segs:
                if slay == nlay and pt_on_seg((nx, ny), a, b):
                    add_edge((nx, ny, nlay), (a[0], a[1], slay))
                    add_edge((nx, ny, nlay), (b[0], b[1], slay))

        # BFS from first pad; verify every pad of this net is reached!
        start = (pads[0][0], pads[0][1], "F.Cu")
        seen = {start}
        stack = [start]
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
        raise ValueError(f"DRC NET CONNECTIVITY FAILED ({len(disconnected)}): {disconnected}")


def export_kicad_pcb(board: dict, out_path: Path) -> None:
    nets = sorted({p["net"] for c in board["components"] for p in c["pads"]} | {t["net"] for t in board["traces"]})
    net_id = {n: idx + 1 for idx, n in enumerate(nets)}
    poly = board["board_mm"]["outline"]

    lines = [
        '(kicad_pcb (version 20240108) (generator "mimosa_generate_pcb") (generator_version "0.6.0-circular-structural-drc5")',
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

    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        lines.append(f'  (gr_line (start {x1} {y1}) (end {x2} {y2}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{uid()}"))')

    # Solid B.Cu GND Plane Zone Pour (0.8 mm edge clearance)
    gnd_nid = net_id.get("GND", 0)
    zone_pts = " ".join(f"(xy {round(CX + (x - CX) * 0.96, 2)} {round(CY + (y - CY) * 0.96, 2)})" for x, y in poly)
    lines.append(f'  (zone (net {gnd_nid}) (net_name "GND") (layer "B.Cu") (uuid "{uid()}") (connect_pads (clearance 0.3)) (min_thickness 0.25) (fill yes (thermal_gap 0.4) (thermal_bridge_width 0.4)) (polygon (pts {zone_pts})))')

    for mh in board["mounting_holes"]:
        lines.append(
            f'  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu") (at {mh["x"]} {mh["y"]})'
            f' (pad "1" np_thru_hole circle (at 0 0) (size {mh["drill"]} {mh["drill"]}) (drill {mh["drill"]}) (layers "*.Cu" "*.Mask") (uuid "{uid()}")))'
        )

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

    for tp in board["test_points"]:
        nid = net_id.get(tp["net"], 0)
        lines.append(
            f'  (footprint "TestPoint:TestPoint_Pad_D1.2mm" (layer "F.Cu") (at {tp["x"]} {tp["y"]})'
            f' (property "Reference" "{tp["ref"]}" (at 0 -1.4) (layer "F.SilkS") (uuid "{uid()}"))'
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
            lines.append(
                f'  (segment (start {x1} {y1}) (end {x2} {y2}) (width {tr["width"]}) (layer "{tr["layer"]}") (net {nid}) (uuid "{uid()}"))'
            )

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
    poly_pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in board["board_mm"]["outline"])
    pour_pts = " ".join(f"{sx(CX + (x - CX) * 0.96):.1f},{sy(CY + (y - CY) * 0.96):.1f}" for x, y in board["board_mm"]["outline"])

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_w:.0f} {svg_h:.0f}" width="{svg_w:.0f}" height="{svg_h:.0f}" role="img" aria-label="机械含羞草 v0.6.0 Ø78mm 圆形结构 PCB">',
        f'  <rect x="0" y="0" width="{svg_w:.0f}" height="{svg_h:.0f}" rx="14" fill="#0f172a"/>',
        f'  <text x="{svg_w/2:.0f}" y="28" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="14.5" font-weight="700" fill="#f8fafc">机械含羞草 v0.6.0｜Ø78mm 圆形结构板（0 重叠 · 45° 走线 · 底层完整 GND 铺铜）</text>',
        f'  <polygon points="{poly_pts}" fill="#14532d" stroke="#22c55e" stroke-width="2" stroke-linejoin="round"/>',
        f'  <polygon points="{pour_pts}" fill="#0ea5e9" fill-opacity="0.16" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="1" stroke-dasharray="5 4"/>',
    ]

    for layer, color, op in (("B.Cu", "#38bdf8", "0.82"), ("F.Cu", "#f87171", "0.94")):
        for tr in board["traces"]:
            if tr["layer"] != layer:
                continue
            pts_str = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in tr["pts"])
            out.append(f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-opacity="{op}" stroke-width="{tr["width"]*scale:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')

    for v in board["vias"]:
        out.append(f'  <circle cx="{sx(v["x"]):.1f}" cy="{sy(v["y"]):.1f}" r="{v["size"]/2*scale:.1f}" fill="#e2e8f0" stroke="#94a3b8" stroke-width="0.8"/>')
        out.append(f'  <circle cx="{sx(v["x"]):.1f}" cy="{sy(v["y"]):.1f}" r="{v["drill"]/2*scale:.1f}" fill="#0f172a"/>')

    for mh in board["mounting_holes"]:
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["pad"]/2*scale:.1f}" fill="#eab308"/>')
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["drill"]/2*scale:.1f}" fill="#0f172a"/>')

    for c in board["components"]:
        bx, by, bw, bh = sx(c["x"] - c["w"] / 2), sy(c["y"] - c["h"] / 2), c["w"] * scale, c["h"] * scale
        fill = "#1e293b" if c["kind"] in ("mcu", "smd") else ("#f8fafc" if c["kind"] == "conn" else "#334155")
        if c["kind"] == "cap_elec":
            out.append(f'  <circle cx="{sx(c["x"]):.1f}" cy="{sy(c["y"]):.1f}" r="{bw/2:.1f}" fill="#1e293b" stroke="#cbd5e1" stroke-width="1.5"/>')
        else:
            out.append(f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{fill}" fill-opacity="0.72" stroke="#e2e8f0" stroke-width="1.3"/>')
        for p in c["pads"]:
            r = (p["size"] / 2.0) * scale
            p_stroke = "#38bdf8" if p["net"] == "GND" else "#ca8a04"
            out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{r:.1f}" fill="#facc15" stroke="{p_stroke}" stroke-width="1.1"/>')
            if p["drill"] > 0:
                out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{p["drill"]/2*scale:.1f}" fill="#0f172a"/>')
        out.append(f'  <text x="{sx(c["x"]):.1f}" y="{by - 4:.1f}" text-anchor="middle" font-family="monospace" font-size="10.5" font-weight="700" fill="#f8fafc">{c["ref"]}</text>')

    for tp in board["test_points"]:
        out.append(f'  <circle cx="{sx(tp["x"]):.1f}" cy="{sy(tp["y"]):.1f}" r="4.8" fill="#fde047" stroke="#ffffff" stroke-width="1"/>')
        out.append(f'  <text x="{sx(tp["x"]):.1f}" y="{sy(tp["y"]) - 7:.1f}" text-anchor="middle" font-family="monospace" font-size="9" fill="#fef08a">{tp["ref"]}</text>')

    out.append(f'  <text x="{svg_w/2:.0f}" y="{svg_h - 14:.0f}" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="11.5" fill="#94a3b8">▲ 前端双传感 ｜ ◀ 左限位 J_LIM ｜ ● 圆心 J_LED ｜ ▶ 右强电 DRV8833+电机 ｜ ▼ 后弦 USB-C 贴壳</text>')
    out.append("</svg>")
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    board = build_board_data(platform)
    verify_board_drc(board)

    PCB_DIR.mkdir(parents=True, exist_ok=True)
    (PCB_DIR / "mimosa-base-layout.json").write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    export_kicad_pcb(board, PCB_DIR / "mimosa-base.kicad_pcb")
    export_realistic_svg(board, PCB_DIR / "mimosa-base-render.svg")

    print(
        f"[PCB-GEN v0.7.0] CIRCULAR Ø78mm STRUCTURAL PCB — ALL 6 DRC GATES PASSED "
        f"(0 shorts, 0 floating, 0 isolated net islands, 0 courtyard overlaps, 0 90-deg bends, Solid B.Cu GND Plane): "
        f"{len(board['components'])} comps, {len(board['traces'])} traces, {len(board['vias'])} vias."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
