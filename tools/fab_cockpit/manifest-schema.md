# 统一驾驶舱数据契约（`guide/cockpit-manifest.json` · v1.4）

> **核心原则**：Builder Agent **不再从零手写前端 HTML / CSS / 3D / PCB 渲染器**。  
> Agent 只需产出标准化工程资产 + 本 JSON 清单，然后执行：
> ```bash
> python3 tools/fab_cockpit/build_cockpit.py <workspace>/guide/cockpit-manifest.json
> ```
> 即可编译出柴火创客空间 × Seeed 统一视觉规范、100% 离线可用的 `guide/index.html`（内置 **6 阶段渐进式活文档进度条、Stage 0 骨架编译、Stage 1 多外观方案画廊、暗房/浅色图纸双主题切换、WebGL 1.0 硬件深度缓冲、零件矩阵平铺模式、分类零件清单、分步装配引导、原理图 + 双面 PCB + 接线图三图分离展示**）。

## 标准结构（v1.4 · 支持 Stage 0–5 渐进式点亮）

```json
{
  "title": "项目中文名称",
  "subtitle": "一句话产品体验与核心技术栈",
  "case_id": "fa-2025-example",
  "version": "v1.4",
  "stage": 5,
  "language": "zh-CN",
  "badges": [
    {"label": "STL 水密 PASS", "tone": "ok"},
    {"label": "KiCad DRC/ERC PASS", "tone": "ok"}
  ],
  "prd_summary": {
    "goal": "一句话产品目标与核心价值",
    "states": ["IDLE 待机", "ACTIVE 运行", "ALERT 提示"],
    "in_scope": ["核心交互与关键硬件功能"],
    "out_of_scope": ["本期不做的过度设计边界"]
  },
  "concept_options": [
    {
      "title": "方案 A · 极简桌面旋钮",
      "style": "Dieter Rams 极简",
      "summary": "低矮圆柱旋钮 + 隐藏底光漫射环",
      "image": "../design/concept-a.png",
      "pros": ["纯旋转体零支撑打印", "极简耐看"],
      "cons": ["远距离辨识度依赖底光"],
      "print_time": "~1.8h · 42g PLA",
      "recommended": true,
      "selected": false
    }
  ],
  "maker_summary": {
    "audience": "创客空间工作坊 / 桌面自用",
    "equipment": ["FDM 3D 打印机", "激光切割机", "嘉立创 2 层打样"],
    "power": "USB-C 5V / 2A",
    "serviceability": "拆 2 颗 M2 螺钉即可维护全部电子件"
  },
  "parts": [
    {
      "id": "base",
      "name": "底盘托架",
      "stl": "../design/exports/base.stl",
      "color": "#E07A22",
      "category": "printed",
      "step": 1,
      "process": "FDM PETG",
      "qty": 1,
      "note": "零支撑平底打印"
    }
  ],
  "hardware_items": [
    {"name": "M3×4mm 黄铜热熔螺母", "spec": "外径 4.2–4.5mm", "qty": 4, "category": "fasteners", "step": 1},
    {"name": "XIAO ESP32-S3", "spec": "Seeed COTS 主控", "qty": 1, "category": "electronics", "step": 2}
  ],
  "assembly_steps": [
    {"step": 1, "title": "压入热熔螺母与底座就位", "desc": "将 4 颗 M3 热熔螺母压入底盘立柱，检查与 PCB 孔位对齐。", "parts": ["base"]},
    {"step": 2, "title": "安装主控载板与传感器", "desc": "装入 XIAO 载板并锁紧 M3 螺栓。", "parts": ["pcb-tray"]}
  ],
  "context_volumes": [
    {"name": "2 层圆形主控 PCB（圆柱参考板卡）", "shape": "cylinder", "center": [0, 0, 12], "diameter_mm": 60, "height_mm": 1.6, "color": "#059669", "alpha": 0.55},
    {"name": "XIAO ESP32-S3 核心板", "center": [-12, 0, 16], "size": [21, 17.5, 5.2], "color": "#1E293B", "alpha": 0.72},
    {"name": "M2.5 紧固螺柱 #1", "shape": "cylinder", "center": [24, 0, 9], "diameter_mm": 4.5, "height_mm": 10, "color": "#94A3B8", "alpha": 0.75}
  ],
  "assembly_json": "../design/assembly.json",
  "pcb": {
    "title": "2 层主控载板（1.6mm · 1oz · 0/45/90° 走线）",
    "kicad_sch": "../electronics/pcb/board.kicad_sch",
    "schematic_svg": "../electronics/pcb/schematic.svg",
    "fcu_svg": "../electronics/pcb/blueprint-top.svg",
    "bcu_svg": "../electronics/pcb/blueprint-bottom.svg",
    "kicad_pcb": "../electronics/pcb/board.kicad_pcb",
    "kicad_dru": "../electronics/pcb/board.kicad_dru",
    "gerber_zip": "../electronics/pcb/gerber.zip"
  },
  "wiring_svg": "../schematic/wiring.svg",
  "section_svg": "../design/section-yz.svg",
  "ortho_image": "../design/concept-ortho-3view.png",
  "concept_svg": "../design/concept.svg",
  "bom_csv": "../electronics/pcb/bom.csv",
  "pins": [
    {"pin": "D4", "signal": "SDA0", "device": "前向 Grove VL53L0X", "note": "I2C0 0x29"}
  ],
  "checklist": [
    {"gate": "G1", "item": "首件打印公差与安装孔穿销核验"},
    {"gate": "G2", "item": "KiCad 9 ERC & DRC 0 error / 0 unconnected / 0 钻孔碰撞"},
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

1. **三图独立分离**：
   - `pcb.schematic_svg`（推荐由 `kicad-cli sch export svg` 导出）：负责**板内电路原理图**；
   - `pcb.fcu_svg` / `pcb.bcu_svg`（强制由 `kicad-cli pcb export svg` 导出）：负责**双面覆铜 PCB 蓝图**（严禁手画简笔画 PCB）；
   - `wiring_svg`（推荐由 `tools/fab_wiring/render_wiring.py` 生成）：负责**板外线束与接插件接线图**。
2. **内部 PCB / 关键模组 / 紧固件 `context_volumes` 必填（禁止空壳 3D 视口）**：
   - 凡项目包含 `parts` 且同时包含 `pcb` 或 `hardware_items`（开发板、编码器、灯环、传感器、M2/M3 螺钉/螺柱），**必须**在 `context_volumes` 中按真实装配坐标填入内部 PCB（圆形板用 `"shape": "cylinder"` + `diameter_mm` + `height_mm`）、关键外购模组与典型螺钉/铜柱参考体，确保用户开启幽灵透视（Ghost）或参考壳/板卡开关时能看清整机内部空间落位；若留空，编译器将输出 `[FAB-COCKPIT][WARN]`。
3. **零配置零件矩阵 + 声明式分步引导**：所有项目自动获得右上角「零件矩阵：关/开」平铺模式；填写 `assembly_steps`、`parts[].category/step` 与 `hardware_items` 后自动激活分步装配引导条与「已装 / 本步 / 第 N 步」状态徽章。
4. **禁止裸 `.md` 链接**：`downloads` 中若指向 `.md` 文档，编译器自动渲染为页内折叠区，不输出裸 `.md` `href`（确保 100% 通过 `package_gate.py`）。
5. **100% 离线自包含**：所有 STL 网格、原理图/PCB/接线图/概念图 SVG 与 BOM CSV 全部内联进单一 `guide/index.html`，无任何外部 CDN 依赖。
