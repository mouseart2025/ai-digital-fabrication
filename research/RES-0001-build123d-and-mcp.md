---
id: RES-0001
title: build123d 与 build123d-mcp
type: repository
url: https://github.com/gumyr/build123d
owner: Gumyr & community / pzfreo / Casys-AI
source_id: SRC-BUILD123D
skills: [FA-01, FA-02, FA-04, AI-02, AI-04]
projects: [01-fab-genome]
version_or_commit: build123d v0.13.0 (2026-09-21, OCCT 8.0.1)
license: Apache-2.0
lifecycle: queued
maturity: M3
evidence: E1
published: 2026-09-21
retrieved: 2026-12-03
last_verified: 2026-12-03
---

# build123d 与 build123d-mcp

## 一句话价值

用纯 Python + OpenCascade（OCCT）B-Rep 内核实现 JSON 参数驱动的可编辑参数化 CAD，同源导出 3D（`STEP`/`3MF`）与 2D 激光切割（`DXF`/`SVG`）文件，并借助 MCP 提供精确几何与壁厚校验，直接对应 `Q-0002` 与 `EXP-0103`。

## 原始来源

- 官方 URL：[gumyr/build123d Releases](https://github.com/gumyr/build123d/releases)
- 许可证文件：[build123d LICENSE](https://github.com/gumyr/build123d/blob/dev/LICENSE)
- MCP 生态：[pzfreo/build123d-mcp](https://github.com/pzfreo/build123d-mcp/blob/main/llms.md)、[Casys-AI/mcp-build123d](https://github.com/Casys-AI/mcp-build123d)
- 作者／机构：Gumyr 及开源社区（核心库）；pzfreo / Casys-AI（MCP 服务）
- 版本、发布日期与获取日期：`v0.13.0`（2026-09-21，底层 OCP 8.0.1），获取日期 2026-12-03
- 许可证及使用限制：核心库 Apache-2.0，商用与二次开发友好

## 输入、输出与依赖

- **输入**：Python 脚本（支持 `BuildPart`/`BuildSketch`/`BuildLine` 上下文管理器及代数运算模式）+ 外部 JSON 参数文件。
- **输出**：`STEP`、`BREP`、`STL`、`3MF`、`glTF`、`DXF`、`SVG`（支持 `build123d.drafting` 带尺寸标注的 2D 工程图）。
- **依赖**：Python 环境 + OCP（OpenCascade 绑定）；官方提供 `llms.txt` / `llms-full.txt` 供 LLM 检索 API。

## 外部声明（非本地结论）

- `build123d v0.13.0` 支持 `RigidJoint`/`RevoluteJoint` 装配约束、`Convexity` 几何属性与 `bd_materials` 质量体积计算（[build123d Releases](https://github.com/gumyr/build123d/releases)）。
- `pzfreo/build123d-mcp` 提供 3 层 AST/import 沙盒、`validate()`（`BRepCheck` + 导出重读 `STEP` 复验）、`clearance()`（干涉体积与最小壁厚）、`verify_spec()`（集成 `augura` 射线壁厚检测）以及 `design_audit()`（对顶层参数做 ±10% 扰动检测脆性参数）（[build123d-mcp](https://github.com/pzfreo/build123d-mcp/blob/main/llms.md)）。
- `Casys-AI/mcp-build123d` 提供容器化执行、SHA-256 产物摘要与确定性 UTC 时间戳的 `STEP` 导出（[mcp-build123d](https://github.com/Casys-AI/mcp-build123d)）。

## 本地观察与实物证据

未复现。待在 `EXP-0103` 中本地安装 `build123d v0.13.0`，验证同一 JSON Genome 生成切割片层（`DXF`/`SVG`）与 3D 打印连接件（`STEP`/`3MF`）的实测表现。

## 维护与质量信号

2026-12-03 检查：`v0.13.0` 发布于 2026-09-21，API 迭代较快（`v0.11.0` 解耦 VTK、`v0.12.0` 移除废弃方法），且官方主动维护 `llms.txt`。

## 限制、安全与许可风险

- **API 漂移风险**：LLM 若按旧版训练数据生成代码，容易调用已移除接口，必须挂载新版 `llms.txt` 或 MCP 文档。
- **代码执行安全**：本质上执行任意 Python 代码，接入 Agent 时必须使用沙盒（如 `build123d-mcp` 的 AST 过滤）或容器隔离。
- **工艺检查缺口**：公开文档未见内置一键激光 kerf 验证或 3D 打印悬垂角检查原语，需项目自写规则脚本补充。

## 本地判断

- 能力成熟度：M3（受控工具调用 + 几何校验闭环）
- 证据强度：E1（公开文档与开源发布，本地尚未复现）
- 是否值得复现：强烈推荐，列为 Fab Genome G0 首选 Code-CAD 候选。

## 关联

- 技能卡：FA-01、FA-02、FA-04、AI-02、AI-04
- 研究问题：[Q-0002](../knowledge/research-queue.md)
- 实验／项目：[Fab Genome 实验方案](../projects/01-fab-genome/experiment-plan.md)（`EXP-0103`）
- 相关或替代资源：CadQuery `v2.8.0`（[Releases](https://github.com/CadQuery/cadquery/releases)）、OpenSCAD `2026.11-RC0`（[Releases](https://github.com/openscad/openscad/releases)）

## 下一步

在 `EXP-0103` 中使用同一最小结构（含 PCB 安装孔 + 切割插槽 + 打印卡扣）进行本地复现，对比 `build123d` 与 `CadQuery` 的一次通过率与参数修改鲁棒性；执行外部安装前需人工确认环境隔离。
