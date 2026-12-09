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
last_reused: 2026-12-09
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
| 2026-12-09 | Wave 3 盲测（`pilot-05` / `pilot-06`）KiCad 9.0.6 `ZONE_FILLER` 崩溃复盘 | 内存中新建 `pcbnew.BOARD()` 直接铺铜 | 触发 `EXC_BAD_ACCESS (SIGSEGV)` 空指针崩溃；改为 `SaveBoard` → `LoadBoard` 后铺铜即稳定通过 | 增补第 5.4 节 `ZONE_FILLER` 存盘重载避坑规则 |


## 5. KiCad 9.0.6 真引擎实测闭环记录（v0.9.3）

在接入本机 `kicad-cli 9.0.6` 与内置 `pcbnew.ZONE_FILLER` 后，真引擎在首轮校验中直接暴露了自研 Python DRC 脚本遗漏的 **5 类真实物理与格式缺陷**，全部已完成闭环清零：

1. **底层走线穿通 PTH 插件焊盘短路（`shorting_items` + `solder_mask_bridge`）**：自研脚本仅检查同层「走线 vs 走线」交叉，未检查 `B.Cu` 走线穿过异网通孔焊盘（如 `MOT_IN1`/`SERVO_PWM` 在 `x=42.0` 穿过 `C3.2`/`J_LED.3` 的 GND 焊盘、`MOT_SLEEP` 穿过 `U2.4–6`、`LIM_CLOSED/OPEN` 斜穿 `U1` 左侧焊盘）。通过移出安全走廊与从 `U1` 引脚中缝（`y=65.98 / 68.52`，两侧净距 `0.295 mm > 0.20 mm`）穿出彻底清零。
2. **自定义规则 `.kicad_dru` 强制拦截隐性线宽不足（`track_width`）**：`+3V3` 分支残留的 `0.35 / 0.40 mm` 及 `5V_ACT → D2` 的 `0.60 mm` 被 `.kicad_dru` 自动拦截，已统一提升至 `0.50 mm` 与 `1.20 mm`。
3. **测试点跨层悬空与 `NC` 共网陷阱（`unconnected_items`）**：`F.Cu` 贴片测试点（`TP_IN1`/`TP_PWM`）落在 `B.Cu` 走线上未打换层过孔；多个空脚共用 `"NC"` 网名被 KiCad 误判为待连网络（空脚在 `.kicad_pcb` 中必须留空网 `net 0`）。
4. **KiCad 9 CLI 铺铜工作流与 `ZONE_FILLER` 空指针避坑**：KiCad 9.0.6 的 `kicad-cli pcb drc` 不支持 `--refill-zones` 参数，需在管线中先调用 `KiCad.app` 内置 Python 执行 `pcbnew.ZONE_FILLER(board).Fill(board.Zones())`，再运行 `kicad-cli pcb drc` 与 `kicad-cli pcb export gerbers/drill`。**特别注意（Wave 3 实测避坑）**：在 KiCad 9.0.6 Python API 中，**严禁对内存中新建的 `pcbnew.BOARD()` 直接调用 `pcbnew.ZONE_FILLER(board).Fill(...)`**——此时内部 `DRC_ENGINE` 尚未通过磁盘加载初始化，多线程铺铜执行到 `knockoutThermalReliefs` → `DRC_ENGINE::EvalRules` 会触发 `EXC_BAD_ACCESS (SIGSEGV)`（`0x98` 空指针解引用）直接崩掉 Python 进程。标准写法是先 `pcbnew.SaveBoard(path, board)` 落盘，再 `board = pcbnew.LoadBoard(path)` 重载后执行 `ZONE_FILLER(board).Fill(board.Zones())` 并保存（或生成器只写入 `(zone ...)` 节点，统一交给 `tools/fab_gates/kicad_gate.py` 在磁盘文件上安全铺铜）。
5. **实测最终结果**：路线 B（`mimosa-base.kicad_pcb`）与路线 A（`mimosa-base-servo.kicad_pcb`）均达到 **KiCad 9.0.6 `errors=0, unconnected=0, via_dangling=0`**，双面 `F.Cu + B.Cu` 铜皮真填充通过，并自动输出可直接发嘉立创/板厂的 10 文件 Gerber + Excellon 钻孔 ZIP 包。

## 6. 交付级 PCB 布线蓝图标准（v0.9.12 强制门禁）

早期自绘 SVG 布线图存在 5 类非交付缺陷：**假斜线铺铜背景（非真铺铜避让）、静态网络文字堆叠互压、非 45° 歪斜短线段（如 `MOT_OUT1/2`、`+3V3`、`I2C_SDA`）、测试点天线残桩（`LED_DIN` → `TP_LED`）以及 SMD 焊盘错画成圆点**。从 v0.9.12 起固化以下交付标准：

1. **真引擎原生出图取代手绘假覆铜**：在 `run_kicad_cli_gate.py` 中紧随 `pcbnew.ZONE_FILLER` 与 0 错误 DRC 之后，直接调用 `kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet --drill-shape-opt 2` 分别输出 **`TOP LAYER (F.Cu + F.SilkS + Edge.Cuts)`** 与 **`BOTTOM LAYER (B.Cu + Edge.Cuts)`** 并排双面铜箔蓝图，确保真实覆铜退让间距（0.30 mm）、真实 4 辐条热焊盘与真实圆角矩形 SMD 焊盘 1:1 可见，且顶层铺铜不遮挡底层走线。
2. **标准工程图框与制造信息块**：交付蓝图必须包含板名/版本号、层叠与线宽规范（`2L FR-4 1.6mm 1oz`）、颜色图例、`10.0 mm` 比例尺、实时统计钻孔表（按孔径分类与总孔数）以及 `KiCad 9.0.6 DRC: 0 ERR · 0 OPEN` 签核章。
3. **严格 `0° / 45° / 90°` 线段角度量化门禁（`Gate 5`）**：在 `generate_pcb.py` 的 `DRC-5` 中对全部铜箔线段强制校验 `min(θ mod 45°, 45° - θ mod 45°) ≤ 1.5°`，从源头拦截任意歪斜线段；同时测试点必须 inline 落在主干走线上，禁止拉出悬空 T 型残桩。
4. **驾驶舱双视图协同（零文字碰撞）**：`2 层铜箔布线图` 标签默认展示 **KiCad 9.0.6 原生双面覆铜蓝图**；交互式网络核验模式严禁在整板视图上堆叠静态网络标签（仅在悬停 `<title>` 或点选单条网络时显示高亮胶囊标签），并真实区分圆角矩形 SMD 焊盘与带 4 辐条热焊盘标记的 GND 通孔焊盘。

