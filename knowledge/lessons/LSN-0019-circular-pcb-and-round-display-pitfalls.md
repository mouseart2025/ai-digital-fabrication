---
id: LSN-0019
title: 圆形屏引脚/外径冲突、高密度环形 PCB 圆弧走廊与装配态 STL 规范
type: lesson
source_experiments: []
source_projects: [evals/fab-academy-shadow/runs/pilot-01-mood-indicator, evals/fab-academy-shadow/runs/pilot-02-distance-clock]
skills: [AI-00, FA-05, FA-08, FA-11, FA-14]
applies_to_process: [mechanical-design, pcb-design, 3d-printing, system-integration, dfma]
applies_to_hardware: [xiao-round-display, xiao-esp32s3, led-ws2812b-5050, drv8833, grove-vl53l0x]
applies_to_tools: [python3, kicad9, manifold3d]
lifecycle: draft
evidence: E2
created: 2026-12-09
last_reused: 2026-12-09
supersedes: []
---

# LSN-0019｜圆形屏引脚/外径冲突、高密度环形 PCB 圆弧走廊与装配态 STL 规范

## 一句话经验

**在 Seeed Round Display 项目中，严禁释放 `D6`（它是屏幕背光 `BG_LIGHT`）且外壳沉台外径必须参数化以覆盖 `Ø39.0 vs Ø43.0 mm` 冲突；在高密度环形 PCB 上，环形电源/数据走廊必须用 KiCad 原生圆弧（`pcb_arc`）或严格 `0°/45°/90°` 折线，绝不用任意角多边形弦近似画圆；所有 3D STL 应统一在装配坐标系导出，以便下游直接做自动化干涉检查。**

## 来源与上下文

- 实战来源：Phase 0 影子评测 Wave 1 两份外部 AI 盲做试跑（`pilot-01-mood-indicator` 与 `pilot-02-distance-clock`）的深度代码审计与根因聚类（`proposal-001-wave1-clustering.md`）：
  1. **圆形屏器件卡事实冲突（`pilot-01`）**：外部 AI 下载并截面实测了 Seeed 官方 3D 外壳 STL（`Round-Display-shell-3D-Model.stl`），发现其沉台实测为 **`Ø43.0 mm`**（零售规格 `43×43 mm`），与 Wiki 文本及旧版器件卡的 `Ø39.0 mm` 冲突；同时通过官方 SW2 原理图确认 **`D6 = BG_LIGHT`**，若按旧卡片笼统提示释放 D6 作舵机 PWM 会直接导致背光失控/黑屏。
  2. **环形 PCB 任意角弦段漏检（`pilot-02`）**：在 Ø96 mm、中心带 Ø30 mm 大孔且分布 12 颗 WS2812B 的双层环形板上，外部 AI 将电源环（`r=18`）与数据走廊（`r=42.6`）用多边形折线近似，产生 **119 / 203 条非 `0°/45°/90°` 任意角走线**（`15° / 27° / 57° / 75° / 81°`），违反 [LSN-0016](LSN-0016-2layer-pcb-grounding-pour-and-dru-rules.md)。
  3. **装配坐标系与制造完备性缺口**：`pilot-01` 导出的 STL 均在各自贴床本地坐标（`Z=0`），无法直接做整机碰撞校验，且遗漏了 `.kicad_dru`、Gerber 与交互式 3D 驾驶舱；`pilot-02` 在迭代中曾因前序命令中断而误读旧 `/tmp/drc.json` 造成短暂假 PASS。

## 三条可执行工程硬规范

### 1. Seeed Round Display（SKU `104030087`）红线清单
- **引脚分配**：`D1=LCD_CS, D2=SD_CS, D3=LCD_DC, D4=SDA, D5=SCL, D6=BG_LIGHT, D7=TP_INT, D8=SCK, D9=MISO, D10=MOSI, A0/D0=BAT_READ`。USB 供电无电池项目优先拨开 KE 开关 `SW2 bit1` 释放 **`A0/D0`**，严禁拨开 `bit2` 释放 `D6`。
- **沉台参数化**：外壳生成脚本必须暴露 `--module-dia` 参数（默认按 fail-safe 或实测值设置），首件打印前用卡尺核实实物外径（`Ø39.0` vs `Ø43.0`）。
- **免胶水固定**：采用「3 处支撑凸台 + 背面窄压环 + 前面板」夹紧，彻底避开背面 TF 卡槽、JST 1.25 座与开关，严禁用胶水粘死屏幕。

### 2. 高密度环形双面板布线范式
- **分层走廊规划**：当板内既有中心避让孔又有模块化排针（如 XIAO + DRV8833 横跨 `r=23..41 mm`）时，将 LED 供电环内缩至模块焊盘内侧（如 `r=18 mm`）并引出径向短支线，将数据链放在外圈走廊（如 `r=42.6 mm`），避免整圈环线切割排针焊盘。
- **严禁任意角多边形画圆**：环形铜线必须使用 KiCad 原生 `PCB_ARC`（`(arc ...)`），直段走线严格遵守 `0°/45°/90°`（容差 `±0.5°`），由 `tools/fab_gates/kicad_gate.py` 自动拦截。
- **隔离临时 DRC 目录 + 完整制造包**：调用 `kicad-cli pcb drc` 必须输出到独立临时目录（禁止复用固定 `/tmp/drc.json`），且交付目录须齐全 `.kicad_pcb` + `.kicad_dru` + `gerber*.zip`（或 `gerber/`）。

### 3. 3D STL 统一装配坐标系导出
- 参数化脚本导出的 `design/exports/*.stl` 应统一落在**整机装配坐标系**下（如 `Z=0..H` 逐层叠放），便于 3D 交互驾驶舱零偏移加载与自动化 AABB/网格干涉门禁；打印时的翻面贴床交由切片软件（如 Bambu Studio 一键贴面）或单独的 `print_plate/` 变体完成。

### 4. 抗锯齿程序化布线、零钻孔重叠与双层蓝图视觉验收（Wave 2 实测补充）
- **根因教训（`pilot-03-smart-bin`）**：采用 0.5 mm 网格 8 方向 A* 布线且**不加拐弯惩罚（`turn_penalty = 0`）**时，`45°→0°→45°→0°` 阶梯走线与“单段 45° + 单段水平”欧氏长度完全相等，导致生成 **288 处锯齿微段**却通过了纯角度门禁；同时星形扇出过孔未查重导致 **25 处钻孔重合/孔距违规（`holes_co_located=10` + `hole_to_hole=15`）**，纵排排针却把引脚丝印按 2.0 mm 横向平铺导致 **22 处 `silk_overlap`**，且封装仅画了 `F.CrtYd` 未画 `F.SilkS` 实体外框。
- **工程对策**：
  1. 网格布线器必须把**当前朝向**纳入搜索状态并施加 `turn_penalty ≥ 0.5 mm`，后处理合并共线段并拉平小阶梯；优先对骨干电源/总线使用显式 L/Z 型折线；
  2. 所有过孔、通孔焊盘与安装孔统一做钻孔防重叠校验，`kicad_gate.py` 已将 `holes_co_located` / `hole_to_hole` 升格为硬 FAIL；
  3. 器件必须在 `F.SilkS` 绘出外框与 1 脚标记，纵排排针引脚说明必须水平排列在左/右侧，杜绝 `silk_overlap`；
  4. 交卷前必须渲染 PCB 双层蓝图做**视觉自检**，不可仅靠 `consoleErrors == 0` 放行。

## 适用与不适用条件

- 适用：所有使用 Seeed Round Display、环形灯环/环形主控板，以及多零件堆叠装配的数字制造项目。
- 不适用：无需多零件装配校验的单体雕塑件。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-09 | Wave 1 影子评测聚类（`proposal-001`） | 跨 2 个真实 Fab Academy 案例 | 已同步合入 `xiao-round-display.yaml`、`kicad_gate.py` 与 `package_gate.py` 门禁 | 首次归档 |
| 2026-12-09 | Wave 2 `pilot-03-smart-bin` 视觉复核 | 0.5 mm 网格 A* 锯齿走线 + 丝印重叠 + 钻孔重合 | 升级 `kicad_gate.py`（抗锯齿 `staircase_zigzags ≤ 8` + 钻孔碰撞硬阻断 + `F.SilkS` 外框检查）并回写 `AGENTS.md` 第 11 条 | 增补第 4 节抗锯齿与视觉验收规范 |
