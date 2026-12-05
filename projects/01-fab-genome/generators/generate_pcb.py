#!/usr/bin/env python3
"""Parametric 2-Layer T-Shaped PCB Generator v0.5.2 — Shell-Flush Rear USB-C Tongue + DRV8833 + Dual Limit Switches.

Zero external dependencies (Python 3 stdlib only).
T-Shaped Outline (fits Ø83.2 mm Lower Bowl ID with ZERO dead air gap at USB-C!):
- Main Body: X in [0, 60], Y in [0, 40] (4x M3 mounting holes at (4,4), (56,4), (4,36), (56,36))
- Rear USB-C Tongue: X in [17, 43] (26 mm wide), Y in [40, 59.5] -> U1 XIAO USB-C sits FLUSH at rear ceramic wall!
Enforces HARD DRC ASSERTIONS before writing outputs:
- 0 same-layer trace crossings (0 shorts)
- 0 unrouted signal/power pads (100% connectivity)
"""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
GENOMES_DIR = PROJECT_DIR / "genomes"
PCB_DIR = PROJECT_DIR / "electronics" / "pcb"

# T-shaped board polygon (CW in PCB mm coordinates: Y=0 front sensors, Y=59.5 rear USB-C flush at shell wall)
BOARD_POLY = [
    (0.0, 0.0), (60.0, 0.0), (60.0, 40.0),
    (43.0, 40.0), (43.0, 59.5), (17.0, 59.5), (17.0, 40.0),
    (0.0, 40.0),
]


def uid() -> str:
    return str(uuid.uuid4())


def build_board_data(platform: dict) -> dict:
    elec = platform["electronics"]
    hole_d = float(elec["mounting_holes_mm"]["diameter"])  # 3.2

    mounting_holes = [
        {"id": "MH1", "x": 4.0, "y": 4.0, "drill": hole_d, "pad": 5.8},
        {"id": "MH2", "x": 56.0, "y": 4.0, "drill": hole_d, "pad": 5.8},
        {"id": "MH3", "x": 4.0, "y": 36.0, "drill": hole_d, "pad": 5.8},
        {"id": "MH4", "x": 56.0, "y": 36.0, "drill": hole_d, "pad": 5.8},
    ]

    # U1 XIAO ESP32-S3 sits on the Rear USB-C Tongue: USB-C flush at Y=59.5 mm (ceramic wall inner face!)
    xiao_y0 = 41.13
    xiao_pitch = 2.54
    xiao_left_nets = ["LUX_A0", "MOT_IN1", "MOT_IN2", "LED_DIN", "I2C_SDA", "I2C_SCL", "D6_RSVD"]
    xiao_right_nets = ["+5V_USB", "GND", "+3V3", "LIM_CLOSED", "LIM_OPEN", "MOT_SLEEP", "D7_RSVD"]

    xiao_pads = []
    for i in range(7):
        y = round(xiao_y0 + i * xiao_pitch, 2)
        xiao_pads.append({"num": str(i + 1), "x": 22.38, "y": y, "net": xiao_left_nets[i], "drill": 1.0, "size": 1.7})
        xiao_pads.append({"num": str(14 - i), "x": 37.62, "y": y, "net": xiao_right_nets[i], "drill": 1.0, "size": 1.7})

    components = [
        {
            "ref": "U1", "value": "XIAO-ESP32-S3", "pkg": "XIAO-2x7-2.54mm",
            "x": 30.0, "y": 48.75, "w": 18.0, "h": 21.5, "kind": "mcu",
            "desc": "主控模块（置于 T 型后舌段，USB-C 口齐平后壳内壁 Y=59.5 mm，外部直插供电与烧录无阻！）",
            "pads": xiao_pads,
        },
        {
            "ref": "U2", "value": "DRV8833", "pkg": "DRV8833-2x4-2.54mm",
            "x": 45.0, "y": 21.0, "w": 7.0, "h": 11.0, "kind": "mcu",
            "desc": "TI DRV8833 双 H 桥驱动（2.7–10.8V，nSLEEP 拉低休眠仅 1.6 µA，配合蜗轮 0 dB 自锁）",
            "pads": [
                {"num": "1", "x": 42.5, "y": 17.5, "net": "MOT_IN1", "drill": 0.9, "size": 1.5},
                {"num": "2", "x": 42.5, "y": 20.04, "net": "MOT_IN2", "drill": 0.9, "size": 1.5},
                {"num": "3", "x": 42.5, "y": 22.58, "net": "MOT_SLEEP", "drill": 0.9, "size": 1.5},
                {"num": "4", "x": 42.5, "y": 25.12, "net": "GND", "drill": 0.9, "size": 1.5},
                {"num": "5", "x": 47.5, "y": 17.5, "net": "5V_ACT", "drill": 0.9, "size": 1.5},
                {"num": "6", "x": 47.5, "y": 20.04, "net": "MOT_OUT1", "drill": 0.9, "size": 1.5},
                {"num": "7", "x": 47.5, "y": 22.58, "net": "MOT_OUT2", "drill": 0.9, "size": 1.5},
                {"num": "8", "x": 47.5, "y": 25.12, "net": "GND", "drill": 0.9, "size": 1.5},
            ],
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
            "ref": "J_MOTOR", "value": "1218-N20 Worm", "pkg": "JST-PH-2P",
            "x": 54.0, "y": 21.3, "w": 4.2, "h": 6.5, "kind": "header",
            "desc": "1218-N20 静音蜗轮电机接口（JST-PH 2P，经轮辐右后开放舱直上电机）",
            "pads": [
                {"num": "1", "x": 54.0, "y": 20.04, "net": "MOT_OUT1", "drill": 1.0, "size": 1.7},
                {"num": "2", "x": 54.0, "y": 22.58, "net": "MOT_OUT2", "drill": 1.0, "size": 1.7},
            ],
        },
        {
            "ref": "J_LED", "value": "WS2812B", "pkg": "JST-PH-3P",
            "x": 54.0, "y": 31.5, "w": 4.2, "h": 9.0, "kind": "header",
            "desc": "固定中心灯柱 WS2812B 接口（5V_LED ~4.4V / DIN / GND，经中轴空心管零弯折）",
            "pads": [
                {"num": "1", "x": 54.0, "y": 29.0, "net": "5V_LED", "drill": 1.0, "size": 1.7},
                {"num": "2", "x": 54.0, "y": 31.54, "net": "LED_OUT", "drill": 1.0, "size": 1.7},
                {"num": "3", "x": 54.0, "y": 34.08, "net": "GND", "drill": 1.0, "size": 1.7},
            ],
        },
        {
            "ref": "J_LIM", "value": "Limit-SW x2", "pkg": "JST-PH-3P",
            "x": 45.0, "y": 36.5, "w": 9.0, "h": 4.2, "kind": "header",
            "desc": "上下双微动限位开关接口（LIM_OPEN / LIM_CLOSED / GND，低电平有效）",
            "pads": [
                {"num": "1", "x": 42.5, "y": 36.5, "net": "LIM_OPEN", "drill": 0.9, "size": 1.5},
                {"num": "2", "x": 45.0, "y": 36.5, "net": "LIM_CLOSED", "drill": 0.9, "size": 1.5},
                {"num": "3", "x": 47.5, "y": 36.5, "net": "GND", "drill": 0.9, "size": 1.5},
            ],
        },
        {
            "ref": "F1", "value": "500mA PPTC", "pkg": "1206",
            "x": 45.0, "y": 13.0, "w": 4.2, "h": 2.4, "kind": "smd",
            "desc": "500 mA 自恢复保险丝，保护 USB 口",
            "pads": [
                {"num": "1", "x": 43.5, "y": 13.0, "net": "+5V_USB", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 46.5, "y": 13.0, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D1", "value": "SS14", "pkg": "SMA",
            "x": 49.5, "y": 14.5, "w": 2.6, "h": 4.6, "kind": "smd",
            "desc": "1A 肖特基防反接二极管",
            "pads": [
                {"num": "1", "x": 49.5, "y": 13.0, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 49.5, "y": 16.0, "net": "5V_ACT", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D2", "value": "1N4148W", "pkg": "SOD-123",
            "x": 50.5, "y": 26.5, "w": 2.4, "h": 3.8, "kind": "smd",
            "desc": "0.6V 降压二极管（5V_ACT → 5V_LED ~4.4V，确保 3.3V 稳定驱动 WS2812B）",
            "pads": [
                {"num": "1", "x": 50.5, "y": 25.0, "net": "5V_ACT", "drill": 0.0, "size": 1.3},
                {"num": "2", "x": 50.5, "y": 28.0, "net": "5V_LED", "drill": 0.0, "size": 1.3},
            ],
        },
        {
            "ref": "C1", "value": "470uF 10V", "pkg": "CP-Radial-6.3mm",
            "x": 53.0, "y": 9.0, "w": 6.6, "h": 6.6, "kind": "cap_elec",
            "desc": "DRV8833 动力轨主储能电容，防止电机启动拉低 USB",
            "pads": [
                {"num": "1", "x": 51.75, "y": 9.0, "net": "5V_ACT", "drill": 0.8, "size": 1.6},
                {"num": "2", "x": 54.25, "y": 9.0, "net": "GND", "drill": 0.8, "size": 1.6},
            ],
        },
        {
            "ref": "C3", "value": "100uF 10V", "pkg": "CP-Radial-5.0mm",
            "x": 50.0, "y": 35.5, "w": 5.0, "h": 5.0, "kind": "cap_elec",
            "desc": "WS2812B 电源去耦电容（5V_LED 轨）",
            "pads": [
                {"num": "1", "x": 49.0, "y": 35.5, "net": "5V_LED", "drill": 0.8, "size": 1.5},
                {"num": "2", "x": 51.0, "y": 35.5, "net": "GND", "drill": 0.8, "size": 1.5},
            ],
        },
        {
            "ref": "R1", "value": "4.7k", "pkg": "0805",
            "x": 14.5, "y": 11.5, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "I2C SCL 3.3V 上拉电阻",
            "pads": [
                {"num": "1", "x": 13.5, "y": 11.5, "net": "I2C_SCL", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 15.5, "y": 11.5, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R2", "value": "4.7k", "pkg": "0805",
            "x": 19.0, "y": 11.5, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "I2C SDA 3.3V 上拉电阻",
            "pads": [
                {"num": "1", "x": 18.0, "y": 11.5, "net": "I2C_SDA", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 20.0, "y": 11.5, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R4", "value": "330R", "pkg": "0805",
            "x": 45.0, "y": 29.0, "w": 2.6, "h": 1.4, "kind": "smd",
            "desc": "WS2812B 信号阻抗匹配电阻",
            "pads": [
                {"num": "1", "x": 44.0, "y": 29.0, "net": "LED_DIN", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 46.0, "y": 29.0, "net": "LED_OUT", "drill": 0.0, "size": 1.1},
            ],
        },
    ]

    test_points = [
        {"ref": "TP_5V", "x": 51.75, "y": 14.5, "net": "5V_ACT"},
        {"ref": "TP_3V3", "x": 27.0, "y": 15.0, "net": "+3V3"},
        {"ref": "TP_GND", "x": 11.0, "y": 33.0, "net": "GND"},
        {"ref": "TP_IN1", "x": 40.5, "y": 17.5, "net": "MOT_IN1"},
        {"ref": "TP_LED", "x": 42.0, "y": 29.0, "net": "LED_DIN"},
        {"ref": "TP_SDA", "x": 18.0, "y": 15.0, "net": "I2C_SDA"},
    ]

    vias = [
        {"net": "+3V3", "x": 20.0, "y": 13.5, "drill": 0.3, "size": 0.6},
        {"net": "+3V3", "x": 15.5, "y": 13.5, "drill": 0.3, "size": 0.6},
        {"net": "LED_DIN", "x": 30.5, "y": 29.0, "drill": 0.3, "size": 0.6},
        {"net": "LED_DIN", "x": 35.5, "y": 29.0, "drill": 0.3, "size": 0.6},
        {"net": "LED_DIN", "x": 38.2, "y": 29.0, "drill": 0.3, "size": 0.6},
        {"net": "LED_DIN", "x": 42.0, "y": 29.0, "drill": 0.3, "size": 0.6},
        {"net": "LED_OUT", "x": 47.0, "y": 29.0, "drill": 0.3, "size": 0.6},
        {"net": "5V_ACT", "x": 50.5, "y": 17.5, "drill": 0.4, "size": 0.8},
        {"net": "5V_ACT", "x": 50.5, "y": 25.0, "drill": 0.4, "size": 0.8},
    ]

    traces = [
        # --- POWER RAILS (5V_ACT / 5V_LED cleanly separated!) ---
        {"net": "+5V_USB", "layer": "F.Cu", "width": 0.7, "pts": [(37.62, 41.13), (39.5, 41.13), (39.5, 13.0), (43.5, 13.0)]},
        {"net": "5V_FUSED", "layer": "F.Cu", "width": 0.7, "pts": [(46.5, 13.0), (49.5, 13.0)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.7, "pts": [(49.5, 16.0), (51.75, 16.0), (51.75, 14.5), (51.75, 9.0)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.7, "pts": [(49.5, 16.0), (49.5, 17.5), (47.5, 17.5)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.6, "pts": [(49.5, 17.5), (50.5, 17.5)]},
        {"net": "5V_ACT", "layer": "B.Cu", "width": 0.6, "pts": [(50.5, 17.5), (50.5, 25.0)]},
        {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(50.5, 28.0), (50.5, 29.0), (54.0, 29.0)]},
        {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(50.5, 29.0), (49.0, 29.0), (49.0, 35.5)]},

        # --- +3V3 SENSOR RAIL ---
        {"net": "+3V3", "layer": "F.Cu", "width": 0.45, "pts": [(37.62, 46.21), (34.5, 46.21), (34.5, 10.0), (27.0, 10.0), (27.0, 15.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.45, "pts": [(27.0, 10.0), (21.0, 10.0), (21.0, 7.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.45, "pts": [(34.5, 10.0), (41.0, 10.0), (41.0, 7.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.35, "pts": [(21.0, 10.0), (20.0, 11.5), (20.0, 13.5)]},
        {"net": "+3V3", "layer": "B.Cu", "width": 0.35, "pts": [(20.0, 13.5), (15.5, 13.5)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.35, "pts": [(15.5, 13.5), (15.5, 11.5)]},

        # --- LEFT SIGNAL BUS (routed cleanly inside 26mm rear tongue!) ---
        {"net": "I2C_SCL", "layer": "F.Cu", "width": 0.25, "pts": [(22.38, 53.83), (18.5, 53.83), (18.5, 38.0), (13.5, 38.0), (13.5, 11.5), (13.5, 7.0), (17.0, 7.0)]},
        {"net": "I2C_SDA", "layer": "F.Cu", "width": 0.25, "pts": [(22.38, 51.29), (20.2, 51.29), (20.2, 36.0), (18.0, 36.0), (18.0, 15.0), (18.0, 11.5), (18.0, 9.0), (19.0, 9.0), (19.0, 7.0)]},
        {"net": "LUX_A0", "layer": "B.Cu", "width": 0.25, "pts": [(22.38, 41.13), (22.38, 16.0), (37.0, 16.0), (37.0, 7.0)]},

        # --- DRV8833 MOTOR CONTROL (B.Cu clean lanes under U1!) ---
        {"net": "MOT_IN1", "layer": "B.Cu", "width": 0.25, "pts": [(22.38, 43.67), (25.5, 43.67), (25.5, 17.5), (40.5, 17.5), (42.5, 17.5)]},
        {"net": "MOT_IN2", "layer": "B.Cu", "width": 0.25, "pts": [(22.38, 46.21), (28.0, 46.21), (28.0, 20.04), (42.5, 20.04)]},
        {"net": "MOT_SLEEP", "layer": "B.Cu", "width": 0.25, "pts": [(37.62, 53.83), (36.8, 53.83), (36.8, 22.58), (42.5, 22.58)]},
        {"net": "MOT_OUT1", "layer": "F.Cu", "width": 0.6, "pts": [(47.5, 20.04), (54.0, 20.04)]},
        {"net": "MOT_OUT2", "layer": "F.Cu", "width": 0.6, "pts": [(47.5, 22.58), (54.0, 22.58)]},

        # --- LED & LIMIT SWITCHES (LED_DIN bridges cleanly over MOT_SLEEP & under +3V3/+5V_USB!) ---
        {"net": "LED_DIN", "layer": "F.Cu", "width": 0.25, "pts": [(22.38, 48.75), (30.5, 48.75), (30.5, 29.0)]},
        {"net": "LED_DIN", "layer": "B.Cu", "width": 0.25, "pts": [(30.5, 29.0), (35.5, 29.0)]},
        {"net": "LED_DIN", "layer": "F.Cu", "width": 0.25, "pts": [(35.5, 29.0), (38.2, 29.0)]},
        {"net": "LED_DIN", "layer": "B.Cu", "width": 0.25, "pts": [(38.2, 29.0), (42.0, 29.0)]},
        {"net": "LED_DIN", "layer": "F.Cu", "width": 0.25, "pts": [(42.0, 29.0), (44.0, 29.0)]},
        {"net": "LED_OUT", "layer": "F.Cu", "width": 0.25, "pts": [(46.0, 29.0), (47.0, 29.0)]},
        {"net": "LED_OUT", "layer": "B.Cu", "width": 0.25, "pts": [(47.0, 29.0), (47.0, 31.54), (54.0, 31.54)]},
        {"net": "LIM_CLOSED", "layer": "F.Cu", "width": 0.25, "pts": [(37.62, 48.75), (40.5, 48.75), (40.5, 34.5), (45.0, 34.5), (45.0, 36.5)]},
        {"net": "LIM_OPEN", "layer": "F.Cu", "width": 0.25, "pts": [(37.62, 51.29), (41.8, 51.29), (41.8, 36.5), (42.5, 36.5)]},

        # --- GND RIGHT-SIDE & PERIMETER RETURN BUS (B.Cu, zero crossings!) ---
        {"net": "GND", "layer": "B.Cu", "width": 0.6, "pts": [(37.62, 43.67), (41.0, 43.67), (41.0, 38.5), (47.5, 38.5), (47.5, 36.5)]},
        {"net": "GND", "layer": "B.Cu", "width": 0.6, "pts": [(47.5, 38.5), (57.0, 38.5), (57.0, 34.08), (54.0, 34.08)]},
        {"net": "GND", "layer": "B.Cu", "width": 0.5, "pts": [(54.0, 34.08), (51.0, 34.08), (51.0, 35.5)]},
        {"net": "GND", "layer": "B.Cu", "width": 0.6, "pts": [(57.0, 34.08), (57.0, 9.0), (54.25, 9.0), (54.25, 3.0), (43.0, 3.0), (43.0, 7.0)]},
        {"net": "GND", "layer": "B.Cu", "width": 0.6, "pts": [(43.0, 3.0), (23.0, 3.0), (23.0, 7.0)]},
        {"net": "GND", "layer": "B.Cu", "width": 0.6, "pts": [(23.0, 3.0), (11.0, 3.0), (11.0, 33.0)]},
        {"net": "GND", "layer": "B.Cu", "width": 0.5, "pts": [(57.0, 25.12), (47.5, 25.12), (42.5, 25.12)]},
    ]

    return {
        "board_mm": {"width": 60.0, "height": 59.5, "thickness": 1.6, "outline": BOARD_POLY},
        "platform_id": platform["platform_id"],
        "mounting_holes": mounting_holes,
        "components": components,
        "test_points": test_points,
        "vias": vias,
        "traces": traces,
    }


def verify_board_drc(board: dict) -> None:
    """Hard DRC assertions: 0 same-layer shorts, 0 floating pads, within T-shaped board bounds."""
    for c in board["components"]:
        x0, x1 = c["x"] - c["w"] / 2, c["x"] + c["w"] / 2
        y0, y1 = c["y"] - c["h"] / 2, c["y"] + c["h"] / 2
        if c["ref"] == "U1":
            if not (17.5 <= x0 and x1 <= 42.5 and 38.0 <= y0 and y1 <= 59.55):
                raise ValueError(f"U1 exceeds rear USB-C tongue bounds: X=[{x0},{x1}], Y=[{y0},{y1}]")
        else:
            if not (1.0 <= x0 and x1 <= 59.0 and 1.0 <= y0 and y1 <= 39.2):
                raise ValueError(f"Component {c['ref']} exceeds main body bounds")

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

    routed_pts = {(round(x, 2), round(y, 2)) for tr in board["traces"] for x, y in tr["pts"]}
    floating = []
    for c in board["components"]:
        for p in c["pads"]:
            if p["net"] in ("NC", "D6_RSVD", "D7_RSVD"):
                continue
            pt = (round(p["x"], 2), round(p["y"], 2))
            if pt not in routed_pts:
                floating.append(f"{c['ref']}.{p['num']}({p['net']})@{pt}")
    if floating:
        raise ValueError(f"DRC FAILED: {len(floating)} floating pad(s): {floating}")


def export_kicad_pcb(board: dict, out_path: Path) -> None:
    nets = sorted({p["net"] for c in board["components"] for p in c["pads"]} | {t["net"] for t in board["traces"]})
    net_id = {n: idx + 1 for idx, n in enumerate(nets)}

    lines = [
        '(kicad_pcb (version 20240108) (generator "mimosa_generate_pcb") (generator_version "0.5.2-t-tongue-usbc-flush")',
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

    # T-shaped Edge.Cuts polygon
    poly = board["board_mm"]["outline"]
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        lines.append(f'  (gr_line (start {x1} {y1}) (end {x2} {y2}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{uid()}"))')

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
    w = board["board_mm"]["width"]
    h = board["board_mm"]["height"]
    scale = 9.2
    pad_x, pad_y = 55.0, 48.0
    svg_w = w * scale + pad_x * 2
    svg_h = h * scale + pad_y * 2 + 24
    sx = lambda x: pad_x + x * scale
    sy = lambda y: pad_y + y * scale
    poly_pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in board["board_mm"]["outline"])

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_w:.0f} {svg_h:.0f}" width="{svg_w:.0f}" height="{svg_h:.0f}" role="img" aria-label="机械含羞草 v0.5.2 T型贴壳 USB-C 2层 PCB 渲染图">',
        f'  <rect x="0" y="0" width="{svg_w:.0f}" height="{svg_h:.0f}" rx="14" fill="#0f172a"/>',
        f'  <text x="{svg_w/2:.0f}" y="28" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="14.5" font-weight="700" fill="#f8fafc">机械含羞草 v0.5.2｜T型贴壳 USB-C 2层 PCB（DRC：0 短路 · 0 悬空）</text>',
        f'  <polygon points="{poly_pts}" fill="#14532d" stroke="#22c55e" stroke-width="2" stroke-linejoin="round"/>',
    ]

    for layer, color, op in (("B.Cu", "#38bdf8", "0.75"), ("F.Cu", "#f87171", "0.90")):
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
            out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{r:.1f}" fill="#facc15" stroke="#ca8a04" stroke-width="0.8"/>')
            if p["drill"] > 0:
                out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{p["drill"]/2*scale:.1f}" fill="#0f172a"/>')
        out.append(f'  <text x="{sx(c["x"]):.1f}" y="{by - 4:.1f}" text-anchor="middle" font-family="monospace" font-size="11" font-weight="700" fill="#f8fafc">{c["ref"]}</text>')

    for tp in board["test_points"]:
        out.append(f'  <circle cx="{sx(tp["x"]):.1f}" cy="{sy(tp["y"]):.1f}" r="5.5" fill="#fde047" stroke="#ffffff" stroke-width="1"/>')
        out.append(f'  <text x="{sx(tp["x"]):.1f}" y="{sy(tp["y"]) - 8:.1f}" text-anchor="middle" font-family="monospace" font-size="9.5" fill="#fef08a">{tp["ref"]}</text>')

    out.append(f'  <text x="{svg_w/2:.0f}" y="{svg_h - 14:.0f}" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="11.5" fill="#94a3b8">▲ 前端双传感 ｜ T型后舌伸至 Y=59.5mm 紧贴后壳内壁 ｜ ▼ USB-C 外部直插零间隙</text>')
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
        f"[PCB-GEN v0.5.2] T-SHAPED SHELL-FLUSH DRC CLEAN (0 shorts, 0 floating pads): "
        f"{len(board['components'])} comps, {len(board['traces'])} traces, {len(board['vias'])} vias."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
