---
id: RES-0003
title: Code-EDA 工具链：atopile 与 Diode pcb (Zener DSL)
type: repository
url: https://github.com/atopile/atopile
owner: atopile (YC W24) / Diode Computers, Inc.
source_id: SRC-ATOPILE
skills: [FA-05, AI-02, AI-04]
projects: [01-fab-genome]
version_or_commit: atopile v0.15.9 (2026-09-11) / diodeinc/pcb v0.4.107 (2026-12)
license: MIT
lifecycle: queued
maturity: M3
evidence: E1
published: 2026-09-11
retrieved: 2026-12-03
last_verified: 2026-12-03
---

# Code-EDA 工具链：atopile 与 Diode `pcb` (Zener DSL)

## 一句话价值

用高语义、可版本控制的硬件描述代码（`.ato` / Starlark `.zen`）替代 LLM 容易出错的原始 KiCad 原理图编辑，并直接编译同步至 KiCad 10 完成 Layout 与检查，直接对应 `Q-0003`。

## 原始来源

- atopile：[GitHub atopile/atopile](https://github.com/atopile/atopile)、[PyPI v0.15.9](https://pypi.org/project/atopile/)
- Diode `pcb`：[GitHub diodeinc/pcb](https://github.com/diodeinc/pcb)
- 端到端实证案例：[Anthropic: Claude can design electronic prototypes from start to finish](https://www.anthropic.com/research/claude-electronics-design)（2026-11）
- 版本与获取日期：`atopile v0.15.9`（2026-09-11）；`diodeinc/pcb v0.4.107`（2026-12），获取日期 2026-12-03
- 许可证及使用限制：两者 CLI 与语言均采用 MIT 许可；Diode 另提供付费打样与设计服务

## 输入、输出与依赖

- **输入**：`.ato` 或 `.zen`（Starlark）代码文件、参数约束（如电压/分压断言）、LCSC/器件注册表。
- **输出**：同步到 KiCad 10 的原理图/PCB 工程、`IPC-2581`、Gerber、BOM 与 `STEP`。
- **依赖**：Python（atopile）或 Diode CLI + 本地 KiCad 10.x。

## 外部声明（非本地结论）

- `atopile` 支持参数化器件选型、LCSC/JLCPCB 集成与编译期物理量断言，编译后交由 KiCad 完成布局布线（[atopile PyPI](https://pypi.org/project/atopile/)）。
- `diodeinc/pcb` 的 Zener DSL 被 Anthropic 用于 2026 年 11 月的电子原型实验：Claude Fable 5.2 配合 Zener 与 KiCad 10 在 Diode `PCB Gym` 上取得 **69%** 通过率，并端到端产出了 3 块一次点亮的 4 层原型板（USB 扬声器、语音中枢、电子宠物）（[Anthropic, Nov 2026](https://www.anthropic.com/research/claude-electronics-design)）。

## 本地观察与实物证据

未复现。待在 `EXP-0105` 前做一个最小对比实验：用 `atopile` 或 `Zener` 描述 XIAO 电源保护与 Grove 接口，评估其与官方 XIAO 封装库集成的顺畅度。

## 维护与质量信号

2026-12-03 检查：`atopile` 在 PyPI 保持活跃迭代（`v0.15.9`）；`diodeinc/pcb` 在 2026 年 12 月持续提交（`v0.4.107`）且获得 Anthropic 官方研究验证。

## 限制、安全与许可风险

- **工程边界未覆盖认证测试**：Anthropic 明确指出其 3 块原型板均**未经过**完整电气验证、天线调谐、热测试或 EMI/EMC 认证（[Anthropic, Nov 2026](https://www.anthropic.com/research/claude-electronics-design)）。
- **版本强绑定**：`diodeinc/pcb` 明确要求 KiCad 10.x；首版若只是 14 引脚 XIAO 简单 2 层底座，需评估引入新 DSL 的学习成本是否高于直接 KiCad 原理图 + 人工审查。

## 本地判断

- 能力成熟度：M3（代码编译 + 约束断言 + KiCad 同步）
- 证据强度：E1（公开案例与开源仓库，本地尚未复现）
- 是否值得复现：值得做小规模可行性验证（作为 `EXP-0105` 的 Code-EDA 候选）。

## 关联

- 技能卡：FA-05、AI-02、AI-04
- 研究问题：[Q-0003](../knowledge/research-queue.md)
- 实验／项目：[Fab Genome 实验方案](../projects/01-fab-genome/experiment-plan.md)（`EXP-0105`）
- 相关或替代资源：[RES-0002（KiCad 10）](RES-0002-kicad10-cli-and-mcp.md)、[tscircuit](https://productflo.io/ai-tools/tscircuit)

## 下一步

在 `EXP-0105` 启动前用最小 XIAO 供电+I2C 上拉电路试跑 `atopile` 与 `diodeinc/pcb`，判断是否纳入首版正式流程或留作第二阶段扩展。
