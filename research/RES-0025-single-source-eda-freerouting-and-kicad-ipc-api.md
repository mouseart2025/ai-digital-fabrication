---
id: RES-0025
title: "单源原理图/PCB 网表架构、FreeRouting Specctra DSN/SES 高密回环与 KiCad 10/11 IPC API 迁移调研"
type: guide
url: https://dev-docs.kicad.org/en/apis-and-binding/pcbnew/index.html
lifecycle: triaged
evidence: E1
last_verified: 2026-12-22
---

# RES-0025｜单源原理图/PCB 网表架构、FreeRouting Specctra DSN/SES 高密回环与 KiCad 10/11 IPC API 迁移调研

## 1. 调研背景与核心结论

在 `v0.18.0` 基线下，`ai-digital-fabrication` 已拥有纯 Python 标准库的声明式原理图编译器（`tools/fab_sch/build_schematic.py`）、声明式 2 层 PCB 编译器（`tools/fab_pcb/build_pcb.py` + `router.py`）、JLCPCB SMT 导出（`smt_export.py`）与 KiCad CLI 门禁（`tools/fab_gates/kicad_gate.py`）。但在迈向中高密度板卡、跨平台 CI 以及 KiCad 10/11 演进时，电子管线存在三处明确的结构性缺口（对应 `knowledge/research-queue.md` 中的 `Q-0013`）：

1. **原理图与 PCB 仍是双清单维护**：`build_schematic.py` 消费 `schematic-manifest.json`（含 `left_pins` / `right_pins`），而 `build_pcb.py` 消费独立的 `pcb-manifest.json`（含 `type`、`x/y/rot`、`pins`、`lcsc`）。两份清单若各自维护，极易产生位号、引脚号或网络名漂移，且缺少自动化“原理图 ↔ PCB 网表一致性”硬断言。
2. **纯 Python 内置 A\* 路由器面向 2 层创客板优化，不支持高密/差分/4 层板外置求解**：内置 `router.py` 适合 ≤ 40 焊盘、2 层规则板；面对 QFN 细间距、密集排针或 4 层板时，需要一条**零 GUI、可脚本化、许可证隔离**的外部自动布线回环。
3. **`kicad_gate.py` 强依赖 macOS 路径下的 SWIG `pcbnew`**：当前 `run_kicad_gate()` 仅在 macOS `Frameworks/Python.framework` 下调用 `import pcbnew` 执行 `ZONE_FILLER`，既未在 `kicad-cli pcb drc` 中启用 `--refill-zones`，也未兼容 Linux/Windows 或应对 KiCad 11 彻底移除 SWIG 的断崖风险。

围绕这三条主线完成官方与开源生态调研后，核心结论如下：

1. **KiCad 9/10/11 无头策略应采用“三层版本感知后端”而非盲目提前硬切 IPC**：KiCad 官方明确 SWIG `pcbnew` 自 KiCad 9 起弃用并计划在 **KiCad 11.0 彻底移除**；但在当前稳定版 KiCad 9 / 10（10.0.0 于 2026-03-20 发布）中，Protobuf IPC API（`kicad-python` / `kipy`）仍绑定 GUI 主事件循环且默认关闭，**真正的无头 IPC（`kicad-cli api-server` + `KiCad(headless=True)`）需等到 KiCad 11 / 10.99 nightly 与 `kicad-python >= 0.9.0`**。同时，截至 KiCad 10.0.7，`kicad-cli` 虽已支持 `pcb drc --refill-zones`（内存重填覆铜后做 DRC），但仍无独立的“覆铜并回写 `.kicad_pcb`”命令行。因此正确路线是：**第一层 `kicad-cli`（含 `--refill-zones`）承担全部 ERC/DRC/Gerber/钻孔/SVG/渲染；第二层 `pcbnew` 子进程仅在 KiCad 9/10 负责无头覆铜落盘（跨平台探测 + 缺失时优雅降级而非硬崩）；第三层预留 `kipy` 无头探针供 KiCad 11 平滑接管**。
2. **FreeRouting + 纯 Python Specctra DSN/SES 是最优外部高密布线回环**：Specctra `.dsn`（输入）与 `.ses`（输出）均为纯 ASCII S-表达式格式，与 KiCad、EasyEDA Pro、Fusion 通用。`fab_pcb` 完全可以用纯 Python stdlib 直接把 `BoardOutline + placed + net_pads` 导出为 `.dsn`，经子进程/Docker 隔离调用 **FreeRouting CLI**（`java -jar freerouting.jar -de in.dsn -do out.ses`），再将 `.ses` 中的 `(wire (path ...))` 与 `(via ...)` 解析回 `Segment`/`Via` 并经 `kicad_gate.py` 验真——**全程零 KiCad GUI，且通过 `tools/adapters/freerouting_cli/` 严格隔离其 GPL-3.0 许可证**。
3. **以 `fab-electronics/v1` 单源清单桥接 `fab_sch` 与 `fab_pcb`，零破坏向后兼容**：新增轻量单源清单 `electronics-manifest.json` 与编译/对账脚本 `tools/fab_pcb/compile_electronics.py`，器件与引脚网表只写一次，自动同时编译 `schematic-manifest.json` + `pcb-manifest.json` 并执行双向网表等价校验（`SCH-PCB-01`），同时保留原有独立调用 `build_schematic.py` 与 `build_pcb.py` 的 100% 兼容。

---

## 2. 专题一：KiCad 9 / 10 / 11 SWIG 弃用与无头 IPC API 演进

### 2.1 官方时间线与真实能力边界（已核验）

| 版本线 | SWIG `pcbnew` | `kicad-cli` 能力 | IPC API（`kicad-python` / `kipy`） | 对 `ai-digital-fabrication` 的影响 |
|---|---|---|---|---|
| **KiCad 9.x** | 已标记弃用（仍可用） | 支持 `sch erc`、`pcb drc --refill-zones`、Gerber/Drill/SVG/STEP/3D 渲染；**无**独立覆铜落盘命令 | 实验性，**绑定 GUI 且默认关闭**（需在 `Preferences > Plugins > Enable KiCad API` 手动开启） | 可安全用 `kicad-cli pcb drc --refill-zones` 做 DRC；覆铜落盘仍需 `pcbnew` 子进程 |
| **KiCad 10.x**（2026-03-20 发布） | 仍处于弃用过渡期 | 同上（截至 10.0.7 仍无独立 `zone-fill-save`、无 `update-pcb-from-sch`、无内置自动布线） | 稳定化，通过 `KICAD_API_SOCKET`（macOS/Linux `api.sock`，Windows `\\.\pipe\kicad-api`）通信，但**仍运行于 KiCad GUI 主线程** | CI 与无头脚本**不能**指望 KiCad 10 IPC 替代无头 `pcbnew`；必须保留 `kicad-cli --refill-zones` + 可选 `pcbnew` 覆铜 |
| **KiCad 11.0 / 10.99 nightly** | **计划彻底移除** | 持续扩展，并与无头 `api-server` 配合 | 引入真正无头模式：`kicad-cli api-server` + `KiCad(headless=True, file_path=...)`（需 `kicad-python >= 0.9.0`） | `pcbnew` 子进程将失效，需无缝切换至 `kipy` 无头通道完成覆铜与板卡修改 |

### 2.2 当前 `tools/fab_gates/kicad_gate.py` 的三处隐患

对照实码审阅 `tools/fab_gates/kicad_gate.py` 发现：

1. **DRC 未开启 `--refill-zones`**：`run_kicad_gate()` 调用 `kicad-cli pcb drc` 时未传 `--refill-zones`。一旦 `find_kicad_python()` 返回 `None`（例如 Linux/Windows 环境或未来 KiCad 11 移除 SWIG），未预填充的覆铜会导致假性断网或漏报铜皮间距错误。
2. **`find_kicad_python()` 仅硬编码 macOS 路径**：只探测 `Frameworks/Python.framework/Versions/Current/bin/python3`，未覆盖 Linux（`/usr/bin/python3` 带系统 `pcbnew`）或 Windows（KiCad 安装目录内 `bin/python.exe`）。
3. **缺少 KiCad 版本与后端能力自检**：门禁输出中未记录 `kicad_version` 与 `zone_fill_backend`（`pcbnew_swig` / `kipy_headless` / `cli_refill_only`），升级 KiCad 11 时难以快速定位退化点。

### 2.3 推荐的三层版本感知后端架构

```text
kicad_gate.py
  ├─ 1. 探测 kicad-cli --version → 解析 (major, minor, patch)
  ├─ 2. 覆铜落盘（仅当 refill_zones=True 时）：
  │     ├─ 若 major >= 11 且检测到 kipy >= 0.9.0 → 走 kipy headless IPC 通道
  │     ├─ 否则若探测到可用 SWIG pcbnew（macOS / Linux / Windows）→ 走独立子进程 ZONE_FILLER
  │     └─ 否则 → 记录 zone_fill_backend="cli_refill_only"（非致命告警，不中断 DRC）
  └─ 3. DRC 裁决：
        └─ kicad-cli pcb drc --format json --severity-all --units mm --refill-zones ...
           （确保即便步骤 2 跳过，DRC 仍在内存中以完整覆铜态运行，杜绝假 PASS/假 FAIL）
```

---

## 3. 专题二：FreeRouting 无头 CLI 与纯 Python Specctra DSN/SES 高密回环

### 3.1 许可证隔离红线（硬约束）

- **FreeRouting** 采用 **GPL-3.0** 许可证（`https://github.com/freerouting/freerouting`）。
- 依据仓库 MIT 主体原则与 `RES-0019` 适配器规范：**严禁将 FreeRouting 任何源码或二进制打包进 `tools/fab_pcb/`**；必须封装为 `tools/adapters/freerouting_cli/`（含 `adapter.json`、`SKILL.md`、`bridge.py`），仅通过外部子进程（本地 `java -jar freerouting.jar` 或官方多架构 Docker 镜像 `x64`/`ARM64`）以文件契约 `.dsn` → `.ses` 交互。
- 运行时依赖提示：新版 FreeRouting JAR 需 **Java JRE 25+**（若本机无对应 JRE，可回退到官方 Docker 镜像，或由 `bridge.py` 返回结构化 `SKIPPED_NO_RUNTIME` 与安装指引）。

### 3.2 Specctra DSN / SES 数据契约与零 GUI 纯 Python 闭环

KiCad Doxygen（`DSN::PARSER`）与开源实践表明，Specctra DSN 与 SES 均为标准 ASCII S-表达式，核心子集非常紧凑：

- **输入 `.dsn`（由 `tools/fab_pcb/dsn_export.py` 直接从 `fab_pcb` 内存模型生成）**：
  - `(pcb <name> (parser ...) (resolution um 10) (unit um) ...)`
  - `(structure (layer F.Cu (type signal)) (layer B.Cu (type signal)) (boundary (path pcb 0 x1 y1 ...)) (via "Via[0-1]_600:300_um") (rule (width 250) (clearance 200)))`
  - `(placement (component <fp_name> (place <ref> <x_um> <y_um> front <rot>)))`
  - `(library (image <fp_name> (pin <padstack> <pin_num> <px_um> <py_um>) ...) (padstack ...))`
  - `(network (net <net_name> (pins <ref>-<pin> ...)) (class kicad_default ...))`
  - `(wiring)`（可带入已预布线，实现“关键差分/电源人工锁死 + 其余交给 FreeRouting”的混合模式）
- **无头执行命令**：
  ```bash
  java -jar freerouting.jar -de board.dsn -do board.ses \
    --router.autorouter.ignore_net_classes=GND_POUR
  ```
- **输出 `.ses`（由 `tools/fab_pcb/dsn_export.py` 解析回 `Segment` / `Via`）**：
  - 坐标单位换算：依据 `(resolution um <scale>)` 将整数坐标还原为毫米（`mm`），并注意 Specctra Y 轴向上 vs KiCad Y 轴向下的符号翻转（`y_kicad = -y_dsn`）。
  - 走线解析：提取 `(routes (network_out (net <name> (wire (path <layer> <width> x1 y1 x2 y2 ...)) (via <padstack> x y))))`，逐段拆分为 `fab_pcb` 的 `Segment(x1, y1, x2, y2, width_mm, layer, net)` 与 `Via(x, y, size_mm, drill_mm, net)`。
  - **质量硬闸**：回填 `.kicad_pcb` 后强制过 `kicad_gate.py`，继续执行 `errors == 0`、`unconnected == 0`、`drill_hazards == 0` 与 `0°/45°/90°` 折角审查。

### 3.3 与 EasyEDA Pro 的协同定位

EasyEDA Pro 同样支持导出/导入 Specctra `.dsn` / `.ses` 及 KiCad 工程。因此，只要 `fab_pcb` 原生具备 `.dsn` 导出与 `.ses` 导入能力，同一套标准接口既能无缝对接开源无头 FreeRouting，也能在用户需要手工交互微调高密/阻抗控制板时直接交接给 EasyEDA Pro 或 KiCad GUI，无需为 EasyEDA Pro 维护私有协议。

---

## 4. 专题三：`fab_sch` ↔ `fab_pcb` 单源网表架构（`fab-electronics/v1`）

### 4.1 现状字段对比与漂移点

| 维度 | `tools/fab_sch/build_schematic.py` | `tools/fab_pcb/build_pcb.py` | 当前漂移风险 |
|---|---|---|---|
| 器件标识 | `ref`, `value`, `footprint` | `ref`, `type`, `value`, `lcsc`, `dnp` | 同一器件在两份 JSON 中重复填写 `ref` / `value` |
| 引脚与网络 | `left_pins[]` / `right_pins[]`（`{num, name, net}`） | `pins: {"1": "NET"}` | 改了原理图引脚网络后容易漏改 PCB 清单，导致“原理图 ERC 过、PCB DRC 过，但实际接错脚” |
| 布局信息 | `col` / `x, y`（原理图符号排布） | `x, y, rot, layer`（板卡物理坐标） | 本身属于视图专属属性，应保留在各自子块内 |
| 规则与板框 | 无 | `board`, `rules`, `zones`, `mounting_holes` | 属于 PCB 物理视图，无需污染原理图 |

### 4.2 单源契约设计：`electronics-manifest.json`（`fab-electronics/v1`）

```json
{
  "schema": "fab-electronics/v1",
  "title": "Demo Carrier Board",
  "rev": "1.0",
  "board": { "shape": "rect", "width_mm": 50, "height_mm": 40 },
  "rules": { "trace_width_mm": 0.25, "clearance_mm": 0.20, "power_width_mm": 0.50 },
  "components": [
    {
      "ref": "U1",
      "type": "xiao_esp32c6",
      "value": "XIAO_ESP32C6",
      "lcsc": "",
      "dnp": true,
      "pins": [
        { "num": "1", "name": "D0/A0", "net": "BTN_1", "side": "left" },
        { "num": "12", "name": "3V3",  "net": "3V3",   "side": "right" },
        { "num": "13", "name": "GND",  "net": "GND",   "side": "right" }
      ],
      "pcb": { "x": 15.0, "y": 20.0, "rot": 0, "layer": "F.Cu" },
      "sch": { "col": 0 }
    }
  ]
}
```

### 4.3 编译器与门禁衔接（`tools/fab_pcb/compile_electronics.py`）

1. **单源拆分生成**：读取 `electronics-manifest.json`（`fab-electronics/v1`），确定性派生：
   - `schematic-manifest.json`（自动按 `side` 分配 `left_pins` / `right_pins`，缺省时按电源/地靠右、信号靠左或奇偶引脚自动分栏）；
   - `pcb-manifest.json`（自动展平 `pins` 为 `{"1": "BTN_1", ...}` 并透传 `board`、`rules`、`pcb`、`lcsc`、`dnp`）；
   - 可选直接一键串联调用 `build_schematic.py` 与 `build_pcb.py`。
2. **网表等价门禁（`SCH-PCB-01`）**：无论项目采用单源清单还是传统的双清单，`compile_electronics.py --check-parity <sch.json> <pcb.json>` 均可离线比对两者的 `(ref, pin_num) -> net` 映射集合与位号集合，出现任何孤立位号或同名引脚网络不一致时直接返回 `FAIL` 与精确差异列表。
3. **100% 向后兼容**：既不破坏现有项目的独立 `schematic-manifest.json` / `pcb-manifest.json`，也不增加任何第三方依赖。

---

## 5. 参考来源（已核验）

- KiCad Developer Documentation — PCBNew Python Bindings Deprecation & IPC API Roadmap（2026-09-17）：`https://dev-docs.kicad.org/en/apis-and-binding/pcbnew/index.html`
- FreeRouting — KiCad IPC API Research（含 KiCad 10.0.0 发布日期、GUI 事件循环与 `KICAD_API_SOCKET` 实测）：`https://github.com/freerouting/freerouting/blob/master/docs/research/kicad_ipc_api_research.md`
- ScriptedPCB — Running KiCad Headless with Python and `kicad-cli`（2026-10-18）：`https://scriptedpcb.com/en/pcbnew/kicad-headless-python-kicad-cli/`
- `kicad-cli-extended` — Architecture & KiCad 10.0.7 CLI Gap Analysis：`https://github.com/Hybirdss/kicad-cli-extended/blob/main/docs/ARCHITECTURE.md`
- `kicad-mcp` Issue #192 — True Headless IPC via `kicad-cli api-server` in KiCad 11 / 10.99 + `kicad-python >= 0.9.0`（2026-06-23）：`https://github.com/oaslananka/kicad-mcp/issues/192`
- FreeRouting Official Repository（GPL-3.0, CLI `-de`/`-do`, Java 25 / Multi-Arch Docker）：`https://github.com/freerouting/freerouting`
- KiCad Doxygen — `DSN::PARSER` Class Reference（Specctra DSN/SES S-Expression 语法，2026-11-21）：`https://docs.kicad.org/doxygen/classDSN_1_1PARSER.html`
- `2AMLogic/kicad-tools` — Pure-Python Specctra DSN/SES & KiCad Automation Reference：`https://github.com/2AMLogic/kicad-tools`
- 内部前置调研与经验：`research/RES-0002-kicad10-cli-and-mcp.md`、`research/RES-0019-agent-toolbox-ecosystem-and-adapter-architecture.md`、`knowledge/lessons/LSN-0016-2layer-pcb-grounding-pour-and-dru-rules.md`、`knowledge/lessons/LSN-0028-declarative-2layer-pcb-compiler-architecture.md`

---

## 6. Batch 3 工程落地拆分计划（经确认后编码）

1. **Part A — 单源电子清单编译器与网表对账（`tools/fab_pcb/compile_electronics.py`）**：
   - 实现 `fab-electronics/v1` 解析器、确定性派生 `schematic-manifest.json` + `pcb-manifest.json`、以及 `SCH-PCB-01` 双向网表等价校验。
   - 配套完整单元测试（覆盖正常派生、缺省左右分栏、位号缺失/引脚网表冲突拦截）。
2. **Part B — 纯 Python Specctra DSN/SES 交换与 FreeRouting GPL-3.0 隔离适配器**：
   - 在 `tools/fab_pcb/dsn_export.py` 实现纯 stdlib `.dsn` 导出与 `.ses` 解析回填（含坐标单位换算与 Y 轴翻转），并集成至 `build_pcb.py --export-dsn / --import-ses`。
   - 新建 `tools/adapters/freerouting_cli/`（`adapter.json`、`SKILL.md`、`bridge.py`），严格子进程/Docker 隔离 GPL-3.0，支持无 JRE/Docker 环境优雅降级。
3. **Part C — `tools/fab_gates/kicad_gate.py` 三层版本感知无头升级**：
   - 为 `kicad-cli pcb drc` 补齐 `--refill-zones`；
   - 新增 KiCad 版本解析、跨平台 `pcbnew` 探测（macOS / Linux / Windows）与 KiCad 11 `kipy` 无头探针占位；
   - 在 JSON 报告中输出 `kicad_version` 与 `zone_fill_backend`，并补全单元测试。
