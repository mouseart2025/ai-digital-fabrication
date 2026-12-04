---
id: RES-0005
title: PIO Agent (platformio-mcp) 与 Arduino MCP Server
type: repository
url: https://github.com/jl-codes/platformio-mcp
owner: jl-codes / hardware-mcp
source_id: SRC-PIO-MCP
skills: [FA-03, FA-08, FA-09, AI-02, AI-07]
projects: [01-fab-genome]
version_or_commit: platformio-mcp v3.1.0 (2026-11) / arduino-mcp-server (2026, arduino-cli 1.x)
license: MIT
lifecycle: queued
maturity: M3
evidence: E1
published: 2026-11-01
retrieved: 2026-12-03
last_verified: 2026-12-03
---

# PIO Agent (`platformio-mcp`) 与 Arduino MCP Server

## 一句话价值

让 AI Agent 通过标准 MCP 与 JSON CLI 完成无头编译、GPIO 安全审计、带审批策略的烧录与串口断言验证，并内置 XIAO 硬件防呆规则，直接对应 `Q-0004`。

## 原始来源

- PIO Agent：[jl-codes/platformio-mcp](https://github.com/jl-codes/platformio-mcp)、[CODEX.md](https://github.com/jl-codes/platformio-mcp/blob/main/docs/CODEX.md)
- PlatformIO ESP32 v3 官方公告：[PlatformIO Blog (2026-10-18)](https://piolabs.com/blog/press-releases/esp32-arduino-v3-ai-development.html)
- Arduino MCP Server：[hardware-mcp/arduino-mcp-server](https://github.com/hardware-mcp/arduino-mcp-server)
- XIAO 板型清单：[PlatformIO XIAO ESP32C3](https://docs.platformio.org/en/latest/boards/espressif32/seeed_xiao_esp32c3.html)、[XIAO ESP32S3](https://docs.platformio.org/en/latest//boards/espressif32/seeed_xiao_esp32s3.html)、[XIAO ESP32C6](https://docs.platformio.org/en/latest/boards/espressif32/seeed_xiao_esp32c6.html)
- 版本与获取日期：`platformio-mcp v3.1.0`（2026-11 持续提交）；`arduino-mcp-server` 2026 活跃，获取日期 2026-12-03
- 许可证及使用限制：两者均为 MIT

## 输入、输出与依赖

- **输入**：`platformio.ini` 或 `.ino`/`.cpp` 工程、板型 FQBN、策略文件（`.pio-mcp-policy.json`）。
- **输出**：结构化 JSON 编译诊断、GPIO 安全检查结果、串口断言日志与 ELF 崩溃回溯。
- **依赖**：Node.js（`jl-codes/platformio-mcp`）+ PlatformIO Core，或 `arduino-cli 1.x`；实体烧录需 USB 串口连接。

## 外部声明（非本地结论）

- `jl-codes/platformio-mcp` 提供 `agent_build_diagnose`、`agent_safe_pin_audit`、`agent_flash_monitor_verify`（支持 `--expect-all` 与 `--reject-patterns` 拦截 `Guru Meditation`/`Brownout`/`WDT reset`）及策略档位（`read_only`、`build_only`、`flash_requires_approval`、`lab_runner`）（[platformio-mcp](https://github.com/jl-codes/platformio-mcp)）。
- `hardware-mcp/arduino-mcp-server` 内置 `data/board-reference.json` 与 `data/battery-charge-ic-reference.json`，显式编码了 XIAO ESP32S3/C3 的 11 个可用 GPIO、默认 I2C（`D4`/`D5`）、UART1 与 USB CDC 冲突、锂电 >1C 拦截及电池负极焊盘位置（[arduino-mcp-server](https://github.com/hardware-mcp/arduino-mcp-server)）。

## 本地观察与实物证据

未复现。待在 `EXP-0104` 中本地部署并设置 `flash_requires_approval` 策略，在 XIAO + Grove 行为原型上实测无头编译与串口状态机验证。

## 维护与质量信号

2026-12-03 检查：PlatformIO 官方于 2026-10-18 补齐 ESP32 Arduino Core v3 支持；社区存在同名冲突仓库 `powerdragonfire/platformio.mcp`（Python/`uvx`），选型时需按完整 GitHub 路径区分（[PlatformIO Community](https://community.platformio.org/t/platformio-mcp-do-these-tools-work-with-you/54336)）。

## 限制、安全与许可风险

- **物理安全风险**：无策略门禁的自动烧录或 GPIO 翻转可能损坏外接电机驱动或锂电池，必须开启 `flash_requires_approval` 与 `safety_preflight`。
- **硬件真值表需本地核对**：内置 JSON 仅覆盖部分 XIAO 型号，其他 SKU（如 C6/RP2040）仍需对照官方 Wiki 补充。

## 本地判断

- 能力成熟度：M3（受控构建/烧录/断言闭环）
- 证据强度：E1（开源仓库与文档，本地尚未复现）
- 是否值得复现：高优先级，适合作为 `EXP-0104` 默认嵌入式工具链。

## 关联

- 技能卡：FA-03、FA-08、FA-09、AI-02、AI-07
- 研究问题：[Q-0004](../knowledge/research-queue.md)
- 实验／项目：[Fab Genome 实验方案](../projects/01-fab-genome/experiment-plan.md)（`EXP-0104`）
- 相关或替代资源：[RES-0006（Wokwi CLI & pytest-embedded）](RES-0006-wokwi-cli-and-pytest-embedded.md)、[embedded-debugger-mcp](https://github.com/adancurusul/embedded-debugger-mcp)

## 下一步

在 `EXP-0104` 中配置 `platformio.ini` + `.pio-mcp-policy.json`，并把 XIAO 引脚安全规则同步到项目 `platform` 配置中；安装运行前由人工审核策略文件。
