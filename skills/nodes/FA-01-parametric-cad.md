---
id: FA-01
title: 2D／3D 与参数化 CAD
fab_baseline: [FA-01]
ai_crosscutting: [AI-00, AI-01, AI-02, AI-04]
dependencies: [FA-00, FA-16]
maturity: M2
evidence: E2
status: experimented
last_verified: 2026-12-04
---

# FA-01｜2D／3D 与参数化 CAD

## 传统能力目标

使用专业 CAD 工具完成可编辑的 2D/3D 参数化建模，保留源文件并导出可用于切割、3D 打印或装配验证的制造文件。

## AI 可承担的具体任务

- **代码化生成**：根据 JSON 参数（如 `Genome.morphology`）生成零依赖 2D SVG 或 `build123d` / `CadQuery` 参数化源码。
- **工具调用与几何校验**：自动校验加工床幅面、kerf 补偿后的孔径与孔边最小壁厚（Ligament），以及 3D 装配干涉。
- **2D 投影出图**：从参数化源码确定性导出 1:1 毫米 `DXF`/`SVG` 激光切割图与试片梳。

## 所需上下文与输入

- `platform` 硬件底座尺寸（PCB 外形、安装孔位、USB-C 禁布区）、[context/lab-profile.md](../../context/lab-profile.md) 中的加工幅面/实测板厚/kerf，以及 `build123d` 最新 `llms.txt`。

## 输出与文件格式

- 可编辑源码（`.py`）；
- 制造与交换文件：`STEP`、`3MF`、`DXF`、`SVG`（禁止以 `STL` 作为 CAD 中间交换格式）。

## 工具链与版本

- 2D 零依赖生成与检查：[generate_cad.py](../../projects/01-fab-genome/generators/generate_cad.py)（Python 3 标准库，已本地复现）；
- 3D B-Rep 首选：`build123d v0.13.0`（见 [RES-0001](../../research/RES-0001-build123d-and-mcp.md)、[mimosa_base_and_petals.py](../../projects/01-fab-genome/design/mimosa_base_and_petals.py)）。

## 人类审核点

- 关键装配间隙、零件排版完整件数核对、运动件防夹伤/防干涉检查、激光切割 kerf 与 3D 打印支撑方向审核。

## 验证方法

- 数字侧：孔边最小壁厚与幅面检查、件数完整性断言、3D `BRepCheck` 与干涉检查；
- 物理侧：激光试片梳与 3D 打印试件卡尺实测。

## 已知失败与边界

- [BenchCAD](../../research/RES-0007-benchcad-and-embodied-cad.md) 表明 LLM 单次编辑约 **64%** 会静默破坏无关特征；
- 本项目 `Log 03` 实测暴露出 AI 写 2D 排版循环时易因边界 `break` 静默少排零件（初版少排 4 根连杆），必须加件数硬断言。

## 评价指标

- 一次构建通过率、编辑后回归破坏率、双变体参数复用率、实物装配一次通过率。

## 关联实验与项目

- 实战记录：[Log 03（2D/3D 参数化 CAD 与激光切割图）](../../projects/01-fab-genome/log/log-03-parametric-cad.md)
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- [Log 03 本地可复现脚本与生成结果](../../projects/01-fab-genome/log/log-03-parametric-cad.md)（2026-12-04）
- [RES-0001（build123d & MCP）](../../research/RES-0001-build123d-and-mcp.md)
- [RES-0007（BenchCAD & Embodied CAD）](../../research/RES-0007-benchcad-and-embodied-cad.md)

## 下一步

在本机安装 `build123d` 运行 `mimosa_base_and_petals.py` 导出 3D `STEP` 做干涉检查，并在 `Log 05` 进行激光试片与 3D 打印实测验证。
