# 机械含羞草（Mechanical Mimosa）v0.9.5 实物制造与现场记录指导说明书

> **适用版本**：v0.9.5（KiCad 9.0.6 实测 0 错误 Gerber + 真实 STL 网格 0 碰撞 + 双路线 1:1 BOM + 真 VL53L0X 固件）  
> **配合使用**：[3D 交互驾驶舱](../guide/index.html) ｜ [路线 B BOM](../electronics/pcb/bom.csv) ｜ [路线 A BOM](../electronics/pcb/bom-route-a.csv)

本说明书面向 **EVT 第一轮实物制造**，按 6 个物理阶段推进。每个阶段均附带 **「📸 必拍照片 / 截图清单」** 与 **「🛑 止损红线」**——请将拍摄素材按统一编号存入 `projects/01-fab-genome/log/photos/`（或直接发给 AI 复盘），任何装配卡滞、公差偏差或电路异常都能通过照片快速定位并反哺迭代。

---

## 阶段 0｜选定制造路线与物料齐套核对

开工前先拍板本次首台样机的组合（花冠方案 A/B 后期可 30 秒拔销互换，动力路线 A/B 决定 PCB 与中盘版本）：

| 决策项 | 推荐首台选型 | 关键文件 |
|---|---|---|
| **动力路线 B（默认静音自锁）** | 1218-N20 蜗轮 + DRV8833 + 双限位 | `mimosa-base-gerbers.zip` + `bom.csv` + `mimosa-mid-deck.stl` + `mimosa-motor-clamp.stl` + `mimosa-drive-pinion.stl` |
| **动力路线 A（全 Seeed 极简）** | Seeed Grove-Servo（SKU 316010005） | `mimosa-base-servo-gerbers.zip` + `bom-route-a.csv` + `mimosa-mid-deck-servo.stl` + `mimosa-drive-pinion-servo.stl` |
| **花冠造型（任选或双打）** | 方案 A（8 片桦木宣纸叶）或 方案 B（6 片一体莲瓣） | 方案 A：`birch-mimosa-01-laser.svg` + `birch-gear-sector-hub.stl` + `mimosa-hinge-collar.stl`；方案 B：`origami-lotus-02-petal.stl` + `mimosa-hinge-collar-6x.stl` |

### 📸 阶段 0 必拍记录
- `P0-01-parts-flatlay.jpg`：全部电子件、五金件（8×M3 热熔螺母、M3/M2 螺栓、Ø2 钢销、2mm 茶色亚克力）摊平全家福，重点拍清接插件针距确认为 **2.00 mm（HY2.0 / JST-PH）**。
- `P0-02-birch-caliper.jpg`：游标卡尺实测 3 mm 桦木板实际厚度的读数特写（方案 A 必拍）。

---

## 阶段 1｜3D 打印与激光切割（数字制造加工）

### 1.1 3D 打印工艺规范
- **耗材要求**：结构承力件与全部齿轮/齿条/中盘/顶环必须用 **PETG**（防止 55°C 蠕变与齿根脆断）；上下陶钵外罩可用哑光陶灰 PLA 或 PETG。
- **摆放铁律**：
  - `mimosa-drive-pinion(-servo).stl`、`birch-gear-sector-hub.stl`、`origami-lotus-02-petal.stl` **必须平躺 XY 打印**（层高 `0.12–0.16 mm`），确保齿形受力沿连续丝路方向。
  - `mimosa-base-upper.stl` 平底朝下 **0 支撑打印**；`mimosa-mid-deck(-servo).stl` 4 墙加强，0 悬空设计无需支撑。
  - `mimosa-pushrod-hub.stl`（12 齿空心齿条）竖直打印，层高 `0.16 mm` / 4 墙。

### 1.2 激光切割规范（方案 A）
- 导入 `design/birch-mimosa-01-laser.svg`（1:1 mm，幅面 195×192 mm）。
- **先切底部试片梳**（2.75–3.15 mm 槽宽），实测榫头插入 PETG 齿座 U 型槽的手感后再切 8 片叶片；最后切割 `20 × 11 mm` 的 **2.0 mm 茶色亚克力视窗**。

### 📸 阶段 1 必拍记录
- `P1-01-slicer-layout.png`：切片软件摆放截图（清晰看到齿轮平躺、上罩平底 0 支撑、层高与耗材参数）。
- `P1-02-stl-knolling.jpg`：全部打印件去裙边后按 4 类平铺俯拍，重点拍清中盘 45° 锥根立柱与齿条内孔双键槽。
- `P1-03-gear-mesh-handtest.jpg`：手持小齿轮与空心齿条咬合特写（检验 `m=1.5 mm` 顺滑度，无卡齿）。
- `P1-04-laser-kerf-test.jpg`：桦木试片梳卡入齿座实测特写（方案 A）。

> 🛑 **止损红线**：若空心齿条套入中盘中心白柱导轨时明显紧涩，切勿硬砸——拍照记录发回，微调 XY 孔位补偿（+0.10 mm）或轻砂纸修整导轨毛刺。

---

## 阶段 2｜PCB 打样、到货核验与焊接

### 2.1 下单打样参数（嘉立创 / PCBWay）
- 直接上传 `electronics/pcb/gerbers/mimosa-base-gerbers.zip`（路线 B）或 `mimosa-base-servo-gerbers.zip`（路线 A）。
- 工艺参数：**2 层 FR-4、板厚 1.6 mm、1 oz 铜厚、沉金或有铅/无铅喷锡、哑黑或绿油阻焊、白色丝印**。

### 2.2 焊前检查与焊接顺序
1. **先焊低矮贴片**：`R1 / R2`（4.7 kΩ）、`R4`（330 Ω）、`F1`（500 mA / 1.0 A PPTC）、`D1`（SS14，**阴极白杠 K 朝上**）、`D2`（1N4148W，**阴极白杠 K 朝上**）。
2. **再焊插件与母座**：2×7 母座（插装 XIAO ESP32-S3，USB-C 齐平后弦 `Y=78 mm`）、2×6 母座（路线 B DRV8833）、2.00 mm HY2.0 / JST-PH 插座。
3. **最后焊电解电容**：`C1`（470 µF）、`C3`（100 µF），**长脚正极严格对准丝印 `+`**。
4. **焊后断电万用表通断档必测**：测量 `5V_ACT`、`5V_LED`、`+3V3` 对 `GND` 均无蜂鸣短路。

### 📸 阶段 2 必拍记录
- `P2-01-jlc-gerber-preview.png`：板厂下单页面的 Gerber 3D/2D 预览截图（确认双面覆铜、过孔围栏与 USB-C 后弦平切无误）。
- `P2-02-pcb-bare-bothsides.jpg`：裸板到货正反面微距实拍（核对丝印清晰度、无压焊盘、4×M3 孔位）。
- `P2-03-pcb-soldered-top.jpg`：焊接完成正面特写（清晰拍到 `D1/D2` 阴极杠、`C1/C3` 极性 `+` 与 XIAO 方向）。
- `P2-04-multimeter-continuity.jpg`：万用表测量三轨对地阻值/通断无短路的读数照片。

---

## 阶段 3｜热熔螺母压入与机械干装配（不上电）

严格按驾驶舱 **12 步装配顺序**（特别注意：**先套空心齿条，再装顶部灯珠**）：

1. 电烙铁设 210–230°C，将 **8 颗 M3×4 mm 黄铜热熔螺母**垂直压入轮辐中盘（下层 `R=34 mm` ×4 锁 PCB、上立柱顶 `R=27.0 mm` ×4 锁顶环）。
2. 将 PCB 落入下层电子碗 360° 托台，确认 USB-C 口与后壳开槽齐平；自碗底拧入 4×M3×20 mm 螺栓夹紧中盘。
3. 装入执行器（路线 B：1218-N20 + PETG 顶压板 + 2×M2 螺钉 + D 扁孔小齿轮；路线 A：Grove-Servo 底部耳插入 U 型槽 + 顶部 1×M2 螺钉 + 花键小齿轮）。
4. 装入前端双传感（含哑黑遮光环）与左侧双微动限位（路线 B，3P 线沿立柱背侧 `Z=-5.2 mm` 引出）。
5. **先套入 12 齿空心垂直齿条**（对准前后双导轨，下段咬合小齿轮），手拨测试全行程顺滑无刮擦。
6. 齿条就位后，再穿过中心白管安装顶部 WS2812B 灯珠。

### 📸 阶段 3 必拍记录
- `P3-01-heatset-inserts.jpg`：8 颗黄铜热熔螺母压入中盘后的俯拍（检查是否垂直、无溢料堵孔）。
- `P3-02-usbc-alignment.jpg`：下碗 + PCB + 中盘三明治锁紧后，后侧 USB-C 插头插入实测特写。
- `P3-03-drive-and-rack.jpg`：执行器、小齿轮与空心齿条啮合区特写（检查顶压板/舵机塔与齿条、立柱净距）。
- `P3-04-wiring-channels.jpg`：线束穿过轮辐 4 大开放扇区与限位背侧出线特写。

---

## 阶段 4｜限流通电首测与固件烧录（G5 安全红线）

> 🛑 **首次通电绝对红线**：**先不插电机/舵机**，使用可调直流电源设定 **`5.0 V / 150 mA` 限流**（或带电流表的 USB 口）上电，防止错焊烧毁 XIAO ESP32-S3。

1. **空载电压核验**：万用表测测试点：`TP_5V = 4.7–5.0 V`、`5V_LED ≈ 4.4 V`、`TP_3V3 = 3.30 V ± 0.05 V`。
2. **烧录固件**：用 VS Code + PlatformIO 打开 `projects/01-fab-genome/firmware/`，按实际硬件选对应环境一键烧录：
   - 路线 B + 方案 A：`birch_mimosa_route_b`
   - 路线 A + 方案 A：`birch_mimosa_route_a`
   - 路线 B + 方案 B：`origami_lotus_route_b`
   - 路线 A + 方案 B：`origami_lotus_route_a`
3. **串口自检（115200 bps）**：确认开机 JSON 输出 `"tof_ok":true`，手掌在 80–600 mm 移动时 `dist_mm` 连续平滑变化，触发 `< 200 mm` 害羞急收与 `200–450 mm` 暖光先行舒展。
4. **接入执行器与限位测试**：接入电机/舵机，验证运动方向、双限位精准停机（路线 B）或到位 `detach()` 断脉静音（路线 A）。

### 📸 阶段 4 必拍记录
- `P4-01-poweron-current.jpg`：5.0 V 限流电源上电瞬间的电压/电流读数照片（空载应 `< 80 mA`）。
- `P4-02-serial-monitor.png`：PlatformIO 串口监视器截图（显示 `"tof_ok":true` 与手掌距离触发四态切换 JSON）。
- `P4-03-led-warm-glow.jpg`：中心 WS2812B 2200K–3000K 暖光点亮特写。

---

## 阶段 5｜整机合体、30 分钟静音拷机与问题反馈归档

1. 在上罩前 28° 沉台嵌装 **2.0 mm 茶色亚克力视窗**（距 ToF 芯片 ≤ 1.5 mm），套合下碗 1.5 mm 赤道止口。
2. 扣上 8 叉 / 6 叉花冠顶环，在 67.5°/112.5°/247.5°/292.5° 拧入 4×M3×10 mm 螺栓同步压紧上罩。
3. 装入花瓣齿座与 Ø2×14 mm 钢销，插装桦木宣纸叶并锁紧 M2 螺栓（或直接装 3+3 一体莲瓣）。
4. **隔着茶色视窗复测 ToF 零串扰**：确认空旷环境下无近距误触发；连续运行 **30 分钟**验证静止 **0 dB 静音**、不垂瓣、无 ESP32 欠压复位。

### 📸 阶段 5 必拍记录（最终交付证据）
- `P5-01-hero-closed.jpg` 与 `P5-02-hero-blooming.jpg`：整机合拢（害羞态）与全舒展（3000K 暖光态）正侧面实拍。
- `P5-03-window-closeup.jpg`：前侧茶色亚克力视窗与 ToF 芯片齐平度特写。
- `P5-04-action-clip.mp4`（15–30 秒短视频）：手掌逼近急收 → 温和停留 0.3s 暖光先行舒展 → 静止 0 dB 静音演示。

### 📝 遇到问题时的标准反馈模板（直接发给 AI 即可闭环迭代）
```text
【阶段与版本】v0.9.5 · 阶段 X · 路线 A/B · 方案 A/B
【现象描述】例如：中盘立柱热熔螺母孔偏紧 / ToF 隔亚克力读数偏小 30mm / 某步干涉
【实测数据】卡尺实测值 / 万用表电压电流 / 串口日志片段
【附件照片】P?-??-xxx.jpg（附箭头标出具体位置）
```
