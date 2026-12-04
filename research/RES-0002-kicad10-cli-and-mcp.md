---
id: RES-0002
title: KiCad 10 (kicad-cli) 与 KiCAD-MCP-Server
type: repository
url: https://www.kicad.org/blog/2026/10/KiCad-10.0.8-Release/
owner: KiCad Development Team / mixelpixx / oaslananka
source_id: SRC-KICAD
skills: [FA-05, FA-07, AI-02, AI-04]
projects: [01-fab-genome]
version_or_commit: KiCad v10.0.8 (2026-10-30) / KiCAD-MCP-Server v2.9.0
license: GPL-3.0-or-later / MIT
lifecycle: queued
maturity: M3
evidence: E1
published: 2026-10-30
retrieved: 2026-12-03
last_verified: 2026-12-03
---

# KiCad 10 (`kicad-cli`) 与 KiCAD-MCP-Server

## 一句话价值

提供 100% 开源、纯文本可 Git diff 的 PCB 设计底座，以及具备一票否决权的无头 `kicad-cli` ERC/DRC/Gerber 检查流水线，并可通过 MCP 接入 AI Agent，直接对应 `Q-0003` 与 `EXP-0105`。

## 原始来源

- 官方发布：[KiCad 10.0.0 Released](https://www.kicad.org/blog/2026/03/Version-10.0.0-Released/)、[KiCad 10.0.8 Release](https://www.kicad.org/blog/2026/10/KiCad-10.0.8-Release/)
- 路线图与生态：[KiCad 2026 End of Year Fund Drive](https://www.kicad.org/blog/2026/12/2026-End-of-Year-Fund-Drive-The-Year-Our-Contributors-Doubled/)
- MCP 仓库：[mixelpixx/KiCAD-MCP-Server](https://github.com/mixelpixx/KiCAD-MCP-Server)、[oaslananka/kicad-mcp-pro](https://github.com/oaslananka/kicad-mcp-pro)
- 版本与获取日期：KiCad `v10.0.8`（2026-10-30），`KiCAD-MCP-Server v2.9.0`，获取日期 2026-12-03
- 许可证及使用限制：KiCad 为 GPLv3+；`KiCAD-MCP-Server` 为 MIT（其后续商业分支 `Konnect-EDA` 闭源，个人/学生免费）

## 输入、输出与依赖

- **输入**：`.kicad_sch`、`.kicad_pcb`、官方符号/封装库（`.kicad_sym`/`.kicad_mod`）、板厂设计规则。
- **输出**：JSON/文本格式 ERC 与 DRC 报告、Gerber、Drill、BOM、Pick-and-Place（CPL）与 3D `STEP`。
- **依赖**：本地安装 KiCad 10.x；JLCPCB 选料与导出常搭配 `kicad-jlcpcb-tools`。

## 外部声明（非本地结论）

- `kicad-cli sch erc` 与 `kicad-cli pcb drc` 可被 Agent 通过命令行或 MCP 自动调用，解析 JSON 报错并迭代修复间距、阻焊桥等几何违例（[Anthropic, Nov 2026](https://www.anthropic.com/research/claude-electronics-design)、[kicad-mcp-pro](https://github.com/oaslananka/kicad-mcp-pro)）。
- `KiCAD-MCP-Server v2.9.0` 支持 KiCad 9/10（SWIG/IPC API + `kicad-cli`），集成 JLCPCB 库存查询与 Freerouting 自动布线（[ProductFlo, Nov 2026](https://productflo.io/ai-tools/kicad-mcp-server-mixelpixx)）。
- KiCad 官方博客披露，计划于 2027 年初发布的 KiCad 11 将加入无头 `kicad-cli api-server`、原理图 IPC API 与内置 Git diff/merge（[KiCad Blog, Dec 2026](https://www.kicad.org/blog/2026/12/2026-End-of-Year-Fund-Drive-The-Year-Our-Contributors-Doubled/)）。

## 本地观察与实物证据

未复现。待在 `EXP-0105` 中搭建本地 `kicad-cli` ERC/DRC 门禁脚本，并在 XIAO 底座 PCB 上实测人工审查与制板流程。

## 维护与质量信号

2026-12-03 检查：KiCad 10 为 Linux Foundation 托管的活跃稳定主线（2026 年贡献者翻倍），CERN 于 2026 年 5 月发布 17,000+ 开源硬件库。

## 限制、安全与许可风险

- **禁止让 LLM 裸写原始 KiCad S-expression**：基准测试显示 `GPT-5.2` 直接生成原始 KiCad 文件仅 `10.53%` 有效、网表准确率 `0.53%`（[SchGen](https://arxiv.org/html/2605.30345v1)）。
- **0 DRC ≠ 电路能工作**：DRC 只校验几何可制造性，不校验电气功能正确性，投板前必须人工核对原理图、封装、电源树与板厂预览。

## 本地判断

- 能力成熟度：M3（确定性 CLI 校验 + MCP 驱动）
- 证据强度：E1（官方发布与社区案例，本地尚未复现）
- 是否值得复现：必选底座，直接作为 Fab Genome G0 默认 EDA 工具。

## 关联

- 技能卡：FA-05、FA-07、AI-02、AI-04
- 研究问题：[Q-0003](../knowledge/research-queue.md)
- 实验／项目：[Fab Genome 实验方案](../projects/01-fab-genome/experiment-plan.md)（`EXP-0105`）
- 相关或替代资源：[RES-0003（atopile / Diode Zener）](RES-0003-atopile-and-diode-zener.md)、[RES-0004（Seeed OPL KiCad Library）](RES-0004-seeed-opl-kicad-library.md)

## 下一步

在 G0 确认本地 KiCad 10 安装环境，并在 `EXP-0105` 中验证 `kicad-cli` 自动 ERC/DRC 与 Gerber/BOM/CPL 导出流程；任何投板动作须经人工批准。
