# Seeed & 常用机电模块实测级数字孪生库（`catalog/seeed-cots/`）

本目录沉淀了经过官方 Wiki / Datasheet 或实物核验的 COTS（Commercial Off-The-Shelf）标准硬件结构与电气元数据（遵循 [LSN-0018](../../knowledge/lessons/LSN-0018-cots-module-dimension-and-cad-acquisition-pipeline.md) 与 [AI 自主研究硬件文档 5 步协议](RESEARCH-PROTOCOL.md)）。

- **标准化基元底座（`bases/`）**：[XIAO 全系列通用基元](bases/xiao-series-base.yaml) ｜ [Grove 5×3 机械网格基元](bases/grove-mechanical-grid.yaml) ｜ [Grove 4 类电气接口基元](bases/grove-electrical-interfaces.yaml)
- **自动入库与门禁校验**：新增任意器件 YAML 后，必须运行 `python3 scripts/validate_catalog.py` 校验来源链接、日期、证据等级（`E0–E3`）与结构字段。

**核心原则**：AI 在设计外壳、支架、安装孔、过线通道或 PCB 封装前，**必须先查阅本目录的 `.yaml` 文件**；若目标器件未收录，须先按 [RESEARCH-PROTOCOL.md](RESEARCH-PROTOCOL.md) 检索官方图纸并补录入库，严禁凭记忆估算尺寸。

## 已收录实测器件（v1.2 · 24 项，覆盖 XIAO / Grove / 屏 / 雷达 / 视觉 / 语音 / 旋钮 / 灯环 / 开关）

| 文件 | 器件名称 | 证据等级 | 关键结构约束摘要 |
|---|---|---|---|
| [xiao-esp32s3.yaml](xiao-esp32s3.yaml) | Seeed Studio XIAO ESP32-S3 | `E2` | `21.0 × 17.5 mm` · 2×7 2.54mm 排针 · USB-C 须齐平外壳开孔 |
| [xiao-esp32c3.yaml](xiao-esp32c3.yaml) | Seeed Studio XIAO ESP32C3 | `E2` | `21.0 × 17.8 mm` · 2×7 排针 · 尾部 U.FL 外置天线须留非金属粘贴面 |
| [xiao-rp2040.yaml](xiao-rp2040.yaml) | Seeed Studio XIAO RP2040 | `E2` | `21.0 × 17.8 mm` · 双核 Cortex-M0+ · 纯 3.3V IO · 适合 HID/MIDI/PIO |
| [xiao-round-display.yaml](xiao-round-display.yaml) | Round Display for XIAO (1.28" 触摸屏) | `E2` | `Ø39.0 mm` 圆形沉台 · 背面留 ≥10mm 供 XIAO/TF/JST 1.25 电池 |
| [xiao-epaper-ee04.yaml](xiao-epaper-ee04.yaml) | XIAO ePaper Display Board (EE04) | `E1` | `24/50-pin FPC` 防折 + 墨水屏防压沉台 + 3 侧按键/拨动开关对齐 |
| [grove-oled-0p96-ssd1315.yaml](grove-oled-0p96-ssd1315.yaml) | Grove - OLED Display 0.96" (SSD1315) | `E1` | `40 × 20 mm` · 有效显示区 `21.74×11.175 mm` · 玻璃防压沉台 + 背面 15mm 净空 |
| [grove-vl53l0x.yaml](grove-vl53l0x.yaml) | Grove - ToF 测距 (VL53L0X) | `E2` | `20 × 20 mm` · M2 距 20mm · **背面立式 HY2.0-4P 需留 ≥15mm 净空** |
| [grove-light-sensor.yaml](grove-light-sensor.yaml) | Grove - 环境光传感 v1.2 | `E2` | `20 × 20 mm` · M2 距 20mm · 背面立式 HY2.0-4P 需留 ≥15mm 净空 |
| [grove-vision-ai-v2.yaml](grove-vision-ai-v2.yaml) | Grove - Vision AI Module V2 | `E1` | WiseEye2 视觉 AI · CSI 排线平滑弯折 + OV5647 镜头 62°+ FOV 避让 |
| [grove-servo-es08a.yaml](grove-servo-es08a.yaml) | Seeed Grove - Servo (EMAX ES08A II) | `E2` | 本体 `23 × 11.5 × 24 mm` · 耳片 `32 mm` · 顶装开放槽避让螺柱 |
| [mmwave-24ghz-xiao.yaml](mmwave-24ghz-xiao.yaml) | 24GHz mmWave Radar for XIAO | `E2` | `18 × 22 mm` 叠插 XIAO · **免开视窗穿透非金属壳** · 前方禁金属 |
| [wio-terminal.yaml](wio-terminal.yaml) | Wio Terminal (SAMD51 + 2.4" LCD) | `E2` | `72 × 57 × 12 mm` · 背面磁吸/2×M2 + 40-Pin · 底部留 ≥16mm 供双 Grove |
| [respeaker-xvf3800-44mm.yaml](respeaker-xvf3800-44mm.yaml) | reSpeaker XVF3800 44mm 4 麦阵列 | `E1` | Ø44mm 环形 4 麦 + 24 LED + 5W 功放 · **拾音孔须与喇叭腔声学密封** |
| [max98357a-i2s-amp.yaml](max98357a-i2s-amp.yaml) | MAX98357A I2S 3W D 类功放模块 | `E2` | `19.4 × 17.8 mm` · 2×M2 孔 · 紧邻喇叭腔体布置降 EMI |
| [speaker-40mm-8ohm-2w.yaml](speaker-40mm-8ohm-2w.yaml) | Ø40mm 8Ω 2W 腔体扬声器 | `E2` | `Ø40.0 mm` 圆形沉台 · 须与麦克风腔物理隔离防回声啸叫 |
| [recamera-2002w.yaml](recamera-2002w.yaml) | reCamera 2002w (1-TOPS AI 相机) | `E2` | `40 × 40 × 36.5 mm` · 65° FOV 无遮挡 · 适合 3D 打印快装云台/支架 |
| [ec11-rotary-encoder.yaml](ec11-rotary-encoder.yaml) | ALPS EC11E 11mm 旋转编码器（带按压） | `E1` | 本体 `12.5×15×10 mm` · Ø6 轴（15/20mm 两款）· 须做矩形防转沉台 |
| [switch-tact-6x6.yaml](switch-tact-6x6.yaml) | 标准 6×6mm 4 脚轻触开关 | `E2` | `6.0 × 6.0 mm` · 脚距 `6.5×4.5 mm` · 对角取脚防 90° 转错常通 |
| [hall-sensor-ss49e-to92.yaml](hall-sensor-ss49e-to92.yaml) | SS49E 线性霍尔传感器 (TO-92) | `E2` | `4.1 × 3.0 × 1.5 mm` · 3 脚 1.27mm 间距 · 磁铁感应面留 ≤2mm 气隙 |
| [motor-1218-n20-worm.yaml](motor-1218-n20-worm.yaml) | 1218-N20 6V 236:1 蜗轮减速电机 | `E2` | 腔体留 `12.4 mm`（+0.4mm）· Ø3mm D 轴 · 0 dB 机械自锁 |
| [drv8833-2x6-module.yaml](drv8833-2x6-module.yaml) | TI DRV8833 双 H 桥驱动模块 | `E2` | `12.6 × 15.8 mm` · 2×6 排针行距 `10.16 mm` · 25kHz 静音 PWM |
| [led-ring-ws2812b-24.yaml](led-ring-ws2812b-24.yaml) | 24 灯 WS2812B 5050 环形灯板 | `E1` | `Ø65 外径 / Ø50 内径` · 环形止口定位 · 建议限亮 ≤50%（≤720mA） |
| [led-ws2812b-5050.yaml](led-ws2812b-5050.yaml) | WS2812B 5050 灯珠 | `E2` | D2 降压至 `~4.4V` + `330Ω` 阻尼 + `100µF` 去耦 |
| [connectors-2mm-jst-grove.yaml](connectors-2mm-jst-grove.yaml) | HY2.0-4P & JST-PH 2.00mm 接插件 | `E2` | 全板统一 2.00mm 针距 · 90° 竖排防粘连丝印 · 过线槽整头直穿 |

## 标准器件 YAML Schema

新增器件请包含以下 6 个核心区块：

```yaml
id: grove-example
name: "官方完整器件名"
sku: "官方 SKU 或型号"
source_url: "官方 Wiki / Datasheet URL"
verified_date: "YYYY-MM-DD"
envelope_mm:
  length: 20.0
  width: 20.0
  thickness_pcb: 1.6
  max_height_with_components: 11.0
mounting_holes:
  pitch_mm: 20.0
  diameter_mm: 2.0
  recommended_screw: "M2"
  notes: "安装孔坐标与打印公差说明"
connector_keepout:
  type: "HY2.0-4P"
  orientation: "vertical_rear"
  clearance_mm: 15.0
  notes: "拔插方向与避让净空要求"
electrical:
  voltage_v: "3.3V"
  peak_current_ma: 30
  interface: "I2C"
  recommended_trace_width_mm: 0.25
kicad_footprint:
  name: "Mimosa:HY2.0-4P-2.00mm"
  pitch_mm: 2.0
```
