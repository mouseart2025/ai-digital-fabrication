---
id: LSN-0008
title: 圆形结构化 PCB 与布局硬门禁：Courtyard 零重叠、45° 走线与底层完整地平面
type: lesson
source_experiments: []
source_projects: [01-fab-genome]
skills: [FA-05, FA-01, AI-02, AI-04]
applies_to_process: [pcb-design, mechanical-design, assembly]
applies_to_hardware: [xiao-esp32s3, drv8833]
applies_to_tools: [python3, kicad]
lifecycle: draft
evidence: E2
created: 2026-12-05
last_reused: 2026-12-05
supersedes: []
---

# LSN-0008｜圆形结构化 PCB 与布局硬门禁：Courtyard 零重叠、45° 走线与底层完整地平面

## 一句话经验

用脚本生成 2 层 PCB 时，仅做“0 同层短路、0 悬空焊盘”远远不够——必须把**圆形/贴壳结构外形、器件 Courtyard 零重叠、安装孔禁布区检查、45° 倒角走线、功能分区与底层完整 GND 铺铜**全部写入自动化 DRC 硬断言，才能产出美观、可焊、可直接参与整机承重的工程级电路板。

## 来源与上下文

- 来源项目：[Project 01 机械含羞草](../../projects/01-fab-genome/guide/index.html)（v0.5.2 → v0.6.0 PCB 视觉审查与结构化重构，2026-12-05）
- 理论依据：[RES-0010 圆形结构化 PCB 与 2 层板布线 DFM 准则](../../research/RES-0010-circular-structural-pcb-and-2layer-layout-rules.md)
- 核心生成器：[generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py)

## 预期与实际

- 预期：把矩形板加一个后舌段变成 T 型板，通过“0 同层交叉”DRC 即算合格。
- 实际：人眼审查渲染图立即发现 4 类严重布局与美观缺陷：
  1. **外形割裂浪费空间**：T 型板在圆形陶碗内部浪费四周弧形空间，无法与外壳统一承重。
  2. **器件与安装孔重叠**：`C3`（100 µF 电解电容）压住了 `J_LIM`、`J_LED` 焊盘和 `MH4` 安装孔；`C1` 压住了 `MH2`；`D1`/`TP_5V`/`TP_IN1`/`TP_SDA` 紧贴相邻器件丝印与本体。
  3. **走线不规范**：全板充斥 90° 直角折线、缺少底层完整 GND 铺铜（靠细蓝线绕圈回流），且 `LED_DIN` 在板中连续打 3 颗过孔跨线。
  4. **接口分区不合理**：`J_LIM` 放在最右侧，而限位开关立柱在最左侧，导致板外线束横穿整块板子。
- 结果类型：数字 DRC 硬断言与 3D 装配空间闭环验证（实板打样待门禁 2）。

## 原始证据

- 重构后 2 层圆形结构板：[generate_pcb.py](../../projects/01-fab-genome/generators/generate_pcb.py) → [mimosa-base.kicad_pcb](../../projects/01-fab-genome/electronics/pcb/mimosa-base.kicad_pcb) + [mimosa-base-render.svg](../../projects/01-fab-genome/electronics/pcb/mimosa-base-render.svg)
- 自动化 DRC 硬检查项：`0 same-layer shorts`、`0 floating pads`、`0 component/mounting-hole courtyard overlaps`、`0 right-angle (90°) trace bends`、`100% inside circular Ø78mm outline with >=1.0mm edge clearance`。

## 根因与替代解释

- **根因**：旧版 `verify_board_drc()` 只验证了拓扑连通性与线段相交，完全缺失**物理封装包围盒（Courtyard）碰撞检测**、**M3 螺帽禁布区检测**与**走线角度/分区美学约束**。

## 修复与复测

1. **圆形 FR-4 结构化板框（`Ø78 mm`, `R = 39.0 mm`）**：紧贴底碗内壁，后侧 `Y = 38.0 mm` 切平弦边让 `U1` XIAO USB-C 零空隙齐平外壳开口；4 颗 M3 通孔与底碗/轮辐中盘锁紧螺栓共轴（`45°/135°/225°/315°`, `R = 34.0 mm`），使 `1.6 mm` FR-4 直接成为整机底部高刚度承重隔膜。
2. **四象限就近分区**：前侧（`+Y`）放双 Grove 传感（`J_I2C`/`J_ANA` + `R1`/`R2`）；左侧（`-X`）放 `J_LIM` 直对左侧限位立柱；右侧（`+X`）集中放强电动力链（`F1 → D1 → C1 → U2 DRV8833 → J_MOTOR`）；中右紧邻圆心放 `D2 → C3 → R4 → J_LED` 直通中心空心灯柱。
3. **工程级布线规范**：全部走线采用 **45° 倒角**（脚本强制断言禁止 90° 直角）；底层（`B.Cu`）采用整面 **Solid GND Plane 铺铜**（KiCad `zone` + 渲染层可视化），所有 GND 焊盘就近接底层地平面，大幅减少绕线与过孔。
4. **硬编码 Courtyard 与净距 DRC**：对任意两器件、测试点及 4 颗 M3 螺帽禁布区（`Ø7.0 mm`）执行 `margin ≥ 0.8 mm` 零重叠硬断言。

## 可复用规则

1. **圆柱壳体优先用圆形结构 PCB**：与壳体锁紧螺栓共轴，一举解决抗弯支撑、空间利用率与 USB-C 贴壳直插。
2. **板外接口按 3D 物理方位就近落位**：左限位接左侧 `J_LIM`、右电机接右侧 `J_MOTOR`、前传感接前侧 `J_I2C/J_ANA`、中心灯柱接圆心旁 `J_LED`，消除壳内长线交叉。
3. **PCB 生成器必带 5 项硬 DRC 断言**：0 同层短路、0 悬空焊盘、0 器件/安装孔 Courtyard 重叠、0 90° 直角走线、全铜皮距板边 `≥ 0.8 mm`。
4. **2 层板默认底层整面 GND 铺铜**：减少细长地线回流环路，提升混合信号抗干扰能力与视觉整洁度。

## 适用与不适用条件

- 适用：所有圆柱/回转体外壳的桌面硬件、传感器载板与 2 层混合信号原型板。
- 不适用：强迫使用矩形导轨槽或标准 HAT/Shield 外形的板卡。

## 反模式

- **只查“0 短路”不查 Courtyard**：线段不交叉但电解电容压在插座和 M3 螺丝孔上，实物根本焊不上去。
- **细线绕圈当 GND**：2 层板不铺底层地铜而用一根细线绕板边一周，既难看又增加电机开关地弹噪声。

## 资产更新

- 前沿调研：[RES-0010](../../research/RES-0010-circular-structural-pcb-and-2layer-layout-rules.md)
- 技能卡：[FA-05 电路与 EDA](../../skills/nodes/FA-05-electronics-design.md)
- 协作契约：[AGENTS.md](../../AGENTS.md)

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-05 | 01-fab-genome (v0.6.0) | 首次沉淀 | `Ø78mm` 圆形结构板 5 项 DRC 全通过，布局整洁无重叠 | — |

## 失效与替代

暂无失效记录。
