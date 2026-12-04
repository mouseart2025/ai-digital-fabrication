# 物理环境与设备基线（Lab Profile）

- 状态：软件工具链与 G0 候选硬件基线已按首轮前沿调研填入；现场设备实测值待 G0 上机前补齐
- 作用：为所有实验、参数化设计、EDA 规则和 AI Agent 提供真实物理约束，避免脱离现场设备的硬件与工艺幻觉。
- 原则：现场设备实测值必须来自卡尺/试片/实测或设备手册，未实测项保留“待现场实测”，不由 AI 猜测补齐。

## 1. 数字切割设备（FA-02）

| 字段 | 实测／确认值 |
|---|---|
| 设备型号 | 待现场确认 |
| 最大加工幅面（mm） | 待现场确认（首版 `platform-v0.1.json` 暂按保守工作包络 `200 × 200 mm` 约束） |
| 接受的文件格式与图层约定 | `DXF` / `SVG`（切割与雕刻图层约定待现场确认） |
| 批准常用材料与实测厚度 | 待现场实测（候选：标称 `3.0 mm` 椴木板或亚克力，必须用游标卡尺实测 5 点均值） |
| 实测 Kerf（割缝补偿，mm） | 待现场试片实测 |
| 禁用材料红线 | PVC、含氯材料、ABS 激光切割、未知成分板材等（按空间安全规范执行） |

## 2. 3D 打印设备（FA-04）

| 字段 | 实测／确认值 |
|---|---|
| 设备型号 | 待现场确认 |
| 最大成型尺寸（mm） | 待现场确认（首版 `platform-v0.1.json` 暂按保守包络 `180 × 180 × 180 mm` 约束） |
| 默认喷嘴直径与层高（mm） | 默认 `0.4 mm` 喷嘴 / `0.2 mm` 层高（待现场确认） |
| 批准常用耗材 | PLA / PETG（待现场确认） |
| 实测装配间隙基准（mm） | 待现场试件实测（默认初始参考：紧配 `0.15 mm` / 滑配 `0.30 mm`） |
| 切片软件与配置版本 | 待现场确认（中间格式统一使用 `3MF` / `STEP`，禁止以 `STL` 作为 CAD 交换格式） |

## 3. G0 推荐电子硬件基线（FA-03 / FA-08 / FA-09）

> 以下为结合首轮前沿调研（Wokwi 原生仿真支持、官方 KiCad 封装库与 `arduino-mcp-server` 引脚真值表）拟定的 **G0 推荐候选组合**；现场确认库存与具体 SKU 后冻结为 `platform-v0.1.json` 正式版。

| 类别 | G0 推荐候选型号（SKU） | 库存确认 | 关键电气与引脚约束（已核验来源） | 关联证据 |
|---|---|---|---|---|
| 主控板（XIAO） | **Seeed Studio XIAO ESP32-S3**（备选：XIAO ESP32-C3） | 待盘点 | 3.3 V 逻辑电平（严禁 5 V 直连 GPIO）；11 个可用 GPIO（`D0`–`D10`）；默认 I2C：`D4`(SDA)/`D5`(SCL)；UART1：`D6`/`D7`（注意与 USB CDC on Boot 交互）；背面电池负极焊盘靠近 USB-C；若改用 C3 需避开 strapping 引脚 `GPIO2`/`8`/`9` 与噪声脚 `A3(GPIO5)` | [RES-0004](../research/RES-0004-seeed-opl-kicad-library.md)、[RES-0005](../research/RES-0005-platformio-mcp-and-arduino-mcp.md) |
| 输入通道 1（接近／距离） | Grove ToF 距离传感器（如 VL53L0X，I2C `0x29`）或 Grove 超声波 | 待盘点 | 优先 I2C（3.3 V 兼容，挂载 `D4`/`D5`），避免占用多个模拟口 | [RES-0004](../research/RES-0004-seeed-opl-kicad-library.md) |
| 输入通道 2（环境／触摸） | Grove 光照传感器（I2C 或模拟 `D0`）或 Grove 触摸传感器（数字 `D1`） | 待盘点 | 3.3 V 供电与电平；需在 `EXP-0104` 实测真实模块行为防克隆芯片偏差 | [RES-0008](../research/RES-0008-schgen-pcbschemagen-embedgym.md) |
| 运动执行器（单自由度） | 低速低压舵机（如 SG90 / MG90S，限速 ≤ `60 deg/s`，限角 `15°–165°`） | 待盘点 | 5 V 独立电源轨供电 + 硬件限流/滤波，PWM 信号接 `D2`（3.3 V 逻辑兼容需实测）；禁止由 XIAO 3.3 V 稳压脚直接驱动 | [RES-0005](../research/RES-0005-platformio-mcp-and-arduino-mcp.md) |
| 灯光表达器件 | 可寻址 LED（WS2812B 灯珠/短灯带，≤ 8 颗，限最大亮度 ≤ 50%） | 待盘点 | 5 V 电源轨 + 信号脚 `D3`（串联 330 Ω 电阻 + 电源端 100–470 µF 电容） | — |
| 供电方式 | 5 V USB-C 外部供电（桌面运行；首版不强求锂电池，避免 >1C 充放与电池安全复杂度） | 待确认 | 整机稳态电流预算 ≤ `500 mA`，峰值 ≤ `1000 mA`；首次通电必须使用可调限流电源 | [RES-0005](../research/RES-0005-platformio-mcp-and-arduino-mcp.md) |

## 4. PCB 制造与板厂工艺规则（FA-05 / FA-07）

| 字段 | 确认值 |
|---|---|
| 默认 EDA 工具与版本 | **KiCad 10.0.8**（开源纯文本格式，`kicad-cli` 负责强制 ERC/DRC 与 Gerber 导出）；参考 [RES-0002](../research/RES-0002-kicad10-cli-and-mcp.md) |
| 官方封装库 | **Seeed-Studio/OPL_Kicad_Library**（禁止 AI 凭记忆自画 XIAO 封装）；参考 [RES-0004](../research/RES-0004-seeed-opl-kicad-library.md) |
| 目标板厂／制板方式 | 待 G0 确认（推荐嘉立创 2 层 FR-4 1.6 mm 喷锡/沉金） |
| 最小线宽／线距 | 待按板厂确认（2 层板保守默认：`6 mil / 6 mil`，电源线 ≥ `20 mil`） |
| 最小过孔外径／内径 | 待按板厂确认（保守默认：`0.6 mm / 0.3 mm`） |
| 常用贴片封装下限 | 手工焊接优先 `0805`（不低于 `0603`）；明确禁用 `0201` |
| 导出制造文件清单 | Gerber + Drill + BOM + Pick & Place（CPL）+ 3D `STEP`（用于回传 CAD 做干涉检查） |

## 5. 参数化 CAD 与默认软件工具链（FA-01 / FA-03）

| 环节 | G0 推荐默认主选 | 备选方案 | 选型理由与证据 |
|---|---|---|---|
| 参数化 2D／3D（Code-CAD） | **build123d `v0.13.0`** + `build123d-mcp` | CadQuery `v2.8.0` / OpenSCAD `2026.11-RC0` | 原生 Python+JSON、同源导出 `STEP`/`3MF` 与 `DXF`/`SVG`、支持 `validate()`/`clearance()`/`design_audit()`；见 [RES-0001](../research/RES-0001-build123d-and-mcp.md) |
| 嵌入式构建与烧录 | **PlatformIO** + `PIO Agent (platformio-mcp v3.1.0)` | `arduino-mcp-server` | 声明式 `platformio.ini` + `.pio-mcp-policy.json`（强制 `flash_requires_approval`）；见 [RES-0005](../research/RES-0005-platformio-mcp-and-arduino-mcp.md) |
| 仿真与 HIL 测试 | **Wokwi CLI/MCP `v0.29.1`** + **`pytest-embedded v2.10.2`** | Renode `v1.16.0`（离线/ARM） | 原生仿真 XIAO ESP32-C3/S3/C6，一套 `pytest` 贯通数字仿真与物理串口；见 [RES-0006](../research/RES-0006-wokwi-cli-and-pytest-embedded.md) |
| 测试与测量设备 | 万用表、可调限流电源、游标卡尺（可选 Saleae 逻辑分析仪） | — | 首次通电必须限流；实物尺寸与电流均需实测回写 |

## 6. 变更记录

| 日期 | 修改内容 | 核验人 |
|---|---|---|
| 2026-12-04 | 初始化物理环境基线模板，等待 G0 现场数据填入 | — |
| 2026-12-04 | 基于首轮前沿调研（`RES-0001`～`RES-0008`）填入 G0 推荐软件工具链与候选 XIAO/Grove 硬件约束，现场设备实测项保留待填 | AI 协作更新（待 G0 人工核验） |
