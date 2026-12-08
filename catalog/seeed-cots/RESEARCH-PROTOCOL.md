# AI Agent 自主研究硬件文档与扩展器件库方法论（Hardware Research Protocol）

> **核心理念**：不靠人工穷举几百个器件，而是通过 **「基元继承底座（`bases/`）+ AI 5 步自主调研入库（用一次、沉淀一个）」**，让 `catalog/seeed-cots/` 随着每个新项目持续自动生长。

## 1. 硬件支持范围的 3 个梯队

基于 [Seeed Studio Wiki](https://wiki.seeedstudio.com/Getting_Started/) 与 [Grove 系统规范](https://wiki.seeedstudio.com/Grove_System/) 的真实产品架构，按标准化程度分 3 梯队扩展：

| 梯队 | 覆盖硬件范围 | 接入策略 |
|---|---|---|
| **Tier 1（立即全覆盖）** | **XIAO 全系列主控**（统一 `21×17.5mm`）+ **Grove 5 种板幅传感器/执行器** + **ePaper / LCD 小屏** + **N20 / 9g 舵机 / WS2812B** | 继承 `bases/` 基元模板 + 自定义 2 层载板（KiCad 9 0 错误 Gerber + 3D 打印外壳） |
| **Tier 2（按需自动入库）** | **mmWave 毫米波雷达**、**reSpeaker 语音阵列**、**Wio LoRa**、**SenseCAP Watcher** | AI 按下方 5 步协议即时解析 Wiki 与机械图生成 YAML；重点补充射频/声学/视窗禁区 |
| **Tier 3（外挂结构适配）** | **reCamera**、**reComputer (Jetson / RPi)**、**Robotics 模组** | **不自画高速主板**，仅针对官方外形与安装孔设计 3D 打印支架、云台、散热风道与线束集成 |

## 2. AI Agent 自主研究新硬件的 5 步闭环

当新项目需要用到 `catalog/seeed-cots/` 尚未收录的器件时，AI 必须严格执行以下 5 步（遵循 [LSN-0018](../../knowledge/lessons/LSN-0018-cots-module-dimension-and-cad-acquisition-pipeline.md)）：

1. **Step 1｜一手源检索（Wiki + Resources 优先）**
   - 优先检索官方 Wiki 页面（如 `wiki.seeedstudio.com`），重点读取 **Hardware Overview**（引脚、电压、峰值/堵转电流）与页底 **Resources**（机械图纸 DXF/STEP、原理图 PDF、原厂代工器件型号，例如从 Grove-Servo 追查到真实本体 EMAX ES08A II）。
2. **Step 2｜基元判定与增量提取**
   - 先判定器件是否继承现有基元（[xiao-series-base.yaml](bases/xiao-series-base.yaml)、[grove-mechanical-grid.yaml](bases/grove-mechanical-grid.yaml)、[grove-electrical-interfaces.yaml](bases/grove-electrical-interfaces.yaml)），随后仅提取增量约束：最高元件高度、光学/雷达/透气开窗要求、插座朝向与拔插净空、供电轨与限流要求。
3. **Step 3｜证据分级与“防盲目紧配”门禁**
   - `E3_physical_verified`：已完成实物卡尺复测与装机验证 → 允许紧配（`+0.25~0.40 mm`）；
   - `E2_cad_verified`：经官方 STEP / DXF / 机械图纸或 Datasheet 尺寸图核实 → 允许正常公差建模；
   - `E1_wiki_only`：仅有 Wiki 文字长宽、缺少精确孔位或插座高度图 → 结构支架必须采用**开放式/可调公差设计**，并在驾驶舱打上「⚠️ 待实物卡尺复核」警示；
   - `E0_unverified`：**硬门禁拦截**，禁止用于生成封闭腔体或紧配支架。
4. **Step 4｜落盘 YAML 并运行自动校验**
   - 将调研结果保存为 `catalog/seeed-cots/<slug>.yaml`（强制携带 `source_url`、`verified_date`、`evidence_level`），并运行：
     ```bash
     python3 scripts/validate_catalog.py
     ```
5. **Step 5｜实物回写晋级 `E3`**
   - 用户收到实物后用卡尺复测，将真实偏差回写该 YAML 并升级 `evidence_level: "E3_physical_verified"`，一次实测永久惠及全社区。
