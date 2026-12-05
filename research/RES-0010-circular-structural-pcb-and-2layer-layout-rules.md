---
id: RES-0010
title: 圆形结构化 PCB、2 层板布线规范与混合信号 DFM 准则调研
type: guide
url: https://jlcpcb.com/blog/choosing-the-right-pcb-shape
lifecycle: distilled
evidence: E1
last_verified: 2026-12-05
---

# RES-0010｜圆形结构化 PCB、2 层板布线规范与混合信号 DFM 准则调研

## 核心问题

在圆柱形/陶钵类桌面硬件项目中：
1. 如何用 **圆形 FR-4 结构板** 替代矩形/T 型板，使 PCB 本身成为底座受力隔板并实现 USB-C 贴壳直插？
2. 2 层混合信号板（MCU + 电机 H 桥 `DRV8833` + I2C/模拟传感器 + WS2812B）必须遵守哪些**封装净距、45° 走线、底层完整地平面与丝印 DFM 规范**？

## 外部声明与权威依据

1. **圆形/异形板 CNC 成型与板边净距**（[JLCPCB — Choosing the Right PCB Shape](https://jlcpcb.com/blog/choosing-the-right-pcb-shape)）：
   - 圆形及异形轮廓必须采用 **CNC 铣边（Routing）** 而非 V-Cut；常规 CNC 公差 `±0.2 mm`（高精度 `±0.1 mm`）。
   - 铜皮/走线/焊盘距铣边轮廓最小净距 `≥ 0.2 mm`（推荐工程安全值 `≥ 0.8–1.0 mm` 防铣边露铜）。
2. **机械定位孔、封装禁布区（Courtyard）与 2 层板 DFM**（[JLCPCB — PCB Layout Process Guide 2026](https://jlcpcb.com/blog/pcb-layout-process-guide-2026-mastering-pcb-design)、[JLCPCB — Beginners Guide](https://jlcpcb.com/blog/pcb-board-design-beginners-guide)）：
   - **M3 安装孔**：`3.2 mm` 钻孔 + `6.5 mm` 焊盘/螺丝头禁布区，严禁任何器件或走线侵入安装孔净距。
   - **安全线宽/间距**：JLCPCB 2 层板极限 `4–5 mil`，常规工程推荐信号线 `≥ 8 mil (0.20–0.25 mm)`、动力/电机线 `≥ 0.6–1.2 mm`（1 oz 铜厚）；过孔推荐 `0.30 mm` 钻孔 / `0.60 mm` 焊盘。
   - **器件 Courtyard 零重叠**：遵循 IPC-7351B Level B，相邻器件本体/焊盘与测试点间须保留焊接与插拔净距（接插件正面/侧面留插拔空间，电解电容周边留 `≥ 1.0 mm` 净距）；丝印距焊盘 `≥ 0.15 mm`，严禁丝印压焊盘或器件互叠。
3. **45° 走线与 2 层板完整底层地平面（GND Pour）**（[ALLPCB — Double-Layer Trace Routing](https://www.allpcb.com/allelectrohub/the-art-of-trace-routing-on-double-layer-pcbs-minimizing-emi)、[Altium — 2-Layer Ground Planes](https://resources.altium.com/p/understanding-ground-planes-your-two-layer-pcb)）：
   - **严禁 90° 直角走线**：所有拐角统一采用 **45° 倒角（或圆弧）**，降低阻抗突变、EMI 辐射与蚀刻酸陷阱风险。
   - **底层整面铺地（Solid B.Cu GND Plane）**：2 层板应尽量在顶层（`F.Cu`）完成主布线，底层（`B.Cu`）保留整面连续地铜并仅做极短局部跳线，为顶层信号提供最短低感回流路径，显著压低开关噪声与地弹。
   - **强弱电分区与 3W 间距**：模拟/I2C 信号与高频 PWM/电机动力线间距 `≥ 3×` 线宽，不跨地平面割裂区走线。
4. **TI DRV8833 电机驱动布局要点**（[TI DRV8833 Datasheet §10](https://www.ti.com/lit/gpn/DRV8833)）：
   - `VM` 储能/去耦电容（如 `C1`）必须紧贴 `DRV8833` 电源脚并用宽铜线就近回流至 `GND` 地平面，同时借助大面积铜箔辅助散热。
5. **ESP32-S3 模组与外插接口布局**（[Espressif ESP32-S3 Hardware Design Guidelines](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html)）：
   - 模组尽量贴近板边布置，天线/射频侧远离大电流回路与金属遮挡，USB-C 口齐平板边与外壳真实开孔对齐。

## 转化为本仓库工程规则

- 圆柱形外壳项目优先采用 **圆形 FR-4 结构板**（如 `Ø78 mm`），与壳体底-中盘锁紧螺栓共享同一组 `45°/135°/225°/315°` M3 通孔，使 1.6 mm FR-4 成为整机高刚度结构隔膜，同时在后侧切平弦边让 USB-C 零空隙贴壳。
- Python PCB 生成器必须在 DRC 断言中新增 **四重几何硬检查**：(1) 器件 Courtyard 零重叠；(2) 器件/测试点与 M3 安装孔禁布区零重叠；(3) 走线与非同网络焊盘零碰撞；(4) 全板 45° 倒角走线 + 底层完整 GND 铺铜。
