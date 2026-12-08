# Seeed & 常用机电模块实测级数字孪生库（`catalog/seeed-cots/`）

本目录沉淀了经过官方 Wiki / Datasheet 或实物核验的 COTS（Commercial Off-The-Shelf）标准硬件结构与电气元数据（遵循 [LSN-0018](../../knowledge/lessons/LSN-0018-cots-module-dimension-and-cad-acquisition-pipeline.md) 与 [AI 自主研究硬件文档 5 步协议](RESEARCH-PROTOCOL.md)）。

- **标准化基元底座（`bases/`）**：[XIAO 全系列通用基元](bases/xiao-series-base.yaml) ｜ [Grove 5×3 机械网格基元](bases/grove-mechanical-grid.yaml) ｜ [Grove 4 类电气接口基元](bases/grove-electrical-interfaces.yaml)
- **自动入库与门禁校验**：新增任意器件 YAML 后，必须运行 `python3 scripts/validate_catalog.py` 校验来源链接、日期、证据等级（`E0–E3`）与结构字段。

**核心原则**：AI 在设计外壳、支架、安装孔、过线通道或 PCB 封装前，**必须先查阅本目录的 `.yaml` 文件**；若目标器件未收录，须先按 [RESEARCH-PROTOCOL.md](RESEARCH-PROTOCOL.md) 检索官方图纸并补录入库，严禁凭记忆估算尺寸。

## 已收录实测器件（v1.0 · 8 项）

| 文件 | 器件名称 | SKU / 规格 | 关键结构约束摘要 |
|---|---|---|---|
| [xiao-esp32s3.yaml](xiao-esp32s3.yaml) | Seeed Studio XIAO ESP32-S3 | 113991114 | `21.0 × 17.5 mm` · 2×7 2.54mm 排针（行距 15.24mm）· USB-C 须齐平外壳开孔 |
| [grove-vl53l0x.yaml](grove-vl53l0x.yaml) | Grove - Time of Flight Distance Sensor (VL53L0X) | 101020532 | `20.0 × 20.0 mm` · M2 安装半孔距 20.0mm · **背面立式 HY2.0-4P 需留 ≥15mm 拔插净空** |
| [grove-light-sensor.yaml](grove-light-sensor.yaml) | Grove - Light Sensor v1.2 | 101020132 | `20.0 × 20.0 mm` · M2 安装半孔距 20.0mm · 背面立式 HY2.0-4P 需留 ≥15mm 净空 |
| [grove-servo-es08a.yaml](grove-servo-es08a.yaml) | Seeed Grove - Servo (EMAX ES08A II) | 316010005 | 本体 `23.0 × 11.5 × 24.0 mm` · 耳片总长 `32.0 mm` · 顶装开放槽避让螺柱 |
| [motor-1218-n20-worm.yaml](motor-1218-n20-worm.yaml) | 1218-N20 6V 236:1 蜗轮减速电机 | 1218-N20 | 齿轮箱 `12.0 × 18.0 × 10.0 mm` · 腔体留 `12.4 mm`（+0.4mm）· Ø3mm D 轴 · 0 dB 自锁 |
| [drv8833-2x6-module.yaml](drv8833-2x6-module.yaml) | TI DRV8833 双 H 桥驱动模块 | 2×6 2.54mm | `12.6 × 15.8 mm` · 2×6 排针行距 `10.16 mm` · 25kHz 静音 PWM · nSLEEP 1.6µA |
| [led-ws2812b-5050.yaml](led-ws2812b-5050.yaml) | WS2812B 5050 单颗/圆板灯珠 | WS2812B | 推荐 D2（1N4148W）降压至 `~4.4V` 护航 3.3V 逻辑 + `330Ω` 串联阻尼 + `100µF` 去耦 |
| [connectors-2mm-jst-grove.yaml](connectors-2mm-jst-grove.yaml) | HY2.0-4P (Grove) & JST-PH 2/3P | 2.00mm 间距 | 全板统一 2.00mm 针距 · 90° 竖排防粘连丝印 · 过线槽须容许接插件整头直穿 |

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
