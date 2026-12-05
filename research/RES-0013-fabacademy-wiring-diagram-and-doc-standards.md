---
id: RES-0013
title: Fab Academy 学员实录｜标准电子工程接线图与项目文档首页／使用说明范式（2024–2025）
type: case
url: https://fabacademy.org/2025/nueval/project_requirements.html
owner: 冯磊
source_id: SRC-FAB-STUDENT-SITES
skills: [FA-14, FA-16, FA-18, FA-05]
projects: [01-fab-genome]
lifecycle: distilled
maturity: M1
evidence: E1
published: 2025-07-11
retrieved: 2026-12-05
last_verified: 2026-12-05
---

# RES-0013｜Fab Academy 学员实录：标准电子工程接线图与项目文档首页／使用说明范式

## 核心问题

本项目（机械含羞草 / Fab Genome）的交互式指南 `projects/01-fab-genome/guide/index.html` 存在两个表达层缺陷：

1. **开头缺少项目简介与使用说明**——读者打开页面不知道这是什么、怎么用、怎么复现；
2. **过线图偏软件框图**，不是电子工程接线图——只有方框与箭头，没有引脚号、线色、接插件规格与端子类型，**无法据此接线，也无法据此排障**。

本卡汇总 Fab Academy 官方评估标准与学员实例，给出可执行的文档与接线图范式。

## 一、官方对文档的硬性要求（2025 评估标准）

### 1.1 毕业项目页必须回答 15 问，并附齐 8 类附件

> 官方 15 问覆盖：做什么／前人做了什么／你设计了什么／用了什么来源／材料与器件／来源／成本／做了哪些零件与系统／用了哪些工艺／回答了哪些问题／什么成了什么没成／如何评估／影响。
> 附件要求：BOM、1920×1080 总结幻灯片、约 1 分钟（≤ 25 MB、1080p）视频、独立 Final Project 页、系统集成文档链接、全部原始设计文件、许可证、致谢。
> — [Final Project Requirements (2025)](https://fabacademy.org/2025/nueval/project_requirements.html)

### 1.2 “线乱但能跑”明确不合格

> "My final projects electronics is a tangle of wires but it works. Is this sufficient? Answer: No. Your final project must show integration of the skills beyond early stage prototyping. That includes arranging the wiring, use of connectors, etc."
> — 同上

### 1.3 可复现性测试（本仓库应直接采纳为文档门禁）

> "Imagine that one day you need to reproduce all of your assignments. You have no internet, no-one is able to help you. You have only your fab academy archive folder and the resources within the fab lab. Ensure that you have documented everything in enough detail in your archive so that you can do this easily."
> — [General Essentials (2025)](https://fabacademy.org/2025/nueval/general_essentials.html)

同页还要求：设计文件与代码以**原始可编辑格式**归档、要有 hero shot、使用 AI 必须记录提示词、文档须为英文。

### 1.4 电子设计页必须“说明问题与修复”

> 要求包含 "Checked your board can be fabricated" 与 "Explained problems and how you fixed them"，并附原始设计文件。
> — [Electronics Design (2025)](https://fabacademy.org/2025/nueval/electronics_design.html)

### 1.5 “包装”的官方定义（接线图与装配的判据）

> "What does \"implemented methods of packaging\" mean? Answer: PCB's are mounted, wires are soldered or connected with proper headers and/or connectors and neatly laid out and every part has it's dedicated place"
> — [System Integration (2025)](https://fabacademy.org/2025/nueval/system_integration.html)

## 二、接线表达的学员范式

### 2.1 引脚映射表（Function / Pin Name / Pin Number）

> "Pinout Table — Function | Pin Name | Pin Number — ENCODER_B | GPIO14 | 14；ENCODER_A | GPIO27 | 27；BUTTON | GPIO39 | 39；LED | GPIO4 | 4"
> — [kochi/abin-mathew, 2025, week09](https://fabacademy.org/2025/labs/kochi/students/abin-mathew/assignments/week09/)（同页附 BOM）

**规则**：接线关系用**三列引脚映射表**（功能 / 引脚名 / 引脚号）表达，可逐条核对；配合 BOM 使用。

### 2.2 板间 wiring table

> TFT 与 XIAO 之间用 wiring table 列出每根线的两端引脚。
> — [charlotte/zijia-fang, 2025, final project](https://fabacademy.org/2025/labs/charlotte/students/zijia-fang/projects/final_project/)

**规则**：跨板连接用**两端引脚都写明**的接线表，而不是只画箭头。

### 2.3 按接线图系统作业

> "A wiring diagram was used as a reference to systematically connect the BIGTREETECH Octopus V1.1 control board to peripheral components (stepper motors, limit switches, display, emergency stop, peristaltic pump)."
> — [bottrop/annasophia-brokuf, 2025, week13](https://fabacademy.org/2025/labs/bottrop/students/annasophia-brokuf/assignments/13/)（24 V 电源线先压冷压端头再进端子）

**规则**：接线图即**作业指导书**，要能覆盖每一个外设；功率线端头工艺（冷压端头）也要画进图里。

### 2.4 “如何使用”小节

> "How to Use the Test Software — Connect the Arduino to your computer via USB. Make sure all hardware connections match the wiring diagram. ... Send the following single-character commands to test each component"
> — [benfica/daniel-osika, 2025, WEEK12-13](https://fabacademy.org/2025/labs/benfica/students/daniel-osika/WEEK12-13/)

**规则**：文档必须有独立“如何使用”小节：**接线前提 → 上传/上电步骤 → 交互方式（命令逐条列出）→ 预期现象**。

## 三、电子工程接线图 vs 软件框图（本仓库判别标准）

依据上述外部范式与官方 packaging 定义，本仓库把“合格接线图”定义为**可据此接线、可据此排障**的图，必须表达：

| 必须表达 | 反例（软件框图） |
|---|---|
| 器件本体与封装（模块型号、排针/端子位置） | 只有方框与文字标签 |
| **引脚号**（MCU 侧与器件侧都要写） | 只有箭头 |
| **逐针线色 / 线号**，以及线束分组 | 一条灰线代表一束线 |
| **接插件规格与型号**（JST-XH 2P/4P、排针、端子排、MC4、冷压端头） | “连接”二字 |
| 电源轨与地、极性（正负、二极管方向、上拉/下拉电阻位置） | 无 |
| 走线路径与固定方式（线夹、套管、热缩、穿线槽/过线管） | 无 |
| 与结构开孔的对应关系（接口贴壳、面板插座） | 无 |

**判据一句话**：如果一个没参与设计的人只能照着这张图接线并判断“接错了会怎样”，它才是电子工程接线图。

## 四、项目文档首页／使用说明范式（归纳模板）

1. **一句话定位 + hero shot**：这是什么、给谁用、解决什么问题。
2. **能力与技能映射**：对应技能卡（FA-XX）与项目阶段门。
3. **硬件与软件清单**：器件型号、数量、关键参数、**数据手册/文档链接**；软件版本与仓库路径。
4. **如何使用**：接线前提 → 上电顺序 → 交互方式 → 预期现象 → 常见故障与排查。
5. **系统集成文档**：装配顺序、紧固方式、可维护性指标（拆下 N 块外板可接触全部接插件）。
6. **制造与复现**：全套可下载制造文件、原始可编辑设计文件、复现步骤（对应官方“无网无人协助仅凭归档复现”测试）。
7. **已知问题与失败记录**：什么成了、什么没成、根因与修复（对应官方 electronics_design 要求）。
8. **许可证与致谢**；使用 AI 的部分记录提示词。

## 五、转化为本仓库的可执行规则

1. **指南首页门禁**：`projects/<project>/guide/index.html` 首屏必须包含**项目简介**（1–3 句）与**使用说明入口**（如何使用 / 硬件软件清单 / 复现步骤），并在页内格式化呈现（不链接裸 `.md`）。
2. **过线图升级**：现有“过线图”必须改写为**电子工程接线图**（按 §3 表格逐项补齐：引脚号、逐针线色、接插件规格、电源/地/极性、走线与固定方式、与壳体开孔对应），并配引脚映射表。
3. **硬件软件清单必须带链接**：每个器件附数据手册或官方文档链接；软件写版本。
4. **文档自检清单**（提交前逐条勾）：简介 / 使用说明 / 硬件软件清单 / 接线图 / 制造文件 / 失败记录 / 许可证 / 致谢。
5. 官方 15 问与“可复现性测试”作为**项目文档评审 rubric**，在门禁 2（物理制造与实测回写）前自检。

## 六、证据边界

- 全部为**外部一手实录与官方评估标准**，本地未复现，标 `E1`；不得据此把任何技能卡升级为 `E2/E3`。
- §3 与 §4 是**本仓库基于外部范式归纳的判别标准与模板**（属本地归纳，非外部原文），已在文中标明依据来源；落地后需在真实项目中验证再升级。
- 2026 版评估标准页面（`https://fabacademy.org/2026/nueval/...`）当前为 404，本卡引用 2025 版。

## 七、原始 URL 清单

| 学员 / 来源 | URL |
|---|---|
| 官方 · Final Project Requirements (2025) | https://fabacademy.org/2025/nueval/project_requirements.html |
| 官方 · General Essentials (2025) | https://fabacademy.org/2025/nueval/general_essentials.html |
| 官方 · Electronics Design (2025) | https://fabacademy.org/2025/nueval/electronics_design.html |
| 官方 · System Integration (2025) | https://fabacademy.org/2025/nueval/system_integration.html |
| kochi / abin-mathew (2025) week09 | https://fabacademy.org/2025/labs/kochi/students/abin-mathew/assignments/week09/ |
| charlotte / zijia-fang (2025) final project | https://fabacademy.org/2025/labs/charlotte/students/zijia-fang/projects/final_project/ |
| bottrop / annasophia-brokuf (2025) week13 | https://fabacademy.org/2025/labs/bottrop/students/annasophia-brokuf/assignments/13/ |
| benfica / daniel-osika (2025) WEEK12-13 | https://fabacademy.org/2025/labs/benfica/students/daniel-osika/WEEK12-13/ |
