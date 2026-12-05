---
id: REVIEW-0002
title: 阶段知识复盘 02｜Project 01 机械结构、DFMA 与 3D 检视十轮攻坚复盘（v0.3 → v0.5.0）
period: 2026-12-05
scope: Project 01（机械含羞草）从概念 3D 原型迭代至工程级 v0.5.0 3 件式 DFMA 与 ISO-53 传动闭环
status: completed
created: 2026-12-05
---

# 阶段知识复盘 02｜从“能动的 3D 概念图”到“可制造的工程结构”

## 本轮输入

- 外部机械与执行器调研：[RES-0009 仿生花朵传动机构与静音执行器调研](../../research/RES-0009-kinetic-flower-transmissions-and-actuators.md)
- 工程迭代代码与交付物：[generate_3d_stl.py](../../projects/01-fab-genome/generators/generate_3d_stl.py)（9 个流形封闭 STL）、[generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py)（v0.4 DRV8833 零短路 2 层板）、[mimosa_fsm.h](../../projects/01-fab-genome/firmware/src/mimosa_fsm.h)（25 kHz 超声波 PWM + 休眠自锁）、[guide/index.html](../../projects/01-fab-genome/guide/index.html)（v0.5.0 3D 工作室）
- 本轮沉淀经验卡：[LSN-0005](../lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)、[LSN-0006](../lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)、[LSN-0007](../lessons/LSN-0007-interactive-3d-inspection-ux.md)

## 我们遇到了什么问题（10 轮视觉与工程审查全记录）

在 v0.3 达成“有 3D 模型可看”之后，人类通过交互页面逐帧审查，在 10 轮迭代中精准暴露出 AI 生成机械硬件时最容易踩的 7 类深层坑：

| 阶段 | 暴露问题 | 根因本质 | 工程解决（最终落点） |
|---|---|---|---|
| v0.4.0 | 爱好级 MG90S 舵机死区蜂鸣、堵转超 USB 预算；曲柄连杆易卡死 | 未先做机电声学与摩擦调研 | 换用 `1218-N20` 蜗杆电机 + `DRV8833`（`25 kHz` PWM + `1.6 µA / 0 dB` 休眠自锁）+ 齿轮齿条直驱（[RES-0009](../../research/RES-0009-kinetic-flower-transmissions-and-actuators.md)） |
| v0.4.1 | 3D 曲面未封口、STL 存在开放边、零件缺少插接结构 | 用非封闭基础几何体拼外观，缺流形校验 | 全部改封闭实体，STL 导出加入 `verify_watertight_manifold()`（`0 open edges` 硬断言） |
| v0.4.2–0.4.4 | 花瓣齿轮与齿条无相位关联、方齿顶撞啮合受阻、无真实轴孔 | 缺少 ISO 齿轮数学方程，未给铰链/螺栓挖孔 | 采用 ISO-53 `20°` 渐开线齿轮 + `20°` 梯形齿条相位锁定方程，补齐 `Ø2.3 mm`/`Ø2.2 mm` 真实贯通孔与 8 步插销/夹装动画 |
| v0.4.5–0.4.6 | 方形耳片切入夹槽、领圈挡住齿轮、45° 螺柱撞上 8 瓣叉座 | 未做极限姿态刚体包络扫描与跨变体相位核对 | 圆角耳片（`R=3.6 mm`）+ 镂空领圈 + 外移夹槽 + `22.5°/157.5°/202.5°/337.5°` 跨变体无冲突螺栓角 |
| v0.4.7–0.4.8 | 内部概念方块、螺柱悬空、一体收口陶罐 `Ø68 mm` 装不进 `75 mm` 对角线 PCB、小齿轮全开脱齿 | 只画外观不推演装配路径，未核算全行程啮合边界 | 赤道分型宽口底碗（`Ø87.2 mm`）+ 12 齿连续啮合齿条 + 带加强筋螺柱 |
| v0.4.9 | 零件增多后难以逐件核对定位 | 缺少 CAD 级零件目录与双向定位 | 新增 14 零件交互目录 + Ghost & Glow（13% 幽灵透视）+ 平滑运镜 + 3D Raycaster 双向拾取 |
| v0.5.0 | 上下壳连接路径不清、点选高亮后“透视内部”按钮失效 | 壳体未明确夹紧受力链；材质 `clone()` 导致旧透视引用漂移 | 升级 **3 件式 DFMA 三明治架构**（底碗 + 开放中盘 + 零支撑套入上壳，底部/顶部各 4×M3 锁紧）；`toggleXray()` 直接驱动实时壳体材质 |

## 核心方法论升级（下个项目不再重蹈覆辙）

本轮复盘证明：**“能动的概念 3D 图”与“能装能打印的工程 CAD”之间横亘着 4 道硬门禁**。后续所有硬件项目在 AI 自主迭代阶段，必须把以下 4 条前置为**首版必过门禁**，而非等人类肉眼找茬后再返工：

1. **选型先于建模（Research-First Mechatronics）**：先用数据手册核定执行器噪声、堵转电流、供电预算与自锁方式，再定机械传动方案（[LSN-0006](../lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)）。
2. **DFMA 装配路径前置**：画外壳前先算开口内径 vs 最大内部刚性件对角线、明确每一颗螺丝的工具可达方向、明确每一根螺柱的承重底座与分型面免支撑打印方向（[LSN-0006](../lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)）。
3. **几何与运动学硬断言**：STL 强制 `0 open boundary edges`；所有连接副挖真实贯通孔；齿轮传动用标准渐开线 + 相位方程 + 双极限姿态刚体零干涉 + 全行程剩余啮合齿数校核（[LSN-0005](../lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)）。
4. **工程级 3D 检视标配**：超过 8 个零件即标配零件目录、Ghost & Glow 幽灵高亮、双向 3D 点击拾取、微动作装配动画，且所有视觉模式共享实时材质引用，交付前交叉回归“高亮 × 透视 × 变体”（[LSN-0007](../lessons/LSN-0007-interactive-3d-inspection-ux.md)）。

## 对项目资产的影响

- 已将上述 4 条硬门禁写入 [AGENTS.md](../../AGENTS.md) 第 2 节执行契约与 [FA-01 参数化 CAD](../../skills/nodes/FA-01-parametric-cad.md) 技能卡。
- 已将 [RES-0009](../../research/RES-0009-kinetic-flower-transmissions-and-actuators.md)、`LSN-0005`～`LSN-0007` 与本复盘同步挂载至 `mkdocs.yml` 公开文档站导航。

## 下一轮最小行动

1. 人类基于 v0.5.0 交互指南执行 Project 01 物理制造与装配实测（Gate 2），检验 3 件式 DFMA 壳体、ISO-53 齿轮间隙与 `1218-N20` 静音自锁的真实表现。
2. 启动 Project 02 时，首版即套用 `LSN-0005`～`LSN-0007` 硬门禁，统计结构返工轮次是否从 10 轮压缩至 ≤ 2 轮，并将有效规则晋级为 `validated_pattern`。
