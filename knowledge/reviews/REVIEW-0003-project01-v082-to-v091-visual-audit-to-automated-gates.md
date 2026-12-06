---
id: REVIEW-0003
title: 阶段知识复盘 03｜Project 01 从视觉复审到自动化硬门禁的闭环演进（v0.8.2 → v0.9.1）
period: 2026-12-05 ~ 2026-12-06
scope: Project 01（机械含羞草）从 v0.8.2 全通孔 STL 演进至 v0.9.1 真实 STL 网格碰撞门禁、10/10 原理图+布线图管线与全屏零件矩阵驾驶舱
status: completed
created: 2026-12-06
---

# 阶段知识复盘 03｜把每一轮人类视觉找茬，沉淀为永久运行的确定性代码门禁

## 本轮输入

- 外部前沿调研：[RES-0015 2026 结构工程师 AI 工具栈与 Code-CAD 确定性闭环调研](../../research/RES-0015-mechanical-ai-cad-dfm-landscape.md)
- 本轮新增经验卡：[LSN-0014 FDM 受力立柱、宽连桥与零悬空门禁规范](../lessons/LSN-0014-fdm-boss-ribs-and-zero-overhang-design.md)、[LSN-0015 真实 STL 网格碰撞门禁、工具可达性与多视图核验规范](../lessons/LSN-0015-real-stl-mesh-collision-and-tool-access-gates.md)
- 升级后的核心管线与工具：
  - [generate_3d_stl.py](../../projects/01-fab-genome/generators/generate_3d_stl.py) + [verify_stl_assembly_gate.py](../../projects/01-fab-genome/generators/verify_stl_assembly_gate.py)
  - [generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py)（10/10 DRC+ERC，同源输出 `.kicad_pcb` + 原理图/布线图/丝印 SVG）
  - [guide/index.html](../../projects/01-fab-genome/guide/index.html)（v0.9.1 三栏全屏 CAD 驾驶舱 + 12 步步内检视 + 3D 零件矩阵模式 + PCB 三视图联动）

## 视觉复审 → 代码门禁转化全记录（v0.8.2 → v0.9.1）

本轮 9 次连续迭代最有价值的收获不是“修好了某个零件”，而是把**人类在 3D 视口中肉眼发现的每一类结构/工艺缺陷，逐一转化为了机器可自动阻断的确定性门禁**：

| 版本 | 人类复审暴露的问题 | 根因本质 | 结构/页面修复 | 沉淀出的永久自动门禁 |
|---|---|---|---|---|
| **v0.8.2** | 下层电子碗缺螺孔、零件清单未严格按物理件 1:1 拆分 | 3D 与 STL 局部用实心块替代真实通孔；多个独立件被合并为同一 `partId` | 12 个 STL 全部补齐沉头/通孔/双防转键槽/D 扁孔；零件目录按 4 类 1:1 拆分 | `verify_through_hole_clear()`（40 处通孔 Möller–Trumbore 射线穿刺门禁） |
| **v0.8.3** | 零件清单在页面底部不便对照；8 步太粗；步内点零件强制跳回整机 | 布局非 CAD 三栏工作台；`selectPart()` 硬编码跳回终态 | 升级三栏全屏 CAD 驾驶舱（左可隐藏分类零件栏）+ 12 步双路线动态引导 + 步内直接高亮 | 步内零件可见性由 `getPartIntroStep()` 单源驱动 |
| **v0.8.4** | 3D 视口里螺柱实心堵孔、PCB 缺过孔、齿条圆孔插不进白柱导轨；第 5 步先装灯珠挡住第 8 步齿条 | 3D 预览未同步真实 STL 的中空孔与键槽；装配顺序未校核轴向套入外径 | 3D 全中空螺柱 + PCB 4×M3 过孔与焊盘 + 双键槽齿条 + 电机床加宽 + 灯珠移至第 9 步 | 轴向套入顺序规范写入 [LSN-0014](../lessons/LSN-0014-fdm-boss-ribs-and-zero-overhang-design.md) & [LSN-0015](../lessons/LSN-0015-real-stl-mesh-collision-and-tool-access-gates.md) |
| **v0.8.5–v0.8.6** | 立柱根部悬空、凸耳细颈、舵机座尖角 V 槽；3D 空心齿条“缺面不闭合” | 轮辐窄于柱底；矩形床与圆环脱节；Three.js Y-up 绕序写反致法线朝内 | 宽扇形连桥 + `12.6 mm` 轮辐 + 45° 锥根与径向加强筋 + 舵机座融外环 + 翻转齿条绕序 | `point_is_supported()` 柱底零悬空门禁 + `signed_vol > 0` 法线朝外门禁 |
| **v0.8.7** | 需要隐藏整机，将全部零件按类别平铺矩阵做全局单件检视 | 整机遮挡难以快速逐件巡检 | 新增一键切换 **「⊞ 零件矩阵平铺模式」**（4 行分类展台 + 360° 单件推近） | 矩阵自动从实时场景克隆并按路线/方案动态重排 |
| **v0.8.8–v0.8.9** | 柱根内侧仍有局部悬空；路线 A 舵机底螺孔被后方 M3 凸台挡死；6 叉顶环螺栓撞耳叉 | 连桥角宽小于柱根角半宽；水平底螺缺螺丝刀通道；3D `+Z` 基准重复加 `+30°` | 连桥扩至 `±13.5°`；舵机底耳改免螺钉 U 型直插卡槽；移除 3D 6 叉多余 `+30°` | 工具可达性 DFMA 规范 + 6/8 叉孔槽角净距 $\ge 22.5^\circ$ 断言 |
| **v0.9.0** | PCB 检视器缺少电路原理图与 2 层铜箔布线图核验 | 管线只导出绿油丝印渲染图，未从同源网表导出原理图与纯铜布线图 | `generate_pcb.py` 同源产出原理图 SVG + 2 层布线图 SVG；检视器升级三视图跨网高亮 | `ERC-10` 原理图网表 ↔ PCB 焊盘单源一致硬门禁（10/10） |
| **v0.9.1** | 路线 B 缺侧向加强筋；立柱顶与电机压板同时撞击弯曲上罩内壁与齿条外齿 | 旧碰撞脚本只查手写近似包围盒，未读取真实 `.stl` 网格与曲面内壁 | 新增真实 STL 网格碰撞门禁（首次运行即自主抓出 5 处碰撞/贴边）；立柱内收至 `R=27 mm`、压板与舵机塔精修净距、补齐路线 B 45° 加强筋 | `verify_stl_assembly_gate.py` 永久接入 `generate_3d_stl.py`（壳体 $\ge 0.5\text{ mm}$、压板-齿条 $\ge 0.8\text{ mm}$） |

## 下一阶段的核心工程资产与建议

1. **这套「4 层机械门禁 + 10 项电控门禁」已可直接复用于 Project 02**：
   - 机械 4 层自动门禁：`0 open edges` + `signed_vol > 0`（法线朝外）+ `40` 处射线通孔畅通 + `LSN-0014` 柱底零悬空 + `verify_stl_assembly_gate.py` 真实 STL 网格零碰撞/最小净距。
   - 电控 10 项自动门禁：`constraints.yaml` 单源驱动 + 9 项布局/走线/丝印/去耦/铺地 DRC + `ERC-10` 原理图单源网表一致 + 三视图（丝印/原理图/布线图）同源导出。
2. **向 `build123d` + OpenCASCADE 演进的时机**：当前纯 Python 参数化生成器已把三角网格门禁做到极致，但在需要**复杂自由曲面圆角（Fillet）与工业 STEP 交付**的下一个项目（Project 02）中，可直接按 [RES-0015](../../research/RES-0015-mechanical-ai-cad-dfm-landscape.md) 路线切入 `build123d` + `brief.md` 契约，并复用本轮沉淀的全部确定性门禁思想。
