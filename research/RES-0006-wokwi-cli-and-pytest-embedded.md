---
id: RES-0006
title: Wokwi CLI/MCP 与 pytest-embedded
type: repository
url: https://github.com/espressif/pytest-embedded
owner: Wokwi (CodeMagic LTD) / Espressif
source_id: SRC-PYTEST-EMB
skills: [FA-03, FA-14, AI-04, AI-05]
projects: [01-fab-genome]
version_or_commit: wokwi-cli v0.29.1 / pytest-embedded v2.10.2 (2026-11-25)
license: MIT (CLI & pytest-embedded); Wokwi cloud sim proprietary
lifecycle: queued
maturity: M3
evidence: E1
published: 2026-11-25
retrieved: 2026-12-03
last_verified: 2026-12-03
---

# Wokwi CLI/MCP 与 `pytest-embedded`

## 一句话价值

用同一套 `pytest` 测试用例同时驱动云端数字仿真（原生支持 XIAO ESP32-C3/C6/S3）与物理串口/JTAG 硬件在环测试，堵住“编译通过但运行时失败”的漏洞，直接对应 `Q-0004` 与 `Q-0006`。

## 原始来源

- Wokwi：[wokwi/wokwi-cli Releases](https://github.com/wokwi/wokwi-cli/releases)、[Wokwi ESP32 Docs](https://docs.wokwi.com/guides/esp32)、[Wokwi MCP Support](https://docs.wokwi.com/wokwi-ci/mcp-support)、[Wokwi Agent Skills](https://docs.wokwi.com/wokwi-ci/agent-skills)
- `pytest-embedded`：[espressif/pytest-embedded](https://github.com/espressif/pytest-embedded)、[PyPI v2.10.2](https://pypi.org/project/pytest-embedded/)
- 版本与获取日期：`wokwi-cli v0.29.1`（2026 下半年）；`pytest-embedded v2.10.2`（2026-11-25），获取日期 2026-12-03
- 许可证及使用限制：`wokwi-cli` 与 `pytest-embedded` 为 MIT；Wokwi 仿真后端为云端闭源服务（需 `WOKWI_CLI_TOKEN`）

## 输入、输出与依赖

- **输入**：编译产出的 ELF 固件、`wokwi.toml`、`diagram.json`、Python `pytest` 状态机测试用例。
- **输出**：`dut.expect()` 串口断言结果、JUnit XML 测试报告、仿真截图与 GDB 调试端口。
- **依赖**：Python + `pytest-embedded`；使用 Wokwi 时需网络与 Token（离线替代可选 [Renode v1.16.0](https://github.com/renode/renode/releases) 或 [Velxio](https://github.com/davidmonterocrespo24/velxio)）。

## 外部声明（非本地结论）

- Wokwi 原生支持 `Seeed Studio XIAO ESP32-C3`、`XIAO ESP32-C6` 与 `XIAO ESP32-S3`，并于 2026 年 11 月提供 Agent Skills 与实验性 `wokwi-cli mcp`（`stdio` 模式），支持 Agent 启动仿真、读串口、按虚拟按键与截屏（[Wokwi ESP32 Docs](https://docs.wokwi.com/guides/esp32)、[Wokwi MCP Support](https://docs.wokwi.com/wokwi-ci/mcp-support)）。
- `pytest-embedded` 通过 `--embedded-services` 切换 `wokwi`/`qemu` 与 `serial`/`esp`/`idf`/`arduino`/`jtag`，实现仿真与实板测试代码复用（[espressif/pytest-embedded](https://github.com/espressif/pytest-embedded)）。

## 本地观察与实物证据

未复现。待在 `EXP-0104` 中为 Fab Genome 四状态行为引擎编写最小 `pytest-embedded` 用例，先在 Wokwi 跑通状态迟滞/超时逻辑，再切换到真实 XIAO 硬件复测。

## 维护与质量信号

2026-12-03 检查：`pytest-embedded` 为 Espressif 官方生产级 CI 工具（2026-11-25 更新 `v2.10.2`）；`wokwi-cli` 持续跟进 Agent/MCP 工作流。

## 限制、安全与许可风险

- **云端依赖与配额**：`wokwi-cli` 需联网访问云端仿真器与配置 Token，本地离线场景或 ARM/Zephyr 芯片应回退到 Renode。
- **仿真与实物偏差**：仿真无法完全覆盖真实传感器噪声、电机堵转电流或克隆模块寄存器差异，仍必须过实板 HIL 测试。

## 本地判断

- 能力成熟度：M3（数字仿真与物理 HIL 统一测试框架）
- 证据强度：E1（官方文档与生产 CI 工具，本地尚未复现）
- 是否值得复现：强烈推荐，与 `EXP-0104`、`REQ-03`、`REQ-04` 高度匹配。

## 关联

- 技能卡：FA-03、FA-14、AI-04、AI-05
- 研究问题：[Q-0004 / Q-0006](../knowledge/research-queue.md)
- 实验／项目：[Fab Genome 实验方案](../projects/01-fab-genome/experiment-plan.md)（`EXP-0104`、`EXP-0106`）
- 相关或替代资源：[RES-0005（PIO / Arduino MCP）](RES-0005-platformio-mcp-and-arduino-mcp.md)、[RES-0008（EmbedGym）](RES-0008-schgen-pcbschemagen-embedgym.md)

## 下一步

若 G0 选定 XIAO ESP32-C3/S3/C6，在 `EXP-0104` 中先建 `diagram.json` + 1 套 `pytest-embedded` 四状态转换测试，验证主动激励测试是否能拦截状态机缺陷。
