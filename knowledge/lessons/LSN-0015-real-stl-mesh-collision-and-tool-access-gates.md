---
id: LSN-0015
title: 真实 STL 网格碰撞门禁、工具可达性 DFMA、坐标系防漂移与多视图联动核验规范
type: lesson
source_experiments: []
source_projects: [projects/01-fab-genome]
skills: [FA-01, FA-04, FA-05, FA-14]
applies_to_process: [3d-printing, mechanical-design, pcb-design, dfma, 3d-visualization]
applies_to_hardware: [xiao-esp32s3, drv8833, 1218-n20, grove-servo]
applies_to_tools: [python3, threejs, kicad]
lifecycle: draft
evidence: E1
created: 2026-12-06
last_reused: 2026-12-06
supersedes: []
---

# LSN-0015｜真实 STL 网格碰撞门禁、工具可达性 DFMA、坐标系防漂移与多视图联动核验规范

## 一句话经验

**手写近似包围盒碰撞检测会系统性漏掉真实曲面碰撞**；同时，螺孔“存在”不等于“螺丝刀拧得进去”，3D 预览坐标系与 STL 坐标系不同步也会制造大量虚假或隐蔽缺陷。必须把**基于真实导出 `.stl` 顶点的碰撞与间隙硬门禁**、**正有向体积（法线朝外）检查**、**螺丝刀可达通道检查**以及**原理图 ↔ 2 层布线图 ↔ 丝印三视图单源 ERC 联动**前置为生成管线的自动阻断门禁。

## 来源与上下文

- 实战来源：`projects/01-fab-genome` 从 v0.8.2 迭代至 v0.9.1 的 9 轮高密度结构与电控复审（详见 [REVIEW-0003](../reviews/REVIEW-0003-project01-v082-to-v091-visual-audit-to-automated-gates.md)）。
- 关键工具与产出：
  - 真实 STL 网格碰撞门禁：[verify_stl_assembly_gate.py](../../projects/01-fab-genome/generators/verify_stl_assembly_gate.py)
  - 10/10 DRC+ERC 原理图与布线图管线：[generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py)
  - 三栏全屏 CAD 驾驶舱 + 3D 零件矩阵模式：[guide/index.html](../../projects/01-fab-genome/guide/index.html)
- 关联既有经验：[LSN-0005](LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)、[LSN-0013](LSN-0013-constraints-first-silkscreen-pipeline-and-3d-single-source.md)、[LSN-0014](LSN-0014-fdm-boss-ribs-and-zero-overhang-design.md)、[RES-0015](../../research/RES-0015-mechanical-ai-cad-dfm-landscape.md)。

## 预期与实际

- 预期：已有 11 帧包围盒碰撞脚本与 `0 open edges` 流形检查，导出 STL 不应再有刚体穿壳或结构打架。
- 实际：通过 3D 驾驶舱逐层复审与新接入的真实 STL 网格门禁，连续抓出 5 类高危缺陷：
  1. **真实曲面穿壳**：4 根顶环立柱（`R=28.5+4.0=32.5 mm`）在 `Z=56 mm` 处刺穿弯曲的上层陶钵内壁（`r_in=31.90 mm`，干涉 `-0.59 mm`）；路线 A 舵机塔外角刺穿上罩 `-1.71 mm`；路线 B PETG 顶压板外角刺穿上罩 `-0.57 mm`、内角贴近垂直齿条齿顶仅 `+0.48 mm`。
  2. **工具不可达螺孔**：路线 A 舵机底部水平 M2 螺孔位于 `Y=23.8 mm`，正后方仅 `8.5 mm` 处被高 `25.5 mm` 的 M3 凸台彻底挡死，螺丝刀与螺钉根本无法伸入。
  3. **物理装配顺序死锁**：第 5 步先装了顶部 `Ø23 mm` WS2812B 灯珠，导致第 8 步内孔 `Ø12.8 mm` 的空心齿条物理上套不进中心白柱。
  4. **Z-up STL 与 Y-up WebGL 坐标系/绕序漂移**：Three.js Y-up 下 `(x=r*cos a, z=r*sin a)` 顺时针绕序导致自定义双键槽齿条法线全朝内被背面剔除；`+Z (90°)` 基准叠加 `+30°` 相位偏移导致 6 叉顶环在 3D 视口中撞上全部 4 颗 M3 螺栓。
  5. **电控检视缺口**：仅有绿油丝印 PCB 视图，缺少与 PCB 同源的**电路原理图（Schematic）**与无绿油遮挡的**2 层铜箔布线图（F.Cu/B.Cu）**，难以快速交叉核验网络。

## 可复用规则

1. **真实 STL 网格碰撞门禁优先于手写包围盒（Real-STL Gate）**
   - 任何装配级 STL 生成管线（如 `generate_3d_stl.py`）必须在导出末尾调用**直接读取二进制 `.stl` 顶点**的碰撞与净距门禁（参考 `verify_stl_assembly_gate.py`）：
     - 内部刚性结构与弯曲外壳内壁最小净距 $\ge 0.50\text{ mm}$；
     - 静止压板/槽壁与运动齿轮/齿条齿顶最小净距 $\ge 0.80\text{ mm}$；
     - 每个 STL 必须同时通过 `0 open boundary edges`、**正有向体积（`signed_vol > 0`，杜绝法线全朝内）**与**通孔射线穿刺畅通**三重门禁。
2. **螺丝刀与装配工具可达性审查（Tool-Access DFMA）**
   - 每颗螺钉除满足孔径公差外，沿拧入轴线后方必须保留无遮挡工具通道；若底部紧固位被相邻凸台遮挡，优先改为**自上而下直插式 U 型限位卡槽（免底螺）+ 顶部无遮挡单螺钉锁紧**。
3. **轴向套入件装配顺序校验**
   - 编写装配步骤时，沿同一中心轴套入的零件必须严格按**“小内径套筒先装 → 顶部大外径件后装”**排序（如空心齿条先于顶部灯珠就位）。
4. **Z-up STL 与 Y-up WebGL 几何同源与绕序防漂移**
   - 自定义 Three.js `BufferGeometry` 在 Y-up 极坐标 `(r cos a, y, r sin a)` 下须显式校验三角形外法线方向；角度相位计算须注明基准轴（`+X` vs `+Z`），并在脚本中对孔-槽最小角净距做数学断言（如 $\ge 22^\circ$）。
5. **工程级多视图检视标配（机电双域）**
   - **机械侧**：三栏全屏 CAD 驾驶舱（左可隐藏 1:1 分类零件栏 + 中 3D 视口 + 右参数与细化装配步），支持**步内直接高亮零件（不强制跳回整机）**与一键切换 **3D 零件矩阵平铺模式（Knolling Matrix）**做全局单件检视。
   - **电子侧**：由 `generate_pcb.py` 同源产出 **PCB 丝印图 + 标准电路原理图（Schematic + ERC-10 网表一致校验）+ 无绿油 2 层铜箔布线图（F.Cu/B.Cu）**，在网页检视器中支持三视图一键切换与跨视图网络联动高亮。

## 适用与不适用条件

- 适用：所有多件装配、含弯曲外壳/运动传动件与自定义 PCB 的开源硬件与 AI 数字制造项目。
- 不适用：单一实心摆件或无配合关系的纯外观 3D 模型。

## 反模式

- **只跑手写简化包围盒脚本就宣称“0 碰撞”**：简化盒子永远不会告诉你立柱顶角刺穿了 0.6 mm 的曲面陶钵。
- **在 3D 视图里用实心圆柱充当带孔零件**：会掩盖真实螺孔错位、悬空与遮挡问题，让视觉审查失效。
- **点选装配步骤里的零件却强制跳回整机**：破坏分步检查体验，让人无法核对中间态配合。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-06 | Project 01 v0.8.2–v0.9.1 全套管线与驾驶舱落地 | — | 真实 STL 门禁首次运行即自主抓出 5 处碰撞/贴边，全部归零通过 | — |
