---
id: FA-01
title: 2D／3D 与参数化 CAD
fab_baseline: [FA-01]
ai_crosscutting: [AI-00, AI-01, AI-02, AI-04]
dependencies: [FA-00, FA-16]
maturity: M2
evidence: E1
status: researching
last_verified: 2026-12-03
---

# FA-01｜2D／3D 与参数化 CAD

## 传统能力目标

使用专业 CAD 工具完成可编辑的 2D/3D 参数化建模，保留源文件并导出可用于切割、3D 打印或装配验证的制造文件。

## AI 可承担的具体任务

- **代码化生成**：根据 JSON 参数（如 `Genome.morphology`）生成 `build123d` / `CadQuery` / `OpenSCAD` 参数化源码。
- **工具调用与几何校验**：通过 MCP 执行构建并运行 `validate()`、`clearance()`、`verify_spec()`（壁厚射线检测）与 `design_audit()`（±10% 参数扰动审计）。
- **2D 投影出图**：从 3D B-Rep 装配确定性投影切割板件为 `DXF`/`SVG`。

## 所需上下文与输入

- `platform` 硬件底座尺寸（PCB 外形、安装孔位、USB-C 禁布区）、[context/lab-profile.md](../../context/lab-profile.md) 中的加工幅面/实测板厚/kerf，以及 `build123d` 最新 `llms.txt`。

## 输出与文件格式

- 可编辑源码（`.py` / `.scad`）；
- 制造与交换文件：`STEP`、`3MF`、`DXF`、`SVG`（禁止以 `STL` 作为 CAD 中间交换格式）。

## 工具链与版本

- 首选：`build123d v0.13.0`（OCCT 8.0.1）+ `build123d-mcp`（见 [RES-0001](../../research/RES-0001-build123d-and-mcp.md)）；
- 备选：`CadQuery v2.8.0`、`OpenSCAD 2026.11-RC0`（Manifold 引擎）。

## 人类审核点

- 关键装配间隙、运动件防夹伤/防干涉检查、激光切割 kerf 与 3D 打印支撑/悬垂方向审核。

## 验证方法

- 数字侧：`BRepCheck` 流形校验、导出重读 `STEP` 复验、最小壁厚与干涉体积检查、±10% 参数扰动测试；
- 物理侧：激光试片与 3D 打印试件卡尺实测。

## 已知失败与边界

- [BenchCAD](../../research/RES-0007-benchcad-and-embodied-cad.md) 表明：LLM 单次编辑约 **64%** 会静默破坏无关特征，对 `loft`/`revolve`/`makeHelix` 召回近 0%，且偏向 `XY` 平面；必须限制特征语法并做逐步校验闭环。
- 尚无开箱即用的一键激光 kerf / 3D 打印悬垂角 MCP 检查原语。

## 评价指标

- 一次构建通过率、编辑后回归破坏率、双变体参数复用率、实物装配一次通过率。

## 关联实验与项目

- 实验：待执行 `EXP-0103`（Genome 到参数化 CAD 与制造文件）
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- [RES-0001（build123d & MCP）](../../research/RES-0001-build123d-and-mcp.md)
- [RES-0007（BenchCAD & Embodied CAD）](../../research/RES-0007-benchcad-and-embodied-cad.md)

## 下一步

在 `EXP-0103` 中用 `build123d` 消费 [genome-01-birch-mimosa.json](../../projects/01-fab-genome/genomes/genome-01-birch-mimosa.json) 与 [genome-02-origami-lotus.json](../../projects/01-fab-genome/genomes/genome-02-origami-lotus.json)，产出可复现的 E2 实验证据。
