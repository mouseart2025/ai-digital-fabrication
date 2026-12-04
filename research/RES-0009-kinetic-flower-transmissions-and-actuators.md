---
id: RES-0009
title: 桌面动感开花灯稳定机械传动与静音执行器选型调研
type: benchmark
url: https://media.pbclinear.com/pdfs/pbc-linear-white-papers/white-paper-demystifying-the-2-1-ratio-and-stick-slip-phenomenon.pdf
owner: PBC Linear / TI / Maker & Fab Academy Precedents
source_id: SRC-MECH-TRANSMISSION
skills: [FA-01, FA-03, FA-05]
projects: [01-fab-genome]
version_or_commit: 2026-12 工程对比调研
license: unknown
lifecycle: triaged
maturity: M3
evidence: E1
published: 2026-12-05
retrieved: 2026-12-05
last_verified: 2026-12-05
---

# 桌面动感开花灯稳定机械传动与静音执行器选型调研

## 一句话价值

用线性滑动 2:1 防卡死力学准则、开源开花灯失败复盘与 5 V 执行器数据手册，证明“单侧舵机摇臂 + 短滑套 + 多连杆”在 58 mm 矮底座内必然发生爬行卡滞与维持嗡鸣，确立 **「中心垂直齿条 + 花瓣根部扇形齿轮直驱 + `1218-N20` 蜗轮电机 + `DRV8833`」** 为机械含羞草 v0.4 的工程基准方案。

## 原始来源

- 线性滑动防卡死 2:1 准则：[PBC Linear White Paper](https://media.pbclinear.com/pdfs/pbc-linear-white-papers/white-paper-demystifying-the-2-1-ratio-and-stick-slip-phenomenon.pdf)、[igus TechTalk](https://www.igus.com/company/plain-bearings-avoid-slip-stick)、[Linear Motion Tips](https://www.linearmotiontips.com/faq-what-is-stick-slip/)
- 3D 打印齿轮与公差准则：[Loftsmith 3D-Printed Gears](https://loftsmith.com/guides/3d-printed-gears)、[Sovol Gear Guide](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)、[ZeroCore FDM Tolerances](https://zerocore.sg/blog/fdm-design-reference-tolerances-clearances-walls)
- 3 mm 桦木板激光公差：[Crafteker 3mm Plywood Tolerance](https://crafteker.com/3mm-basswood-plywood-thickness-tolerance-guide/)、[CutLaserCut Kerf](https://cutlasercut.com/drawing-resources/expert-tips/laser-kerf/)
- 开源开花灯实证：[Ever Blooming Tulip](https://www.instructables.com/Ever-Blooming-Mechanical-Tulip/)、[Blooming Marvelous Lamp](https://www.instructables.com/Blooming-Marvelous-Flower-Lamp/)、[Fab Academy 2021 Flo](http://fabacademy.org/2021/labs/waag/students/nicole-bakker/mechanical-and-machine-design/)、[Fab Academy 2025 GlowSense](https://fabacademy.org/2025/labs/kochi/students/ancy-roshan/final-project.html)、[MakerWorld Mechanical Flower](https://makerworld.com/en/models/1342993-mechanical-flower)
- 执行器与驱动芯片手册：[TI DRV8833 Datasheet](https://users.ece.utexas.edu/~valvano/Datasheets/drv8833.pdf)、[1218-N20 Worm Gearmotor Manual](https://manuals.plus/ae/3256808656674568)、[28BYJ-48 Datasheet](https://www.mouser.com/datasheet/2/758/stepd-01-data-sheet-1143075.pdf)、[TowerPro MG90S](https://towerpro.com.tw/product/mg90s-3/)、[Kpower MG90S Current](https://www.kpower.com/insight_bldc/7870.html)、[Seeed XIAO ESP32-S3 Wiki](https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/)

## 外部声明（非本地结论）

- **2:1 防卡死准则（偏心推短滑套必卡）**：滑动衬套需满足 $L_1 > 2\mu D_1$；未润滑塑料件静摩擦 $\mu_s \approx 0.25\text{–}0.45$，叠加 $2\times$ 安全系数后在 $D_1 = 20\text{ mm}$ 偏心驱动下需 $L_1 > 28\text{ mm}$，在 58 mm 矮底座内无足够行程，极易发生 Stick-Slip 爬行锁死（[PBC Linear](https://media.pbclinear.com/pdfs/pbc-linear-white-papers/white-paper-demystifying-the-2-1-ratio-and-stick-slip-phenomenon.pdf)）。
- **航模舵机不适合床头静音花灯**：MG90S 堵转电流达 `700–1,000 mA @ 4.8 V`（[Kpower](https://www.kpower.com/insight_bldc/7870.html)），超 500 mA USB 预算；带载维持姿态因 5 µs 死区持续嗡鸣，断电则无自锁垂瓣（[BlueGrays](https://bluegrays.com/en/blog/mg90s-servo-arduino)）。
- **`1218-N20` 蜗轮电机 + `DRV8833` 天然自锁且超低功耗**：`1218-N20` 6V 236:1 规格为 34 RPM 空载 / 25 RPM 负载、运行 `60 mA`、堵转仅 `120 mA`、全金属静音蜗轮自带机械自锁（[1218-N20 Manual](https://manuals.plus/ae/3256808656674568)）；`DRV8833` 支持 `2.7–10.8 V` 与 3.3 V 逻辑，拉低 `nSLEEP` 休眠电流仅 `1.6 µA`（[TI DRV8833](https://users.ece.utexas.edu/~valvano/Datasheets/drv8833.pdf)）。
- **中心垂直齿条 + 扇形齿轮直驱（零连杆销）**：每片花瓣仅 1 颗 Ø2–3 mm 钢销轴，径向啮合力 360° 对称抵消（$D_1 \approx 0$）；使用 PETG（禁用 PLA 防 $55\text{–}60\,^\circ\text{C}$ 蠕变）、模数 $m = 1.5\text{ mm}$、单侧齿隙 `0.10–0.15 mm`、平躺 XY 打印（[Loftsmith](https://loftsmith.com/guides/3d-printed-gears)、[Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)）。
- **3 mm 桦木板禁止直切齿轮**：EN315 标称 3 mm 胶合板实测厚度在 `2.6–3.3 mm` 波动且激光碳化边摩擦大（[Crafteker](https://crafteker.com/3mm-basswood-plywood-thickness-tolerance-guide/)），须通过统一 PETG 扇形齿座夹持桦木叶。

## 本地观察与实物证据

未完成实物装机（`E1` 公开工程依据）；已直接转化为 Project 01 v0.4 的 3D STL、2D 激光卡槽、0 短路 2 层 PCB（`DRV8833` + 双限位）与生物缓动固件代码。

## 维护与质量信号

2026-12-05 检查：全部数据手册与开源案例链接均已实测打开并核对原始数值；`1218-N20` 在 5 V USB 下的实际降额转速与底座内实测分贝值列为 Gate 2 现场台架验证项。

## 限制、安全与许可风险

- `TMC2208/2209` 成品模块常要求 `VM ≥ 5.5 V`，在 5 V USB 上有欠压锁死风险，故选用 `DRV8833`（最低 `2.7 V`）。
- 齿条必须通过底部/顶部双限位开关（`LIM_OPEN` / `LIM_CLOSED`）或电流/超时双重保护停机，避免软硬件失控顶死齿条末端。

## 本地判断

- 能力成熟度：M3（成熟机械传动范式 + 数据手册实证）
- 证据强度：E1（待 Gate 2 实物台架升级至 E2）
- 是否值得复现：立即作为 Project 01 v0.4 机械与电路基准实施。

## 关联

- 技能卡：FA-01、FA-03、FA-05
- 项目：[Project 01 机械含羞草交互指南](../projects/01-fab-genome/guide/index.html)

## 下一步

完成 Project 01 v0.4 全栈重构（3D STL、激光 SVG、2 层 PCB、DRV8833 固件与 3D 交互指南），并在实物阶段补测 `1218-N20` 5 V 实测转速、噪声与 30 分钟温升。
