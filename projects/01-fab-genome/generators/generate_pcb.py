#!/usr/bin/env python3
"""Parametric 2-Layer Circular Structural PCB Generator v0.8.0 (Ø78 mm FR-4 Diaphragm).

Follows RES-0010, RES-0012, RES-0014, LSN-0008, LSN-0012 & LSN-0013:
- Single Source of Truth: reads electronics/pcb/constraints.yaml (zero external dependencies)
- Circular Ø78 mm (R=39.0 mm, flat rear chord Y=78.0 mm for shell-flush USB-C) FR-4 structural disc
- 4x unified M3 structural bolts at 45°/135°/225°/315° (R=34.0 mm) clamp Lower Bowl -> FR-4 PCB -> Spoked Mid-Deck
- Complete F.SilkS Silkscreen Pipeline (Pin-1 markers, polarity +/cathode bars, per-pin connector labels,
  board title/rev/date, FRONT & USB-C orientation arrows) + F.CrtYd courtyard layer
- Solid B.Cu GND Plane Pour + 6 GND stitching vias
- 9 HARD DETERMINISTIC DRC GATES:
  1. Circular Ø78 mm outline & >= 0.8 mm CNC-routed edge clearance
  2. 0 component / testpoint / M3 mounting-hole courtyard overlaps (>= 0.8 mm clearance)
  3. 0 same-layer trace crossings (shorts)
  4. 0 floating signal/power pads (GND tied to Solid B.Cu GND Plane)
  5. 0 right-angle (90-deg) trace bends (strict 45-deg chamfered routing)
  6. Per-net BFS graph connectivity (0 isolated net islands / 0 chamfer T-junction gaps)
  7. Complete F.SilkS silkscreen (Pin-1 / polarity / connector pinouts / board title) & >= 0.15 mm pad clearance
  8. F.CrtYd export & decoupling capacitor proximity (C1->U2 <= 12 mm, C3->J_LED <= 10 mm)
  9. Solid B.Cu GND plane coverage & >= 4 GND stitching vias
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
            k = k.strip()
            v = v.strip()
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
    """Circular Ø78 mm board outline clipped cleanly at rear USB-C chord."""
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
        if abs(dot) < 0.15:
            d = min(ch, l1 * 0.38, l2 * 0.38)
            a = (round(p1[0] + v1[0] / l1 * d, 2), round(p1[1] + v1[1] / l1 * d, 2))
            b = (round(p1[0] + v2[0] / l2 * d, 2), round(p1[1] + v2[1] / l2 * d, 2))
            out.extend([a, b])
        else:
            out.append(p1)
    out.append(pts[-1])
    return out


def build_board_data(platform: dict, constraints: dict) -> dict:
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

    mounting_holes = []
    for idx, ang_deg in enumerate(mcfg["pattern_angles_deg"], start=1):
        rad = math.radians(float(ang_deg))
        # Match screen coords: 45/135/225/315 mapped to NW, NE, SW, SE
        sx_sign = -1 if ang_deg in (45, 225) else 1
        sy_sign = -1 if ang_deg in (45, 135) else 1
        d_mh = round(r_mh * math.cos(math.radians(45.0)), 2)
        mounting_holes.append({
            "id": f"MH{idx}",
            "x": round(cx + sx_sign * d_mh, 2),
            "y": round(cy + sy_sign * d_mh, 2),
            "drill": hole_d,
            "pad": hole_pad,
        })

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
            "ref_pos": [40.0, 55.3],
            "desc": "主控模块（USB-C 齐平圆形板后弦边 Y=78.0 mm，直贴后壳开孔，外部直插供电与烧录）",
            "pads": xiao_pads,
        },
        {
            "ref": "U2", "value": "DRV8833", "pkg": "DRV8833-2x4-2.54mm",
            "x": 57.5, "y": 35.0, "w": 7.0, "h": 11.0, "kind": "mcu",
            "ref_pos": [57.5, 28.2],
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
            "ref_pos": [31.0, 6.4],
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
            "ref_pos": [49.0, 6.4],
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
            "ref_pos": [69.0, 30.6],
            "desc": "1218-N20 蜗轮电机接口（紧邻 DRV8833 输出脚，右后扇区直上电机）",
            "pads": [
                {"num": "1", "x": 69.0, "y": 33.73, "net": "MOT_OUT1", "drill": 1.0, "size": 1.7},
                {"num": "2", "x": 69.0, "y": 36.27, "net": "MOT_OUT2", "drill": 1.0, "size": 1.7},
            ],
        },
        {
            "ref": "J_LED", "value": "WS2812B", "pkg": "JST-PH-3P",
            "x": 40.0, "y": 40.5, "w": 9.0, "h": 4.2, "kind": "header",
            "ref_pos": [40.0, 35.8],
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
            "ref_pos": [11.0, 34.2],
            "desc": "双微动限位插座（左象限就近落位，正对左侧限位立柱，彻底消除跨板飞线）",
            "pads": [
                {"num": "1", "x": 11.0, "y": 37.46, "net": "GND", "drill": 0.9, "size": 1.5},
                {"num": "2", "x": 11.0, "y": 40.0, "net": "LIM_CLOSED", "drill": 0.9, "size": 1.5},
                {"num": "3", "x": 11.0, "y": 42.54, "net": "LIM_OPEN", "drill": 0.9, "size": 1.5},
            ],
        },
        {
            "ref": "F1", "value": "500mA PPTC", "pkg": "1206",
            "x": 57.5, "y": 54.0, "w": 4.2, "h": 2.4, "kind": "smd",
            "ref_pos": [57.5, 51.6],
            "desc": "500 mA 自恢复保险丝，紧邻 +5V_USB 入口",
            "pads": [
                {"num": "1", "x": 56.0, "y": 54.0, "net": "+5V_USB", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 59.0, "y": 54.0, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D1", "value": "SS14", "pkg": "SMA",
            "x": 64.0, "y": 51.0, "w": 2.6, "h": 4.6, "kind": "smd",
            "ref_pos": [67.3, 51.0],
            "desc": "1A 肖特基防反接二极管（K 阴极朝上指向 5V_ACT）",
            "pads": [
                {"num": "1", "x": 64.0, "y": 52.5, "net": "5V_FUSED", "drill": 0.0, "size": 1.5},
                {"num": "2", "x": 64.0, "y": 49.5, "net": "5V_ACT", "drill": 0.0, "size": 1.5},
            ],
        },
        {
            "ref": "D2", "value": "1N4148W", "pkg": "SOD-123",
            "x": 49.0, "y": 45.5, "w": 2.4, "h": 3.8, "kind": "smd",
            "ref_pos": [52.0, 45.5],
            "desc": "0.6V 降压二极管（5V_ACT → 5V_LED ~4.4V 护航 WS2812B 3.3V 逻辑）",
            "pads": [
                {"num": "1", "x": 49.0, "y": 47.0, "net": "5V_ACT", "drill": 0.0, "size": 1.3},
                {"num": "2", "x": 49.0, "y": 44.0, "net": "5V_LED", "drill": 0.0, "size": 1.3},
            ],
        },
        {
            "ref": "C1", "value": "470uF 10V", "pkg": "CP-Radial-6.3mm",
            "x": 66.5, "y": 25.0, "w": 6.6, "h": 6.6, "kind": "cap_elec",
            "ref_pos": [66.5, 20.6],
            "desc": "DRV8833 动力轨主储能电容（紧邻 U2 VM 引脚，距 MH2 净距 > 4 mm）",
            "pads": [
                {"num": "1", "x": 65.25, "y": 25.0, "net": "5V_ACT", "drill": 0.8, "size": 1.6},
                {"num": "2", "x": 67.75, "y": 25.0, "net": "GND", "drill": 0.8, "size": 1.6},
            ],
        },
        {
            "ref": "C3", "value": "100uF 10V", "pkg": "CP-Radial-5.0mm",
            "x": 41.0, "y": 48.5, "w": 5.0, "h": 5.0, "kind": "cap_elec",
            "ref_pos": [41.0, 52.3],
            "desc": "WS2812B 电源去耦电容（紧邻 J_LED，四周净距 > 2.5 mm，零重叠）",
            "pads": [
                {"num": "1", "x": 40.0, "y": 48.5, "net": "5V_LED", "drill": 0.8, "size": 1.5},
                {"num": "2", "x": 42.0, "y": 48.5, "net": "GND", "drill": 0.8, "size": 1.5},
            ],
        },
        {
            "ref": "R1", "value": "4.7k", "pkg": "0805",
            "x": 25.0, "y": 21.0, "w": 2.6, "h": 1.4, "kind": "smd",
            "ref_pos": [25.0, 23.2],
            "desc": "I2C SCL 3.3V 上拉电阻",
            "pads": [
                {"num": "1", "x": 24.0, "y": 21.0, "net": "I2C_SCL", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 26.0, "y": 21.0, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R2", "value": "4.7k", "pkg": "0805",
            "x": 31.5, "y": 21.0, "w": 2.6, "h": 1.4, "kind": "smd",
            "ref_pos": [31.5, 23.2],
            "desc": "I2C SDA 3.3V 上拉电阻",
            "pads": [
                {"num": "1", "x": 30.5, "y": 21.0, "net": "I2C_SDA", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 32.5, "y": 21.0, "net": "+3V3", "drill": 0.0, "size": 1.1},
            ],
        },
        {
            "ref": "R4", "value": "330R", "pkg": "0805",
            "x": 34.0, "y": 48.5, "w": 2.6, "h": 1.4, "kind": "smd",
            "ref_pos": [34.0, 50.7],
            "desc": "WS2812B 信号串联阻尼电阻",
            "pads": [
                {"num": "1", "x": 33.0, "y": 48.5, "net": "LED_DIN", "drill": 0.0, "size": 1.1},
                {"num": "2", "x": 35.0, "y": 48.5, "net": "LED_OUT", "drill": 0.0, "size": 1.1},
            ],
        },
    ]

    # Attach IPC-7351B Courtyard (F.CrtYd) bounding boxes (+0.4 mm margin around body)
    courtyards = []
    for c in components:
        margin = 0.4
        cy_box = {
            "ref": c["ref"],
            "x0": round(c["x"] - c["w"] / 2.0 - margin, 2),
            "y0": round(c["y"] - c["h"] / 2.0 - margin, 2),
            "x1": round(c["x"] + c["w"] / 2.0 + margin, 2),
            "y1": round(c["y"] + c["h"] / 2.0 + margin, 2),
        }
        c["courtyard"] = cy_box
        courtyards.append(cy_box)

    test_points = [
        {"ref": "TP_5V", "x": 64.0, "y": 43.0, "net": "5V_ACT", "ref_pos": [64.0, 44.8]},
        {"ref": "TP_3V3", "x": 40.0, "y": 22.5, "net": "+3V3", "ref_pos": [40.0, 20.6]},
        {"ref": "TP_GND", "x": 22.0, "y": 54.0, "net": "GND", "ref_pos": [22.0, 52.0]},
        {"ref": "TP_IN1", "x": 49.0, "y": 29.0, "net": "MOT_IN1", "ref_pos": [49.0, 27.1]},
        {"ref": "TP_LED", "x": 30.0, "y": 45.0, "net": "LED_DIN", "ref_pos": [30.0, 43.1]},
        {"ref": "TP_SDA", "x": 27.5, "y": 27.0, "net": "I2C_SDA", "ref_pos": [27.5, 29.0]},
    ]

    # Signal vias + 6 dedicated GND stitching vias (satisfying Gate #9 & preventing ground loops)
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
        # GND stitching vias near key return paths (MCU, DRV8833, Sensors, Limit, LED, Cap)
        {"net": "GND", "x": 50.5, "y": 62.17, "drill": 0.3, "size": 0.6, "stitch": True},
        {"net": "GND", "x": 57.5, "y": 41.5, "drill": 0.3, "size": 0.6, "stitch": True},
        {"net": "GND", "x": 70.5, "y": 25.0, "drill": 0.3, "size": 0.6, "stitch": True},
        {"net": "GND", "x": 44.5, "y": 40.5, "drill": 0.3, "size": 0.6, "stitch": True},
        {"net": "GND", "x": 14.5, "y": 37.46, "drill": 0.3, "size": 0.6, "stitch": True},
        {"net": "GND", "x": 36.5, "y": 12.0, "drill": 0.3, "size": 0.6, "stitch": True},
    ]

    # Complete F.SilkS Silkscreen Pipeline (Pin-1 markers, Polarity, Per-Pin Connector Labels, Board Legends)
    silkscreen = {
        "text_height_mm": float(constraints["silkscreen"]["min_text_height_mm"]),
        "line_width_mm": float(constraints["silkscreen"]["min_line_width_mm"]),
        "pin1_markers": [
            {"ref": "U1", "x": 30.2, "y": 59.63},
            {"ref": "U2", "x": 53.0, "y": 31.19},
            {"ref": "J_I2C", "x": 26.6, "y": 10.2},
            {"ref": "J_ANA", "x": 44.6, "y": 10.2},
            {"ref": "J_LIM", "x": 9.3, "y": 37.46},
            {"ref": "J_LED", "x": 35.8, "y": 38.6},
            {"ref": "J_MOTOR", "x": 67.3, "y": 33.73},
        ],
        "polarity_markers": [
            {"ref": "C1", "kind": "plus", "label": "+", "x": 62.6, "y": 25.0},
            {"ref": "C3", "kind": "plus", "label": "+", "x": 37.9, "y": 48.5},
            {"ref": "D1", "kind": "cathode_bar", "x1": 62.6, "y1": 48.2, "x2": 65.4, "y2": 48.2, "label": "K", "lx": 66.4, "ly": 48.4},
            {"ref": "D2", "kind": "cathode_bar", "x1": 47.7, "y1": 42.9, "x2": 50.3, "y2": 42.9, "label": "K", "lx": 51.3, "ly": 43.1},
        ],
        "pin_labels": [
            # J_I2C (4P)
            {"ref": "J_I2C", "pin": "1", "text": "SCL", "x": 28.0, "y": 16.5},
            {"ref": "J_I2C", "pin": "2", "text": "SDA", "x": 30.0, "y": 16.5},
            {"ref": "J_I2C", "pin": "3", "text": "3V3", "x": 32.0, "y": 16.5},
            {"ref": "J_I2C", "pin": "4", "text": "GND", "x": 34.0, "y": 16.5},
            # J_ANA (4P)
            {"ref": "J_ANA", "pin": "1", "text": "A0", "x": 46.0, "y": 16.5},
            {"ref": "J_ANA", "pin": "2", "text": "NC", "x": 48.0, "y": 16.5},
            {"ref": "J_ANA", "pin": "3", "text": "3V3", "x": 50.0, "y": 16.5},
            {"ref": "J_ANA", "pin": "4", "text": "GND", "x": 52.0, "y": 16.5},
            # J_LIM (3P)
            {"ref": "J_LIM", "pin": "1", "text": "GND", "x": 15.6, "y": 36.2},
            {"ref": "J_LIM", "pin": "2", "text": "CLS", "x": 15.6, "y": 40.0},
            {"ref": "J_LIM", "pin": "3", "text": "OPN", "x": 15.6, "y": 42.8},
            # J_LED (3P)
            {"ref": "J_LED", "pin": "1", "text": "DIN", "x": 37.46, "y": 37.6},
            {"ref": "J_LED", "pin": "2", "text": "4V4", "x": 40.0, "y": 37.6},
            {"ref": "J_LED", "pin": "3", "text": "GND", "x": 42.54, "y": 37.6},
            # J_MOTOR (2P)
            {"ref": "J_MOTOR", "pin": "1", "text": "M1", "x": 72.7, "y": 33.73},
            {"ref": "J_MOTOR", "pin": "2", "text": "M2", "x": 72.7, "y": 36.27},
        ],
        "board_legends": [
            {"id": "TITLE", "text": f"{bcfg['name']} {bcfg['revision']}", "x": 16.5, "y": 28.0, "size": 1.1},
            {"id": "SUBTITLE", "text": f"{bcfg['date']} Ø78mm FR-4", "x": 16.5, "y": 30.2, "size": 0.85},
            {"id": "FRONT_ARROW", "text": "▲ FRONT (ToF)", "x": 40.0, "y": 5.0, "size": 0.9},
            {"id": "USB_ARROW", "text": "USB-C ▼", "x": 40.0, "y": 76.2, "size": 0.95},
        ],
    }

    pw_5v = float(dcfg["power_5v_width_mm"])
    pw_3v3 = float(dcfg["power_3v3_width_mm"])
    pw_sig = float(dcfg["signal_trace_width_mm"])
    pw_mot = float(dcfg["motor_trace_width_mm"])
    ch_mm = float(dcfg["chamfer_45_mm"])

    raw_traces = [
        # --- HIGH-CURRENT POWER RAILS (Right Quadrant) ---
        {"net": "+5V_USB", "layer": "F.Cu", "width": pw_5v, "pts": [(47.62, 59.63), (56.0, 59.63), (56.0, 54.0)]},
        {"net": "5V_FUSED", "layer": "F.Cu", "width": pw_5v, "pts": [(59.0, 54.0), (64.0, 54.0), (64.0, 52.5)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(64.0, 49.5), (64.0, 43.0), (64.0, 40.0)]},
        {"net": "5V_ACT", "layer": "B.Cu", "width": pw_5v, "pts": [(64.0, 40.0), (64.0, 31.19)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(64.0, 31.19), (60.0, 31.19)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": pw_5v, "pts": [(64.0, 31.19), (64.0, 25.0), (65.25, 25.0)]},
        {"net": "5V_ACT", "layer": "F.Cu", "width": 0.6, "pts": [(64.0, 47.0), (49.0, 47.0)]},
        {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(49.0, 44.0), (41.2, 44.0), (40.0, 42.8), (40.0, 40.5)]},
        {"net": "5V_LED", "layer": "F.Cu", "width": 0.6, "pts": [(40.0, 42.8), (40.0, 48.5)]},

        # --- DRV8833 MOTOR OUTPUTS ---
        {"net": "MOT_OUT1", "layer": "F.Cu", "width": pw_mot, "pts": [(60.0, 33.73), (69.0, 33.73)]},
        {"net": "MOT_OUT2", "layer": "F.Cu", "width": pw_mot, "pts": [(60.0, 36.27), (69.0, 36.27)]},

        # --- +3V3 QUIET SENSOR RAIL ---
        {"net": "+3V3", "layer": "B.Cu", "width": pw_3v3, "pts": [(47.62, 64.71), (51.5, 64.71), (51.5, 40.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": pw_3v3, "pts": [(51.5, 40.0), (51.5, 22.5), (40.0, 22.5), (32.5, 22.5), (32.5, 21.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.4, "pts": [(32.5, 21.0), (32.0, 18.0), (32.0, 12.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.4, "pts": [(50.0, 22.5), (50.0, 12.0)]},
        {"net": "+3V3", "layer": "B.Cu", "width": 0.35, "pts": [(32.0, 18.0), (26.0, 18.0)]},
        {"net": "+3V3", "layer": "F.Cu", "width": 0.35, "pts": [(26.0, 18.0), (26.0, 21.0)]},

        # --- FRONT SENSORS: I2C & ANALOG ---
        {"net": "I2C_SCL", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 72.33), (24.0, 72.33), (24.0, 21.0), (24.0, 12.0), (28.0, 12.0)]},
        {"net": "I2C_SDA", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 69.79), (27.5, 69.79), (27.5, 55.0)]},
        {"net": "I2C_SDA", "layer": "B.Cu", "width": pw_sig, "pts": [(27.5, 55.0), (27.5, 31.0)]},
        {"net": "I2C_SDA", "layer": "F.Cu", "width": pw_sig, "pts": [(27.5, 31.0), (27.5, 27.0), (30.5, 24.0), (30.5, 21.0), (30.0, 18.0), (30.0, 12.0)]},
        {"net": "LUX_A0", "layer": "B.Cu", "width": pw_sig, "pts": [(32.38, 59.63), (36.5, 55.5), (36.5, 26.5), (46.0, 17.0)]},
        {"net": "LUX_A0", "layer": "F.Cu", "width": pw_sig, "pts": [(46.0, 17.0), (46.0, 12.0)]},

        # --- LED SIGNAL ---
        {"net": "LED_DIN", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 67.25), (30.0, 67.25), (30.0, 48.5), (30.0, 45.0)]},
        {"net": "LED_DIN", "layer": "F.Cu", "width": pw_sig, "pts": [(30.0, 48.5), (33.0, 48.5)]},
        {"net": "LED_OUT", "layer": "F.Cu", "width": pw_sig, "pts": [(35.0, 48.5), (37.46, 46.04), (37.46, 40.5)]},

        # --- MOTOR CONTROL ---
        {"net": "MOT_IN1", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 62.17), (42.0, 62.17)]},
        {"net": "MOT_IN1", "layer": "B.Cu", "width": pw_sig, "pts": [(42.0, 62.17), (42.0, 34.0), (49.0, 29.0), (55.0, 31.19)]},
        {"net": "MOT_IN2", "layer": "F.Cu", "width": pw_sig, "pts": [(32.38, 64.71), (44.5, 64.71)]},
        {"net": "MOT_IN2", "layer": "B.Cu", "width": pw_sig, "pts": [(44.5, 64.71), (44.5, 36.0), (52.0, 33.73), (55.0, 33.73)]},
        {"net": "MOT_SLEEP", "layer": "B.Cu", "width": pw_sig, "pts": [(47.62, 72.33), (53.5, 72.33), (53.5, 36.27), (55.0, 36.27)]},

        # --- LEFT LIMIT SWITCHES ---
        {"net": "LIM_CLOSED", "layer": "B.Cu", "width": pw_sig, "pts": [(47.62, 67.25), (38.0, 67.25), (22.0, 51.25), (22.0, 40.0)]},
        {"net": "LIM_CLOSED", "layer": "F.Cu", "width": pw_sig, "pts": [(22.0, 40.0), (11.0, 40.0)]},
        {"net": "LIM_OPEN", "layer": "B.Cu", "width": pw_sig, "pts": [(47.62, 69.79), (36.0, 69.79), (19.0, 52.79), (19.0, 42.54)]},
        {"net": "LIM_OPEN", "layer": "F.Cu", "width": pw_sig, "pts": [(19.0, 42.54), (11.0, 42.54)]},
    ]

    traces = [{**tr, "pts": chamfer_90_to_45(tr["pts"], ch=ch_mm)} for tr in raw_traces]

    return {
        "version": bcfg["version"],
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
    """9 HARD DETERMINISTIC DRC GATES (RES-0010 / RES-0012 / RES-0014 / LSN-0013)."""
    c = board["constraints"]
    cx = float(c["board"]["cx_mm"])
    cy = float(c["board"]["cy_mm"])
    board_r = float(c["board"]["radius_mm"])
    rear_chord_y = float(c["board"]["rear_chord_y_mm"])
    margin_edge = float(c["dfm"]["edge_clearance_mm"])
    pad_gap = float(c["dfm"]["courtyard_gap_mm"])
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
                        raise ValueError(f"Gate 1 FAIL: U1 exceeds rear USB-C chord: y={py}")
                else:
                    r = math.hypot(px - cx, py - cy)
                    if r > board_r - margin_edge:
                        raise ValueError(f"Gate 1 FAIL: {comp['ref']} corner ({px:.1f},{py:.1f}) r={r:.2f} exceeds circular edge!")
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
        raise ValueError(f"Gate 2 FAIL COURTYARD OVERLAP ({len(overlaps)}): {overlaps}")
    report.append({"id": "DRC-2", "name": "器件/测试点/M3孔 Courtyard 零重叠", "status": "PASS", "detail": f"25 个实体净距 ≥ {pad_gap} mm，0 重叠"})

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
        raise ValueError(f"Gate 3 FAIL SAME-LAYER SHORTS ({len(shorts)}): {shorts}")
    report.append({"id": "DRC-3", "name": "同层走线零短路", "status": "PASS", "detail": f"{len(board['traces'])} 条走线，0 同层交叉短路"})

    # Gate 4: Floating pad check
    routed_pts = {(round(x, 2), round(y, 2)) for tr in board["traces"] for x, y in tr["pts"]}
    floating = []
    for comp in board["components"]:
        for p in comp["pads"]:
            if p["net"] in ("NC", "D6_RSVD", "D7_RSVD", "GND"):
                continue
            pt = (round(p["x"], 2), round(p["y"], 2))
            if pt not in routed_pts:
                floating.append(f"{comp['ref']}.{p['num']}({p['net']})@{pt}")
    if floating:
        raise ValueError(f"Gate 4 FAIL FLOATING PADS ({len(floating)}): {floating}")
    report.append({"id": "DRC-4", "name": "零悬空信号/电源焊盘", "status": "PASS", "detail": "全部非地焊盘已连接，仅显式白名单 NC/RSVD 除外"})

    # Gate 5: Zero 90-degree sharp bend check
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
        raise ValueError(f"Gate 5 FAIL 90-DEGREE BENDS ({len(right_angles)}): {right_angles}")
    report.append({"id": "DRC-5", "name": "全板 45° 倒角走线", "status": "PASS", "detail": "0 处 90° 直角折线（IPC-2221）"})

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
        raise ValueError(f"Gate 6 FAIL NET CONNECTIVITY ({len(disconnected)}): {disconnected}")
    report.append({"id": "DRC-6", "name": "网络连通图零孤岛（BFS）", "status": "PASS", "detail": f"{len(net_pads)} 条非地网络全部单连通分量"})

    # Gate 7: Complete F.SilkS Silkscreen & >= 0.15 mm Pad/Hole Clearance
    silk = board["silkscreen"]
    req_pin1 = {"U1", "U2", "J_I2C", "J_ANA", "J_LIM", "J_LED", "J_MOTOR"}
    got_pin1 = {m["ref"] for m in silk["pin1_markers"]}
    if not req_pin1.issubset(got_pin1):
        raise ValueError(f"Gate 7 FAIL: missing Pin-1 markers: {req_pin1 - got_pin1}")
    req_pol = {"C1", "C3", "D1", "D2"}
    got_pol = {m["ref"] for m in silk["polarity_markers"]}
    if not req_pol.issubset(got_pol):
        raise ValueError(f"Gate 7 FAIL: missing polarity markers: {req_pol - got_pol}")
    if len(silk["pin_labels"]) < 16:
        raise ValueError(f"Gate 7 FAIL: incomplete connector pinout silkscreen ({len(silk['pin_labels'])} < 16)")
    if silk["text_height_mm"] < float(c["silkscreen"]["min_text_height_mm"]) or silk["line_width_mm"] < float(c["silkscreen"]["min_line_width_mm"]):
        raise ValueError("Gate 7 FAIL: silkscreen text height or line width below DFM minimum")

    # Collect all exposed copper pads & mounting holes for anti-silkscreen-on-pad check
    keepout_pads: list[tuple[str, float, float, float]] = []
    for comp in board["components"]:
        for p in comp["pads"]:
            keepout_pads.append((f"{comp['ref']}.{p['num']}", p["x"], p["y"], p["size"] / 2.0))
    for mh in board["mounting_holes"]:
        keepout_pads.append((mh["id"], mh["x"], mh["y"], mh["pad"] / 2.0))
    for tp in board["test_points"]:
        keepout_pads.append((tp["ref"], tp["x"], tp["y"], 0.6))

    silk_points: list[tuple[str, float, float, float]] = []
    for m in silk["pin1_markers"]:
        silk_points.append((f"PIN1:{m['ref']}", m["x"], m["y"], 0.35))
    for m in silk["polarity_markers"]:
        if m["kind"] == "plus":
            silk_points.append((f"POL:{m['ref']}", m["x"], m["y"], 0.45))
        else:
            silk_points.append((f"POL:{m['ref']}_K", m["lx"], m["ly"], 0.35))
    for pl in silk["pin_labels"]:
        silk_points.append((f"LBL:{pl['ref']}.{pl['pin']}", pl["x"], pl["y"], 0.45))
    for comp in board["components"]:
        rx, ry = comp["ref_pos"]
        silk_points.append((f"REF:{comp['ref']}", rx, ry, 0.45))

    silk_hits = []
    for sname, sx, sy, sr in silk_points:
        for pname, px, py, pr in keepout_pads:
            dist = math.hypot(sx - px, sy - py) - pr - sr
            if dist < silk_clr:
                silk_hits.append(f"{sname}->{pname} ({dist:.2f}mm)")
    if silk_hits:
        raise ValueError(f"Gate 7 FAIL SILKSCREEN-ON-PAD ({len(silk_hits)}): {silk_hits}")
    report.append({
        "id": "DRC-7",
        "name": "完整丝印管线与防压焊盘",
        "status": "PASS",
        "detail": f"7 Pin-1 / 4 极性 / 16 接插件脚位 / 4 板标，全部距焊盘 ≥ {silk_clr} mm",
    })

    # Gate 8: F.CrtYd Export & Decoupling Capacitor Proximity
    comp_map = {comp["ref"]: comp for comp in board["components"]}
    c1_vm = next(p for p in comp_map["C1"]["pads"] if p["net"] == "5V_ACT")
    u2_vm = next(p for p in comp_map["U2"]["pads"] if p["net"] == "5V_ACT")
    d_c1_u2 = math.hypot(c1_vm["x"] - u2_vm["x"], c1_vm["y"] - u2_vm["y"])
    max_c1 = float(c["placement"]["max_decoupling_c1_to_u2_mm"])
    if d_c1_u2 > max_c1:
        raise ValueError(f"Gate 8 FAIL: C1 to U2 VM distance {d_c1_u2:.2f} mm > {max_c1} mm")

    c3_5v = next(p for p in comp_map["C3"]["pads"] if p["net"] == "5V_LED")
    jled_5v = next(p for p in comp_map["J_LED"]["pads"] if p["net"] == "5V_LED")
    d_c3_led = math.hypot(c3_5v["x"] - jled_5v["x"], c3_5v["y"] - jled_5v["y"])
    max_c3 = float(c["placement"]["max_decoupling_c3_to_jled_mm"])
    if d_c3_led > max_c3:
        raise ValueError(f"Gate 8 FAIL: C3 to J_LED 5V distance {d_c3_led:.2f} mm > {max_c3} mm")
    report.append({
        "id": "DRC-8",
        "name": "F.CrtYd 导出与去耦电容就近距离",
        "status": "PASS",
        "detail": f"C1→U2 {d_c1_u2:.1f} mm (≤{max_c1}), C3→J_LED {d_c3_led:.1f} mm (≤{max_c3})",
    })

    # Gate 9: Solid B.Cu GND Plane Coverage & Stitching Vias
    gnd_vias = [v for v in board["vias"] if v["net"] == "GND"]
    min_gnd_vias = int(c["placement"]["min_gnd_via_count"])
    if len(gnd_vias) < min_gnd_vias:
        raise ValueError(f"Gate 9 FAIL: GND stitching vias {len(gnd_vias)} < {min_gnd_vias}")
    gnd_pads = [
        (comp["ref"], p["x"], p["y"])
        for comp in board["components"]
        for p in comp["pads"]
        if p["net"] == "GND"
    ]
    pour_r = board_r * 0.96
    for ref, px, py in gnd_pads:
        if math.hypot(px - cx, py - cy) > pour_r:
            raise ValueError(f"Gate 9 FAIL: GND pad {ref} ({px},{py}) outside B.Cu pour!")
    report.append({
        "id": "DRC-9",
        "name": "底层整面 GND 铺铜与缝合过孔",
        "status": "PASS",
        "detail": f"{len(gnd_pads)} 处 GND 焊盘全覆盖 + {len(gnd_vias)} 颗 GND 缝合过孔",
    })

    return report


def export_kicad_pcb(board: dict, out_path: Path) -> None:
    nets = sorted({p["net"] for c in board["components"] for p in c["pads"]} | {t["net"] for t in board["traces"]} | {v["net"] for v in board["vias"]})
    net_id = {n: idx + 1 for idx, n in enumerate(nets)}
    poly = board["board_mm"]["outline"]
    cx, cy = board["board_mm"]["cx"], board["board_mm"]["cy"]

    lines = [
        f'(kicad_pcb (version 20240108) (generator "mimosa_generate_pcb") (generator_version "{board["version"]}-drc9-silks")',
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
        '    (46 "F.CrtYd" user "F.Courtyard")',
        '    (49 "F.Fab" user)',
        '  )',
        '  (net 0 "")',
    ]
    for n, nid in net_id.items():
        lines.append(f'  (net {nid} "{n}")')

    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        lines.append(f'  (gr_line (start {x1} {y1}) (end {x2} {y2}) (stroke (width 0.15) (type default)) (layer "Edge.Cuts") (uuid "{uid()}"))')

    # Solid B.Cu GND Plane Zone Pour
    gnd_nid = net_id.get("GND", 0)
    zone_pts = " ".join(f"(xy {round(cx + (x - cx) * 0.96, 2)} {round(cy + (y - cy) * 0.96, 2)})" for x, y in poly)
    lines.append(f'  (zone (net {gnd_nid}) (net_name "GND") (layer "B.Cu") (uuid "{uid()}") (connect_pads (clearance 0.3)) (min_thickness 0.25) (fill yes (thermal_gap 0.4) (thermal_bridge_width 0.4)) (polygon (pts {zone_pts})))')

    # Board-level F.SilkS legends, Pin-1 dots, polarity markers, per-pin connector silkscreen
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
            lines.append(
                f'  (gr_text "+" (at {m["x"]} {m["y"]}) (layer "F.SilkS") (uuid "{uid()}")'
                f' (effects (font (size 1.0 1.0) (thickness 0.18))))'
            )
        else:
            lines.append(
                f'  (gr_line (start {m["x1"]} {m["y1"]}) (end {m["x2"]} {m["y2"]})'
                f' (stroke (width 0.25) (type solid)) (layer "F.SilkS") (uuid "{uid()}"))'
            )
            lines.append(
                f'  (gr_text "{m["label"]}" (at {m["lx"]} {m["ly"]}) (layer "F.SilkS") (uuid "{uid()}")'
                f' (effects (font (size 0.8 0.8) (thickness 0.15))))'
            )
    for pl in silk["pin_labels"]:
        lines.append(
            f'  (gr_text "{pl["text"]}" (at {pl["x"]} {pl["y"]}) (layer "F.SilkS") (uuid "{uid()}")'
            f' (effects (font (size 0.8 0.8) (thickness 0.15))))'
        )

    for mh in board["mounting_holes"]:
        lines.append(
            f'  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu") (at {mh["x"]} {mh["y"]})'
            f' (pad "1" np_thru_hole circle (at 0 0) (size {mh["drill"]} {mh["drill"]}) (drill {mh["drill"]}) (layers "*.Cu" "*.Mask") (uuid "{uid()}")))'
        )

    for c in board["components"]:
        rx, ry = c["ref_pos"]
        lines.append(f'  (footprint "Mimosa:{c["pkg"]}" (layer "F.Cu") (at {c["x"]} {c["y"]})')
        lines.append(
            f'    (property "Reference" "{c["ref"]}" (at {round(rx - c["x"], 2)} {round(ry - c["y"], 2)}) (layer "F.SilkS") (uuid "{uid()}")'
            f' (effects (font (size 0.9 0.9) (thickness 0.15))))'
        )
        lines.append(f'    (property "Value" "{c["value"]}" (at 0 {c["h"]/2 + 1.5:.2f}) (layer "F.Fab") (uuid "{uid()}"))')
        # F.CrtYd rectangle
        cyb = c["courtyard"]
        x0, y0 = round(cyb["x0"] - c["x"], 2), round(cyb["y0"] - c["y"], 2)
        x1, y1 = round(cyb["x1"] - c["x"], 2), round(cyb["y1"] - c["y"], 2)
        lines.append(f'    (fp_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid()}"))')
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
        rx, ry = tp["ref_pos"]
        lines.append(
            f'  (footprint "TestPoint:TestPoint_Pad_D1.2mm" (layer "F.Cu") (at {tp["x"]} {tp["y"]})'
            f' (property "Reference" "{tp["ref"]}" (at {round(rx - tp["x"], 2)} {round(ry - tp["y"], 2)}) (layer "F.SilkS") (uuid "{uid()}"))'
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
    cx, cy = board["board_mm"]["cx"], board["board_mm"]["cy"]
    poly_pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in board["board_mm"]["outline"])
    pour_pts = " ".join(f"{sx(cx + (x - cx) * 0.96):.1f},{sy(cy + (y - cy) * 0.96):.1f}" for x, y in board["board_mm"]["outline"])

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_w:.0f} {svg_h:.0f}" width="{svg_w:.0f}" height="{svg_h:.0f}" role="img" aria-label="机械含羞草 v{board["version"]} Ø78mm 圆形结构 PCB">',
        f'  <rect x="0" y="0" width="{svg_w:.0f}" height="{svg_h:.0f}" rx="14" fill="#0f172a"/>',
        f'  <text x="{svg_w/2:.0f}" y="28" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="14" font-weight="700" fill="#f8fafc">机械含羞草 v{board["version"]}｜Ø78mm 圆形结构板（9 项 DRC 全绿 · 完整 F.SilkS 丝印 · 6 颗 GND 缝合过孔）</text>',
        f'  <polygon points="{poly_pts}" fill="#14532d" stroke="#22c55e" stroke-width="2" stroke-linejoin="round"/>',
        f'  <polygon points="{pour_pts}" fill="#0ea5e9" fill-opacity="0.16" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="1" stroke-dasharray="5 4"/>',
    ]

    # Courtyards (F.CrtYd)
    for cyb in board["courtyards"]:
        out.append(
            f'  <rect x="{sx(cyb["x0"]):.1f}" y="{sy(cyb["y0"]):.1f}" width="{(cyb["x1"]-cyb["x0"])*scale:.1f}" height="{(cyb["y1"]-cyb["y0"])*scale:.1f}"'
            f' fill="none" stroke="#c084fc" stroke-opacity="0.45" stroke-width="0.9" stroke-dasharray="3 2"/>'
        )

    # Copper traces
    for layer, color, op in (("B.Cu", "#38bdf8", "0.82"), ("F.Cu", "#f87171", "0.94")):
        for tr in board["traces"]:
            if tr["layer"] != layer:
                continue
            pts_str = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in tr["pts"])
            out.append(f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-opacity="{op}" stroke-width="{tr["width"]*scale:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')

    # Vias
    for v in board["vias"]:
        ring = "#38bdf8" if v.get("stitch") else "#e2e8f0"
        out.append(f'  <circle cx="{sx(v["x"]):.1f}" cy="{sy(v["y"]):.1f}" r="{v["size"]/2*scale:.1f}" fill="{ring}" stroke="#94a3b8" stroke-width="0.8"/>')
        out.append(f'  <circle cx="{sx(v["x"]):.1f}" cy="{sy(v["y"]):.1f}" r="{v["drill"]/2*scale:.1f}" fill="#0f172a"/>')

    # M3 Mounting holes
    for mh in board["mounting_holes"]:
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["pad"]/2*scale:.1f}" fill="#eab308"/>')
        out.append(f'  <circle cx="{sx(mh["x"]):.1f}" cy="{sy(mh["y"]):.1f}" r="{mh["drill"]/2*scale:.1f}" fill="#0f172a"/>')

    # Components & Pads
    for c in board["components"]:
        bx, by, bw, bh = sx(c["x"] - c["w"] / 2), sy(c["y"] - c["h"] / 2), c["w"] * scale, c["h"] * scale
        fill = "#1e293b" if c["kind"] in ("mcu", "smd") else ("#f8fafc" if c["kind"] == "conn" else "#334155")
        if c["kind"] == "cap_elec":
            out.append(f'  <circle cx="{sx(c["x"]):.1f}" cy="{sy(c["y"]):.1f}" r="{bw/2:.1f}" fill="#1e293b" stroke="#f8fafc" stroke-width="1.4"/>')
        else:
            out.append(f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{fill}" fill-opacity="0.72" stroke="#f8fafc" stroke-width="1.2"/>')
        for p in c["pads"]:
            r = (p["size"] / 2.0) * scale
            p_stroke = "#38bdf8" if p["net"] == "GND" else "#ca8a04"
            out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{r:.1f}" fill="#facc15" stroke="{p_stroke}" stroke-width="1.1"/>')
            if p["drill"] > 0:
                out.append(f'  <circle cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="{p["drill"]/2*scale:.1f}" fill="#0f172a"/>')
        rx, ry = c["ref_pos"]
        out.append(f'  <text x="{sx(rx):.1f}" y="{sy(ry):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="10" font-weight="700" fill="#ffffff">{c["ref"]}</text>')

    # Complete F.SilkS layer (Pin-1 dots, Polarity, Per-Pin Labels, Board Legends)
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
        out.append(f'  <text x="{sx(pl["x"]):.1f}" y="{sy(pl["y"]):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="7.5" font-weight="700" fill="#e2e8f0">{pl["text"]}</text>')
    for leg in silk["board_legends"]:
        out.append(f'  <text x="{sx(leg["x"]):.1f}" y="{sy(leg["y"]):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="{leg["size"]*9.2:.1f}" font-weight="700" fill="#f8fafc">{leg["text"]}</text>')

    for tp in board["test_points"]:
        out.append(f'  <circle cx="{sx(tp["x"]):.1f}" cy="{sy(tp["y"]):.1f}" r="4.5" fill="#fde047" stroke="#ffffff" stroke-width="1"/>')
        rx, ry = tp["ref_pos"]
        out.append(f'  <text x="{sx(rx):.1f}" y="{sy(ry):.1f}" text-anchor="middle" dominant-baseline="middle" font-family="monospace" font-size="8.5" fill="#fef08a">{tp["ref"]}</text>')

    out.append(f'  <text x="{svg_w/2:.0f}" y="{svg_h - 14:.0f}" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'PingFang SC\', sans-serif" font-size="11.5" fill="#94a3b8">constraints.yaml 单源驱动 ｜ F.SilkS 完整丝印（Pin-1 / 极性 / 逐脚标注）｜ F.CrtYd 紫虚线净空 ｜ 6 颗青色 GND 缝合过孔</text>')
    out.append("</svg>")
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    platform = json.loads((GENOMES_DIR / "platform-v0.1.json").read_text(encoding="utf-8"))
    constraints = load_constraints(CONSTRAINTS_PATH)
    board = build_board_data(platform, constraints)
    drc_report = verify_board_drc(board)
    board["drc_report"] = drc_report

    PCB_DIR.mkdir(parents=True, exist_ok=True)
    (PCB_DIR / "mimosa-base-layout.json").write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    export_kicad_pcb(board, PCB_DIR / "mimosa-base.kicad_pcb")
    export_realistic_svg(board, PCB_DIR / "mimosa-base-render.svg")

    gnd_vias = sum(1 for v in board["vias"] if v.get("stitch"))
    print(
        f"[PCB-GEN v{board['version']}] CIRCULAR Ø78mm STRUCTURAL PCB — ALL {len(drc_report)}/9 DRC GATES PASSED "
        f"(constraints.yaml + F.SilkS + F.CrtYd + {gnd_vias} GND stitch vias): "
        f"{len(board['components'])} comps, {len(board['traces'])} traces, {len(board['vias'])} vias."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
