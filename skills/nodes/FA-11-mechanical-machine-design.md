---
id: FA-11
title: 机械／机器设计
fab_baseline: [FA-11]
ai_crosscutting: [AI-00, AI-01, AI-02, AI-04]
dependencies: [FA-00, FA-16, FA-01]
maturity: M1
evidence: E1
status: draft
last_verified: 2026-12-05
---

# FA-11｜机械／机器设计

## 传统能力目标

设计能稳定运动、可装配、可维护的机构与机器：完成传动与执行器选型、行程与限位设计、全行程刚体无干涉、极限位置受力校核、DFMA 可装配性与过线通道设计，并给出可复现的制造与装配文件。

## AI 可承担的具体任务

- **选型先于建模**：先查数据手册核定执行器噪声、堵转电流、供电预算与机械自锁需求，再定传动结构（桌面静音场景禁用存在死区蜂鸣且堵转超限的玩具舵机，见 [LSN-0006](../../knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)）。
- **行程包络与限位断言**（本轮新增，来自 [LSN-0009](../../knowledge/lessons/LSN-0009-limit-switch-and-homing-envelope.md)）：
  - 断言 `开关本体顶面 + 触发件行程 + 线缆弯曲余量 ≤ 结构顶面`，线缆出口必须在包络内；
  - 触发点须早于机械硬限位 1–2 mm；
  - 回零触发后回退固定量（参考 3–10 mm）+ 回零方向软件行程上限 + 到位复核开关状态（失败重跑）；
  - 开关装固定侧、触发件装运动侧，安装板留可调余量并显式留出螺丝与工具空间。
- **极限位置受力校核**：接近死点时收小行程上限，受拉耳片加厚并加大圆角（外部实录：过冲拉断打印件与铰链后把最大倾角限制到约 70°）。
- **全行程刚体零干涉校验**：在导出 STL 前运行自动化 3D 刚体扫掠干涉脚本，对静态壳体内壁包络与全行程多帧运动件做两两穿透断言（`penetration ≤ 0.05 mm`，仅放行显式白名单），见 [LSN-0005](../../knowledge/lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)。
- **DFMA 与过线通道**：核对 `壳体开口内径 > 内部最大刚性件对角线 + 4 mm`；严禁悬空螺柱与壳内盲操；为每束线预留能让接插件整头穿过的物理过线槽/空心穿线管（[LSN-0006](../../knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)）。
- **材料与构型建议**：按扭矩与受力形式选材料（外部实录：PLA 承受不住电机扭矩 → 改 PETG，并用 L 形改变力臂减少滑脱）。

## 所需上下文与输入

- [context/lab-profile.md](../../context/lab-profile.md)：真实设备、材料、库存与板厂工艺约束；
- 执行器与传感器数据手册（噪声、堵转电流、行程、FoV、工作距离）；
- `platform` / `genome` 中的外形、安装孔位、行程与供电预算；
- 外部证据：[RES-0009 仿生花朵传动机构与静音执行器调研](../../research/RES-0009-kinetic-flower-transmissions-and-actuators.md)、[RES-0011 系统集成（限位安装部分）](../../research/RES-0011-fabacademy-system-integration-window-limit-harness.md)；
- 经验卡：[LSN-0005](../../knowledge/lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)、[LSN-0006](../../knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)、[LSN-0009](../../knowledge/lessons/LSN-0009-limit-switch-and-homing-envelope.md)。

## 输出与文件格式

- 参数化 CAD 源码（`build123d` / `CadQuery` / 零依赖 Python 生成器）与可编辑源文件；
- 制造文件：流形封闭二进制 STL、1:1 毫米激光切割 `DXF`/`SVG`（含试片梳与件数断言）；
- 校验报告：流形拓扑、刚体扫掠干涉、限位包络断言、DFMA 校核表；
- 限位与回零参数表（触发提前量、回退量、软件行程上限、到位校验逻辑）；
- 装配顺序、紧固件清单与 BOM。

## 工具链与版本

- 参数化建模：`build123d`（见 [RES-0001](../../research/RES-0001-build123d-and-mcp.md)）或零依赖 Python 生成器；
- 干涉校验：仓库内 `verify_assembly_collisions.py` 一类自动化脚本（禁止肉眼目测查重）；
- 固件侧：回零与限位参数（参考 Grbl 默认：进给 500 mm/min、寻零 8000 mm/min、防抖 250 ms、回退 3.0 mm）。

## 人类审核点

- **执行器与传动选型签字**：噪声、堵转电流、供电预算、自锁需求必须由人依据数据手册确认；
- **极限位置与安全边界**：行程上限、缓冲与防过冲策略由人拍板；修改安全边界参数属必须人工批准事项；
- **物理制造与实测**：切割、打印、装配、限流通电与连续运行由人执行并回写实测误差。

## 验证方法

- 自动断言：STL `open_boundary_edges == 0`、全行程刚体扫掠 `penetration ≤ 0.05 mm`、限位包络断言、DFMA 开口内径校核；
- 数字验证：极限姿态与全行程多帧运动件干涉、齿轮啮合相位边界；
- 实物验证（门禁 2）：试片与配合实测、装配可达性、限位触发提前量实测、回零重复性、30 分钟连续运行。

## 已知失败与边界

- **外部实录（E1）**：采购执行器行程超出机构包络（用打印件触发内置限位缩短行程）；近垂直位过冲因连杆角度过浅拉断零件；步进电机撞上限位仍继续走；完全不装限位只靠步数上限；限位开关用扎带固定且没给螺丝留空间；PLA 受力件断裂；**2024 届补充**：开关座按数据手册尺寸建模并另设计小型打印固定件、到货型号与建模假定不符即需重设计、打印孔位需 +0.5 mm 公差才装得进螺丝。
- **本地经验（E2，属其他技能卡）**：[LSN-0005](../../knowledge/lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)、[LSN-0006](../../knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md) 已有机械建模与 DFMA 的本地证据，但**本卡自身尚未做独立验证**，故保持 `evidence: E1` / `status: draft`。
- **AI 边界**：不得凭参数记忆补单点工程细节（行程、间隙、噪声、堵转电流）；缺失信息必须显式标记为待确认。
- 数值边界：回退量 3–10 mm、提前量 1–2 mm、倾角 70° 均为外部单项目经验值，须按本机构刚度与步距重新取值。

## 评价指标

- 首次装配成功率、限位触发提前量实测偏差、回零重复性、全行程干涉断言通过率、返工轮次、连续运行时长、执行器噪声与堵转电流实测。

## 关联实验与项目

- 实验：暂无（下一步应补一次限位包络与回零的最小实验）。
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)（FA-11 不纳入首项目完整验证范围，见 [技能树 §5](../skill-tree-v0.1.md)）。

## 来源

- [RES-0009（仿生花朵传动机构与静音执行器调研）](../../research/RES-0009-kinetic-flower-transmissions-and-actuators.md)
- [RES-0011（Fab Academy 实录：系统集成／限位安装）](../../research/RES-0011-fabacademy-system-integration-window-limit-harness.md)
- [LSN-0005](../../knowledge/lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)、[LSN-0006](../../knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)、[LSN-0009](../../knowledge/lessons/LSN-0009-limit-switch-and-homing-envelope.md)
- 证据管线：[knowledge/harvest/README.md](../../knowledge/harvest/README.md)（2024–2026 三届学员实录，外部声明 E1；限位类抽取 2024 2 条 / 2025 8 条 / 2026 2 条）

## 下一步

1. 把「限位包络断言 + 触发提前量 + 回退量」写入机械生成器与校验脚本，形成可自动门禁的检查项；
2. 设计一次最小实验验证回零回退与到位校验逻辑，回写为本地证据后再考虑升级 `evidence`；
3. ~~待 2024 届抓取完成后做跨届交叉验证~~ **已完成**：2024 届定向补抽已落盘（`extractions-2024.jsonl`），「开关座按实测/数据手册建模」三届交叉验证成立，结论已回写 [LSN-0009](../../knowledge/lessons/LSN-0009-limit-switch-and-homing-envelope.md)；本卡仍保持 `evidence: E1` / `status: draft`。
