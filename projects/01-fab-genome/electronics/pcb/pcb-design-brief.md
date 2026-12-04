# 自制 2 层 XIAO 底座 PCB 设计任务书（Log 06）

- 对应平台配置：[platform-v0.1.json](../../genomes/platform-v0.1.json)（`mimosa-base-xiao-esp32s3-v02`）
- 目标 EDA 工具：**KiCad 10.0.8** + 官方封装库 **Seeed-Studio/OPL_Kicad_Library**（严禁 AI 凭记忆自画 XIAO 封装）
- 目标板厂工艺：2 层 FR-4、`1.6 mm` 板厚、保守规则 `6 mil / 6 mil` 线宽线距（电源主干线 ≥ `25 mil`）、最小过孔 `0.6 mm / 0.3 mm`、贴片阻容统一 `0805` 便于手工焊接与返修。

## 1. 板框与机械定位（与 3D 底座强对齐）

| 参数 | 锁定尺寸 | 说明 |
|---|---|---|
| 板框尺寸 | `60.0 × 45.0 mm`（四角倒圆 `R = 3.0 mm`） | 水平安装于 `Ø92 mm` 圆柱底座底部 |
| 4 个 M3 安装孔 | 孔径 `Ø 3.2 mm`，中心距 `52.0 × 37.0 mm`（距板边 `4.0 mm`） | 与 `mimosa_base_and_petals.py` 中的 4 颗底座螺柱精确对齐 |
| USB-C 开口朝向 | 置于后侧长边中心（`Y = -22.5 mm`），XIAO 板边与底座外缘留足插头空间 | 对齐底座后侧 `11 × 6.5 mm` USB-C 窗口 |
| 禁布区（Keepout） | XIAO 背面电池焊盘区域与天线端下方禁止走高压/大电流线；安装孔周围 `Ø 6.5 mm` 禁放器件 | 避免螺丝压坏走线或干扰 2.4 GHz 天线 |

## 2. 电源树与保护设计（5 V USB-C 桌面供电）

```text
USB-C 5V (XIAO VBUS 或独立 5V 输入口)
   │
   ├──→ [F1: 500mA PPTC 自恢复保险丝] ──→ [D1: SS14 肖特基防反接] ──→ 5V_ACT (舵机与 LED 动力轨)
   │                                                                     ├──→ [C1: 470µF/10V 电解电容 + C2: 100nF] → Servo 5V
   │                                                                     └──→ [C3: 100µF/10V + C4: 100nF] → WS2812B 5V
   │
   └──→ XIAO ESP32-S3 板载 LDO ──→ 3V3_SENS (传感器供电轨，≤ 100mA)
                                      ├──→ Grove I2C (VL53L0X ToF) + [R1, R2: 4.7kΩ 上拉]
                                      └──→ Grove Analog (环境光传感器)
```

- **铁律**：严禁从 XIAO 的 `3V3` 脚直接给舵机或 WS2812B 供电；动力轨（`5V_ACT`）与主控地采用星型/完整底层铺铜共地，减少舵机启动压降引发 ESP32 Brownout 复位。

## 3. 逐针引脚分配表（XIAO ESP32-S3）

| XIAO 引脚 | GPIO | 功能分配 | 外部保护／上拉 | 备注 |
|---|---|---|---|---|
| `D0` | `GPIO1` | Grove 环境光传感（Analog） | 100 nF 滤波电容可选 | 3.3 V 逻辑，严禁接 5 V |
| `D1` | `GPIO2` | 预留扩展（如 Grove 触摸） | 预留 2.54 mm 排针 | — |
| `D2` | `GPIO3` | 舵机 PWM 信号（`OUT_MOTION`） | 串联 `220 Ω` 限流保护电阻 `R3` | 50 Hz PWM，动力电源取自 `5V_ACT` |
| `D3` | `GPIO4` | WS2812B 数据（`OUT_LIGHT`） | 串联 `330 Ω` 阻抗匹配电阻 `R4` | ≤ 8 颗灯珠，软件限亮 ≤ 50% |
| `D4` | `GPIO5` | Grove I2C `SDA`（VL53L0X） | `4.7 kΩ` 上拉至 `3V3`（`R1`） | 标准 Grove 4-pin 2.0 mm 座 |
| `D5` | `GPIO6` | Grove I2C `SCL`（VL53L0X） | `4.7 kΩ` 上拉至 `3V3`（`R2`） | 标准 Grove 4-pin 2.0 mm 座 |
| `D6` / `D7` | `GPIO43/44` | **保留（UART1 调试口）** | 仅引出测试点，不接外设 | 防止与 USB CDC on Boot 冲突 |

## 4. 必留测试点（板级验证用）

板上必须留出 6 个 `Ø 1.2 mm` 裸铜测试焊盘（丝印清晰标注）：`TP_5V`、`TP_3V3`、`TP_GND`、`TP_PWM`、`TP_LED`、`TP_SDA`。
