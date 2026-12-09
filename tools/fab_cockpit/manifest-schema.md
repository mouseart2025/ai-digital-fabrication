# 统一驾驶舱数据契约（`guide/cockpit-manifest.json`）

> **核心原则**：Builder Agent **不再从零手写前端 HTML / CSS / 3D / PCB 渲染器**。  
> Agent 只需产出标准化工程资产 + 本 JSON 清单，然后执行：
> ```bash
> python3 tools/fab_cockpit/build_cockpit.py <workspace>/guide/cockpit-manifest.json
> ```
> 即可编译出柴火创客空间 × Seeed 统一视觉规范、100% 离线可用的 `guide/index.html`。

## 最小必填结构

```json
{
  "title": "项目中文名称",
  "subtitle": "一句话产品体验与核心技术栈",
  "case_id": "fa-2025-example",
  "version": "v1.0",
  "language": "zh-CN",
  "badges": [
    {"label": "STL 水密 PASS", "tone": "ok"},
    {"label": "KiCad DRC PASS", "tone": "ok"}
  ],
  "maker_summary": {
    "audience": "创客空间工作坊 / 桌面自用",
    "equipment": ["FDM 3D 打印机", "激光切割机", "嘉立创 2 层打样"],
    "power": "USB-C 5V / 2A",
    "serviceability": "拆 2 颗 M2 螺钉即可维护全部电子件"
  },
  "parts": [
    {"name": "底盘托架", "stl": "../design/exports/base.stl", "color": "#E07A22", "process": "FDM PETG", "qty": 1, "note": "零支撑平底打印"}
  ],
  "context_volumes": [
    {"name": "激光切割箱体（参考包络）", "center": [0, 0, 180], "size": [240, 220, 360], "color": "#C8A97E", "alpha": 0.16},
    {"name": "2 层主控 PCB（参考板卡）", "center": [0, 0, 315], "size": [130, 90, 1.6], "color": "#059669", "alpha": 0.55}
  ],
  "assembly_json": "../design/assembly.json",
  "pcb": {
    "title": "2 层主控载板（1.6mm · 1oz · 0/45/90° 走线）",
    "fcu_svg": "../electronics/pcb/blueprint-top.svg",
    "bcu_svg": "../electronics/pcb/blueprint-bottom.svg",
    "kicad_pcb": "../electronics/pcb/board.kicad_pcb",
    "kicad_dru": "../electronics/pcb/board.kicad_dru",
    "gerber_zip": "../electronics/pcb/gerber.zip"
  },
  "wiring_svg": "../schematic/wiring.svg",
  "concept_svg": "../design/concept.svg",
  "bom_csv": "../electronics/pcb/bom.csv",
  "pins": [
    {"pin": "D4", "signal": "SDA0", "device": "前向 Grove VL53L0X", "note": "I2C0 0x29"}
  ],
  "checklist": [
    {"gate": "G1", "item": "首件打印公差与安装孔穿销核验"},
    {"gate": "G2", "item": "KiCad 9 DRC 0 error / 0 unconnected / 0 钻孔碰撞"},
    {"gate": "G3", "item": "5V 限流通电与待机 0 dB 核验"},
    {"gate": "G4", "item": "全状态机触发与保护恢复测试"},
    {"gate": "G5", "item": "整机免胶水装配与 30 分钟连续烤机"}
  ],
  "downloads": [
    {"label": "一页纸 PRD", "href": "../prd.md", "kind": "doc"},
    {"label": "6 目录制造总包 ZIP", "href": "../delivery.zip", "kind": "zip"}
  ]
}
```

## 硬约束（编译器自动校验）

1. **禁止手画简笔画 PCB**：`pcb.fcu_svg` 与 `pcb.bcu_svg` 必须指向由 `kicad-cli pcb export svg` 导出的真实 SVG 文件。
2. **禁止裸 `.md` 链接**：`downloads` 中若指向 `.md` 文档，编译器会自动将其渲染为页内可读弹窗/折叠区，不输出裸 `.md` `href`（确保 100% 通过 `package_gate.py`）。
3. **100% 离线自包含**：所有 STL 三角网格、KiCad 双面蓝图 SVG、接线图 SVG、概念图 SVG 与 BOM CSV 全部内联编译进单一 `guide/index.html`，无任何外部 CDN 依赖。
