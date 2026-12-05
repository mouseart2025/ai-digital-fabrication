---
id: FA-01
title: 2D／3D 与参数化 CAD
fab_baseline: [FA-01]
ai_crosscutting: [AI-00, AI-01, AI-02, AI-04]
dependencies: [FA-00, FA-16]
maturity: M2
evidence: E2
status: experimented
last_verified: 2026-12-05
---

# FA-01｜2D／3D 与参数化 CAD

## 传统能力目标

使用专业 CAD 工具完成可编辑的 2D/3D 参数化建模，保留源文件并导出可用于切割、3D 打印或装配验证的制造文件。

## AI 可承担的具体任务

- **代码化生成**：根据 JSON 参数（如 `Genome.morphology`）生成零依赖 2D SVG、流形封闭 3D 二进制 STL 或 `build123d` / `CadQuery` 参数化源码。
- **工具调用与几何校验**：自动校验加工床幅面、kerf 补偿后的孔径与孔边最小壁厚（Ligament）、STL 零开放边流形拓扑（`verify_watertight_manifold()`）、ISO 标准齿轮相位啮合边界以及极限姿态刚体零干涉。
- **DFMA 装配路径与 2D 投影出图**：校核壳体开口内径与内部最大刚性件对角线、免支撑分型面与螺柱受力链，并确定性导出 1:1 毫米 `DXF`/`SVG` 激光切割图与试片梳。

## 所需上下文与输入

- `platform` 硬件底座尺寸（PCB 外形、安装孔位、USB-C 禁布区）、[context/lab-profile.md](../../context/lab-profile.md) 中的加工幅面/实测板厚/kerf，以及 `build123d` 最新 `llms.txt`。

## 输出与文件格式

- 可编辑源码（`.py`）；
- 制造与交换文件：`STEP`、`3MF`、`STL`（须通过 `0 open boundary edges` 校验）、`DXF`、`SVG`（禁止以 `STL` 作为 CAD 二次编辑中间格式）。

## 工具链与版本

- 2D 零依赖生成与检查：[generate_cad.py](../../projects/01-fab-genome/generators/generate_cad.py)（Python 3 标准库，已本地复现）；
- 3D 零依赖流形 STL 生成器：[generate_3d_stl.py](../../projects/01-fab-genome/generators/generate_3d_stl.py)（已本地复现，9 个 STL 全部 `0 open edges`）；
- 3D B-Rep 首选：`build123d v0.13.0`（见 [RES-0001](../../research/RES-0001-build123d-and-mcp.md)、[mimosa_base_and_petals.py](../../projects/01-fab-genome/design/mimosa_base_and_petals.py)）。

## 人类审核点

- 关键装配间隙、零件排版完整件数核对、双极限姿态刚体零干涉、螺丝刀可达性与分型面免支撑打印方向、激光切割 kerf 审核。

## 验证方法

- 数字侧：孔边最小壁厚与幅面检查、件数完整性断言、STL `verify_watertight_manifold()`（`0 open boundary edges`）、ISO-53 齿轮双极限行程啮合齿数校核、3D 零件目录与 Ghost & Glow 人工检视；
- 物理侧：激光试片梳与 3D 打印试件卡尺实测。

## 已知失败与边界

- [BenchCAD](../../research/RES-0007-benchcad-and-embodied-cad.md) 表明 LLM 单次编辑约 **64%** 会静默破坏无关特征；
- 本项目 `Log 03` 实测暴露出 AI 写 2D 排版循环时易因边界 `break` 静默少排零件（初版少排 4 根连杆），必须加件数硬断言；
- Project 01 v0.3→v0.5.0 十轮审查暴露出 AI 写 3D 机械代码时的四大高频陷阱：开放曲面/非流形 STL、无孔概念块与悬空螺柱、方齿/脱齿非标啮合、未做极限姿态刚体包络与收口黑箱 DFMA 校核（详见 [LSN-0005](../../knowledge/lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)、[LSN-0006](../../knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)）。

## 评价指标

- 一次构建通过率、编辑后回归破坏率、双变体参数复用率、3D 结构返工轮次、实物装配一次通过率。

## 关联实验与项目

- 实战记录：[Log 03（2D/3D 参数化 CAD 与激光切割图）](../../projects/01-fab-genome/log/log-03-parametric-cad.md)、[REVIEW-0002（十轮机械与 DFMA 复盘）](../../knowledge/reviews/REVIEW-0002-project01-mechanical-dfma-iteration.md)
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- [Log 03 本地可复现脚本与生成结果](../../projects/01-fab-genome/log/log-03-parametric-cad.md)（2026-12-04）
- [LSN-0005 3D 机械建模硬门禁](../../knowledge/lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)（2026-12-05）
- [LSN-0006 DFMA 可装配性与静音执行器](../../knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)（2026-12-05）
- [RES-0001（build123d & MCP）](../../research/RES-0001-build123d-and-mcp.md)
- [RES-0007（BenchCAD & Embodied CAD）](../../research/RES-0007-benchcad-and-embodied-cad.md)

## 下一步

基于 v0.5.0 的 9 个流形封闭 STL 与激光切割图执行 Gate 2 物理试片与 3D 打印装配验证，实测回写齿轮间隙与 3 件式壳体止口公差。
