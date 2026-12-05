---
id: LSN-0013
title: 约束文件先行、完整丝印工艺管线与 3D 单源工程视图（根治文档漂移与“概念图感”）
type: lesson
source_experiments: []
source_projects: [projects/01-fab-genome]
skills: [FA-05, FA-01, FA-14]
applies_to_process: [pcb-design, electronics-production, documentation, 3d-visualization]
applies_to_hardware: [xiao-esp32s3, drv8833]
applies_to_tools: [python3, kicad, threejs]
lifecycle: draft
evidence: E1
created: 2026-12-05
last_reused: 2026-12-05
supersedes: []
---

# LSN-0013｜约束文件先行、完整丝印工艺管线与 3D 单源工程视图

## 一句话经验

Maker 视角审视项目交互指南与 PCB 时，最容易暴露“外行感”的三大病灶是：**（1）参数散落在脚本与 HTML 中导致多版本漂移；（2）PCB 只有裸位号没有专业丝印设计管线与防压焊盘检查；（3）手绘 2D 工程矢量图落后于最新 3D 模型**。解法是把 `constraints.yaml` 设为单一真相源、把 `F.SilkS`/`F.CrtYd` 与 9 项确定性门禁纳入生成器，并用 **Live 3D 工程视图卡片** 彻底取代静态结构 SVG。

## 来源与上下文

- 本地项目 Maker 视角审计：`projects/01-fab-genome/guide/index.html`（v0.7.1 审视暴露出 `<title>`/`STEPS`/`DOCS`/`CHECKS` 停留在 v0.4–v0.5.1、`#drawings` 静态 SVG 仍为卧式电机与矩形板、`F.SilkS` 缺少 Pin-1/极性/排针脚位与避让校验）。
- 外部调研支撑：[RES-0014 2026 AI PCB 设计生态与双引擎接入调研](../../research/RES-0014-ai-pcb-design-2026-landscape-and-dual-engine.md)（OmniLayout 揭示器件重叠通病、业内创客小板实测点名缺地过孔/去耦不合理/丝印压焊盘四大高频坑）。
- 关联既有经验：[LSN-0008](LSN-0008-circular-structural-pcb-and-layout-drc.md)、[LSN-0012](LSN-0012-pcb-net-connectivity-and-milling-tolerance.md)。

## 预期与实际

- 预期：结构与 PCB 迭代到 v0.7.1 后，网页指南同步反映最新状态，创客照图即可打样焊接。
- 实际：
  1. 网页首屏缺少产品体验与使用指南，直接抛工程术语；且 `STEPS`、`DOCS`、`PARTS_CATALOG`、`WIRE_SPECS`、`CHECKS` 多处残留 `v0.4` 卧式电机与 `60×45 mm` 矩形板旧文案。
  2. PCB 仅有器件外框与位号，缺少 **Pin-1 圆点/倒角、电容/二极管极性标识、接插件逐脚定义丝印、板名/版本/USB-C 朝向箭头**，也未做丝印距焊盘 `≥ 0.15 mm` 校验与 `F.CrtYd` 输出。
  3. `#drawings` 区块的 3 张静态 SVG 在多次结构迭代后与 3D 模型严重背离。

## 可复用规则

1. **约束文件先行（`constraints.yaml` Single Source of Truth）**
   - 每个硬件项目必须在 `electronics/pcb/constraints.yaml` 中显式声明机械外形、安装孔、板厂工艺窗口、丝印字高/线宽/避让间距、电源与信号线宽分级、去耦电容最大距离。
   - 生成脚本、DRC 校验器与网页参数卡片统一从该约束导出，严禁在 HTML 中手抄写死版本号、过孔数或减重百分比。
2. **PCB 丝印设计管线与九项确定性门禁（扩展 LSN-0008 / LSN-0012）**
   - 除原有 6 项门禁（0 短路、0 悬空、0 Courtyard 重叠、0 90° 拐角、板边净距、网络连通图零孤岛）外，强制新增：
     - **门禁 #7（丝印完整度与防压焊盘）**：所有 IC/接插件须有 Pin-1 标识，有极性器件须有 `+`/阴极杠，所有板外接插件须有逐脚功能丝印，板面须含板名/版本号/接口方向箭头；所有丝印文字与框线距任意焊盘及钻孔边缘 `≥ 0.15 mm`。
     - **门禁 #8（Courtyard 导出与去耦距离）**：在 `.kicad_pcb` 与网页查看器中显式输出 `F.CrtYd` 外廓层；关键储能/去耦电容（如电机驱动 `VM` 与灯珠电源）距目标供电引脚直线距离须满足 `constraints.yaml` 上限。
     - **门禁 #9（GND 连续性与过孔核查）**：确认 `B.Cu` 地平面覆盖全部 GND 焊盘并具备必要接地过孔/测试点回流。
3. **Live 3D 工程视图卡片替代静态结构矢量图**
   - 禁止在交互指南里保留长期失步的手绘 2D 结构 SVG；改用 **由同一套 Three.js 场景驱动的 3D 工程视图预设卡片**（爆炸图、剖视图、视窗特写、PCB 俯视），点击直接驱动 3D 主视口切换机位/透明度/爆炸度，保证“3D 一改，图解同步更新”。
4. **Maker 首屏与 G1–G5 分闸门验收清单**
   - 交互指南首屏先讲 **产品体验、四态/日常用法、复刻所需设备与门槛**，再进 3D 工程视口。
   - 现场验收清单按 **G1（约束与BOM）→ G2（网表与PCB丝印）→ G3（3D打印与五金）→ G4（机械装配与视窗/限位）→ G5（限流通电与整机实测）** 分闸门组织，并显式区分“机器自动验证”与“人工目检/实测签核”。

## 适用与不适用条件

- 适用：所有采用代码化 CAD/PCB 与单页 HTML 交付的数字制造项目与创客空间工作坊。
- 不适用：无需面向外部 Maker 复刻的一次性验证脚手架。

## 反模式

- **静态 SVG 充当迭代期工程图**：结构改 3 轮，SVG 停在第 1 轮，直接误导现场装配。
- **裸位号丝印**：只印 `J_LIM` 不印 `1:GND 2:CLS 3:OPN`，焊接与插线必然翻车。
- **版本号与清单分散硬编码**：改了核心模型却忘了改 `STEPS`、`DOCS`、`CHECKS`。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-05 | 首次建卡（Project 01 v0.8.0 升级依据） | — | — | — |
