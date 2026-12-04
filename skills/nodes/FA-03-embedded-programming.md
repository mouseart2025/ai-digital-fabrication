---
id: FA-03
title: 嵌入式编程
fab_baseline: [FA-03]
ai_crosscutting: [AI-01, AI-02, AI-04, AI-05, AI-07]
dependencies: [FA-00, FA-16]
maturity: M3
evidence: E2
status: experimented
last_verified: 2026-12-04
---

# FA-03｜嵌入式编程

## 传统能力目标

阅读微控制器与传感器数据手册，搭建编译烧录工具链，编写并调试包含输入、输出、状态机与串口日志的稳定嵌入式程序。

## AI 可承担的具体任务

- **声明式工程与代码生成**：从 `Genome.behavior` + `platform.hardware_map` 自动生成 C++ 配置头文件（`genome_config.h`）与 `platformio.ini`。
- **平台无关测试与无头编译**：将状态机抽离为纯 C++ 头文件并用本机编译器运行主动激励与安全不变量测试；配合 `PIO Agent (platformio-mcp)` 执行烧录与串口断言。
- **数字仿真与 HIL 测试**：通过 `Wokwi CLI/MCP` 与 `pytest-embedded` 注入主动输入激励，验证四状态转换与迟滞逻辑。

## 所需上下文与输入

- 只读 `platform-v0.1.json` 引脚映射与保留引脚表、官方 Seeed Grove 驱动库、以及结构化传感器规格说明（防数据手册幻觉）。

## 输出与文件格式

- 自动生成配置（`genome_config.h`）、可编译固件源码（`mimosa_fsm.h`、`main.cpp`）、`platformio.ini`、`diagram.json`/`wokwi.toml` 与本机 C++ 测试套件（`test_fsm.cpp`）。

## 工具链与版本

- 首选：`PlatformIO` + `jl-codes/platformio-mcp v3.1.0` + `Wokwi CLI v0.29.1` + `espressif/pytest-embedded v2.10.2`（见 [RES-0005](../../research/RES-0005-platformio-mcp-and-arduino-mcp.md)、[RES-0006](../../research/RES-0006-wokwi-cli-and-pytest-embedded.md)）；
- 本机宿主测试：`clang++ -std=c++17 -Wall -Wextra -Werror`（已在 [Log 04](../../projects/01-fab-genome/log/log-04-firmware-and-simulation.md) 实测通过）。

## 人类审核点

- 烧录前的人工授权（`.pio-mcp-policy.json` 设为 `flash_requires_approval`）；
- 首次通电限流保护、舵机实际限位与外接 Grove 模块真实引脚极性核验。

## 验证方法

- 本机 `clang++` 双变体主动激励与安全不变量测试（已通过）+ Wokwi 仿真 + 真实 XIAO + Grove 串口断言与 30 分钟连续运行测试。

## 已知失败与边界

- [EmbedGym](../../research/RES-0008-schgen-pcbschemagen-embedgym.md) 证明 **19.9%** 编译通过的固件会在运行时失败；
- 本项目 `Log 04` 实测抓出 AI 初版代码把“状态总时长”误当作“光照持续迟滞时长”的真实 bug，仅在第二变体（`hysteresis_s = 1.8 s`）主动激励测试中被暴露。

## 评价指标

- 仿真与实板测试通过率、一次烧录可运行率、相同输入在不同状态下产生可解释迟滞差异的验证结果。

## 关联实验与项目

- 实战记录：[Log 04（嵌入式固件生成与主动激励测试）](../../projects/01-fab-genome/log/log-04-firmware-and-simulation.md)
- 项目：[Fab Genome 造物基因](../../projects/01-fab-genome/experiment-plan.md)

## 来源

- [Log 04 本地可复现固件与测试证据](../../projects/01-fab-genome/log/log-04-firmware-and-simulation.md)（2026-12-04）
- [RES-0005（PIO Agent & Arduino MCP）](../../research/RES-0005-platformio-mcp-and-arduino-mcp.md)
- [RES-0006（Wokwi CLI & pytest-embedded）](../../research/RES-0006-wokwi-cli-and-pytest-embedded.md)
- [RES-0008（EmbedGym & DS2Agent）](../../research/RES-0008-schgen-pcbschemagen-embedgym.md)

## 下一步

在真实 XIAO ESP32-S3 + Grove ToF/光感硬件上烧录 `[env:birch_mimosa]`，替换模拟读数挂钩为真实 I2C 驱动并完成阶段 A 原型实测。
