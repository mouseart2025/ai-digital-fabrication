---
id: LSN-0016
title: 2 层 PCB 双面网状地覆铜、缝合过孔围栏与 .kicad_dru 引擎裁决闭环规范
type: lesson
source_experiments: []
source_projects: [projects/01-fab-genome]
skills: [FA-05, FA-08, FA-14]
applies_to_process: [pcb-design, electronics-production]
applies_to_hardware: [xiao-esp32s3, drv8833, 1218-n20, grove-servo]
applies_to_tools: [python3, kicad]
lifecycle: draft
evidence: E1
created: 2026-12-06
last_reused: 2026-12-06
supersedes: []
---

# LSN-0016｜2 层 PCB 双面网状地覆铜、缝合过孔围栏与 `.kicad_dru` 引擎裁决闭环规范

## 一句话经验

2 层板接地优化的核心不是“随便铺一块铜皮”，而是通过 **`F.Cu + B.Cu` 双面 `GND` 铺铜 + 焊盘就近/跨地颈/板边围栏缝合过孔 + 自动移除孤铜** 构造连续低阻抗回流面，并用机器可读的 **`.kicad_dru` 自定义规则文件** 把间距、载流与热焊盘约束交给 KiCad 原生 DRC 引擎裁决。

## 来源与上下文

- 权威工程依据：**IPC-2221C**（最小电气间距）、**IPC-2152**（载流与温升）、**TI SZZA009**（2 层板低 EMI 网格化接地指南）、**ADI MT-031 / MT-101**（混合信号“分区但不割地”与去耦原则）。
- 本地项目落地：`projects/01-fab-genome/electronics/pcb/constraints.yaml`（v0.9.2）、`generate_pcb.py`（自动导出双面 GND 铺铜区、板边过孔围栏、`.kicad_dru` 与 `DRC-11` 门禁）。
- 关联既有经验：[LSN-0008](LSN-0008-circular-structural-pcb-and-layout-drc.md)、[LSN-0012](LSN-0012-pcb-net-connectivity-and-milling-tolerance.md)、[LSN-0013](LSN-0013-constraints-first-silkscreen-pipeline-and-3d-single-source.md)、[RES-0014](../../research/RES-0014-ai-pcb-design-2026-landscape-and-dual-engine.md)。

## 预期与实际

- 预期：仅在 `B.Cu` 铺整面地铜 + 6 颗缝合过孔即可满足 2 层创客板接地需求。
- 实际：2 层板在底层不可避免要走若干换层信号线（如电机 PWM、限位与 I2C 跳线），会在局部把单面地铜切出“地颈”；同时圆形板边与 4 个 M3 安装孔之间易产生三角形死铜孤岛，且 `0.8 mm` 电源线在 Grove-Servo 1 A 峰值下裕量不如 `1.2 mm` 充裕。

## 可复用规则

1. **双面网状地覆铜参数（写入 `constraints.yaml` 的 `grounding:` 块）**
   - `F.Cu` 与 `B.Cu` 双面均铺 `GND` 网络铜皮（禁止无网络悬空铜皮）；
   - 铺铜间距 `clearance = 0.30 mm`（0.3–0.5 mm），最小铜宽 `0.25 mm`，距板边 $\ge 0.50\text{ mm}$；
   - 强制开启**移除孤铜/死铜**（KiCad `island_removal_mode 0`），热焊盘采用 `4 × 0.30 mm` 辐条保证手工可焊性。
2. **三类缝合过孔（Stitching Vias）布设原则**
   - **焊盘就近过孔**：每个 GND 焊盘 `≤ 5.5 mm` 内必须有至少 1 颗接地过孔；
   - **跨地颈成对过孔**：底层蓝线（`B.Cu`）穿行区两侧补打缝合过孔，用顶层地铜把被切窄的底层地重新缝合成一体；
   - **圆形板边围栏（Via Fence）与模拟保护过孔**：沿圆弧板边内缩约 `2.2 mm`（避让安装孔与接口）布置一圈接地过孔；模拟口（`J_ANA`）外围补保护地过孔，遵循 ADI MT-031 **“分区但共地、严禁割裂地平面”**；无外壳接地需求时，M3 安装孔保持 NPTH 隔离避免地环路。
3. **动力与电源线宽分级（IPC-2152）**
   - 5V 主电源与执行器驱动轨（`+5V_USB / 5V_FUSED / 5V_ACT / MOT_OUT*`）统一采用 **`1.20 mm`**（1 oz 铜温升 < 5°C），`+3V3` 采用 `0.50 mm`，普通信号 `0.25 mm`。
4. **机器可读规则（`.kicad_dru`）+ 引擎裁决闭环**
   - 生成器须从 `constraints.yaml` 同步导出 `.kicad_dru` 自定义规则文件纳入版本管理；导入 KiCad 后执行 `Fill All Zones (B)` 与原生 DRC，重点由引擎自动裁决孤铜（isolated copper fill）与饿死热焊盘（starved thermal）。

## 适用与不适用条件

- 适用：所有 2 层 FR-4 创客板、传感器+电机混合信号板与圆形异形板。
- 不适用：4 层及以上拥有独立完整内电层（GND/PWR 内层）的高速板（但 `.kicad_dru` 与跨缝回流原则依然适用）。

## 反模式

- **只铺不缝**：两层地铜彼此孤立，高频回流绕远。
- **迷信“割地”把 AGND/DGND 切成两半**：信号跨缝回流反而让 EMI 恶化。
- **不删孤铜/忘选 GND 网络**：残留悬空铜皮变成辐射天线。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-06 | Project 01 v0.9.2 双路线圆形板（`.kicad_dru` + 11/11 DRC+ERC） | — | 双面铺铜 + 过孔围栏 + 1.2mm 电源线一次通过 11/11 门禁 | — |
