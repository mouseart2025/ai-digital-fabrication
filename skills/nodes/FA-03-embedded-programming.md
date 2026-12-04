---
id: FA-03
title: 嵌入式编程
fab_baseline: [FA-03]
ai_crosscutting: [AI-01, AI-02, AI-04, AI-05, AI-07]
dependencies: [FA-00, FA-16]
maturity: M3
evidence: E1
status: researching
last_verified: 2026-12-03
---

# FA-03｜嵌入式编程

## 传统能力目标

阅读微控制器与传感器数据手册，搭建编译烧录工具链，编写并调试包含输入、输出、状态机与串口日志的稳定嵌入式程序。

## AI 可承担的具体任务

- **声明式工程与代码生成**：从 `Genome.behavior` + `platform.hardware_map` 生成状态机固件与 `platformio.ini`。
- **无头编译与诊断**：通过 `PIO Agent (platformio-mcp)` 或 `arduino-mcp-server` 自动编译、做 GPIO 安全审计并解析 ELF 崩溃回溯。
- **数字仿真与 HIL 测试**：通过 `Wokwi CLI/MCP` 与 `pytest-embedded` 注入主动输入激励，验证四状态转换与迟滞逻辑。

## 所需上下文与输入

- 只读 `platform-v0.1.json` 引脚映射与保留引脚表、官方 Seeed Grove 驱动库、以及结构化传感器规格说明（防数据手册幻觉）。

## 输出与文件格式

- 可编译固件源码（`.cpp`/`.h`）、`platformio.ini`、`diagram.json`/`wokwi.toml` 仿真配置与 `pytest-embedded` 测试套件。

## 工具链与版本

- 首选：`PlatformIO` + `jl-codes/platformio-mcp v3.1.0` + `Wokwi CLI v0.29.1` + `espressif/pytest-embedded v2.10.2`（见 [RES-0005](../../research/RES-0005-platformio-mcp-and-arduino-mcp.md)、[RES-0006](../../research/RES-0006-wokwi-cli-and-pytest-embedded.md)）；
- 调试进阶：`embedded-debugger-mcp v0.3.0`（SWD/JTAG/OpenOCD）。

## 人类审核点

- 烧录前的人工授权（`.pio-mcp-policy.json` 设为 `flash_requires_approval`）；
- 首次通电限流保护、舵机实际限位与外接模块真实引脚极性核验。

## 验证方法

- 编译 0 警告 + Wokwi 主动激励状态机测试 + 真实 XIAO + Grove 串口断言与 30 分钟连续运行测试。

## 已知失败与边界

- [EmbedGym](../../research/RES-0008-schgen-pcbschemagen-embedgym.md) 证明 **19.9%** 编译通过的固件会在运行时失败，被动串口日志会误放行 **24.9%–37.6%** 故障固件，且克隆传感器可能偏离官方手册；必须使用主动激励测试与实板复测。

## 评价指标

- 仿真与实板测试通过率、一次烧录可运行率、相同输入在不同状态下产生可解释迟滞差异的验证结果。

## 关联实验与项目

- 实验：待执行 `EXP-0104`（XIAO + Grove 行为原型）
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- [RES-0005（PIO Agent & Arduino MCP）](../../research/RES-0005-platformio-mcp-and-arduino-mcp.md)
- [RES-0006（Wokwi CLI & pytest-embedded）](../../research/RES-0006-wokwi-cli-and-pytest-embedded.md)
- [RES-0008（EmbedGym & DS2Agent）](../../research/RES-0008-schgen-pcbschemagen-embedgym.md)

## 下一步

在 `EXP-0104` 中基于 [genome-01-birch-mimosa.json](../../projects/01-fab-genome/genomes/genome-01-birch-mimosa.json) 跑通 PlatformIO 无头编译 + Wokwi 仿真 + XIAO 实板串口断言，将本卡推进至 E2。
