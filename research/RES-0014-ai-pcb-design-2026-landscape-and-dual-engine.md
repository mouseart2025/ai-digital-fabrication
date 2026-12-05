---
id: RES-0014
title: 2026 AI PCB 设计生态、确定性验证闭环与创客空间双引擎接入调研
type: guide
url: https://jlcpcb.com/hk/blog/ai-pcb-design-easyeda
lifecycle: distilled
evidence: E1
last_verified: 2026-12-05
---

# RES-0014｜2026 AI PCB 设计生态、确定性验证闭环与创客空间双引擎接入调研

## 核心问题

1. 2026 年 AI 做 PCB 的真实能力边界在哪里？哪些环节可稳接手，哪些必须人类签核？
2. 为什么纯大模型直接画 PCB 容易出错，学术界与工程界验证有效的破局架构是什么？
3. 面向柴火创客空间与个人数字制造，如何在 **KiCad（开源/铣板）** 与 **嘉立创 EDA 专业版（真实元件库/打样/SMT）** 之间建立可落地的双引擎接入方案与教学梯度？

## 外部声明与权威依据

### 1. 一句话能力边界（局部可用、整体不可信）

- **AI 可稳接手**：数据手册解析与 IPC-7351B 自动建库、自然语言转原理图草稿与 ERC 预检、标准化布局与 BGA 逃逸初稿、规则明确的自动布线、DRC/DFM 预检、BOM 比对与替代料。
- **必须人类拍板与签核**：SI/PI 与阻抗连续性、EMC/EMI 整改、开关电源环路与模拟小信号、RF 匹配与天线净空、热与结构协同、板厂工艺窗口与投板责任签核。
- **创客级小板高频实测坑**：业内实测显示 STM32/ESP32 类创客小板 AI 虽可做到基础 DRC 零错误，但常见 **缺地过孔、参考平面割裂、去耦电容位置不合理、丝印压焊盘** 四类隐性缺陷（[电子工程专辑实测反馈](https://www.eet-china.com/mp/a523245.html)）。

### 2. 三条产业技术路线对比

| 技术路线 | 代表项目 | 优势 | 局限与创客适用性 |
| :--- | :--- | :--- | :--- |
| **通用 Agent 操作 GUI** | GPT-6 Astra（EEBench 约 69.3%） | 演示门槛低，无需专用 API | 慢、不可复现、难以做自动化回归，演示不等于可量产（[UGPCB 评测综述](https://www.ugpcb.com/it/news/trade-news/ai-pcb-design-2026-gpt6-astra-dfm-pcba-guide/)） |
| **本地 Bridge + API/Skill/MCP 驱动真实 EDA** | 嘉立创 EDA 专业版（`easyeda-api-skill`、`JLCEDA-MCP`、`jlcmcp`、`jlceda`、`easyeda-agent`）、Seeed `kicad-mcp-server` | 直接调用真实商城/官方元件库（封装+3D+料号一致），支持写入前查身份、写入后回读引脚/网络/几何的 Typed Actions | 嘉立创路线依赖桌面客户端常驻 `Run API Gateway`（非无头）；适合作为国内创客打样/SMT 主引擎（[JLCPCB Blog](https://jlcpcb.com/hk/blog/ai-pcb-design-easyeda)、[知乎接入对比](https://zhuanlan.zhihu.com/p/2076031373421310106)） |
| **物理驱动 RL / 企业级多智能体** | Quilter、DeepPCB（\$30/h）、Cadence AuraStack | 擅长复杂高密板多物理场探索 | 商业闭源/按小时计费或企业级门槛，2 层创客板性价比过重（[Quilter vs DeepPCB](https://www.trycherryblossom.com/blog/quilter-vs-deeppcb)） |

### 3. 学术前沿共识：大模型几何推理弱，确定性验证器 + 引擎反馈才是关键

- **OmniLayout**（1,681 块工业真实板，[arXiv:2607.03261](https://arxiv.org/pdf/2607.03261v1)）：所有被测多模态模型在典型布局任务中均出现 5 个以上器件重叠错误，且普遍无法合理利用双面空间；只有加入工具与迭代几何/可布线性反馈才能显著改善。
- **PCBWorld**（LG AI Research，[arXiv:2607.05915](https://arxiv.org/html/2607.05915v4)）与 **PCBRouteAgent**（[arXiv:2611.08175](https://arxiv.org/html/2611.08175v1)）：用 KiCad 原生 PNS 引擎提供确定性 DRC 反馈并采用“全局规划 + 详细执行 + 失败证据回传”双层架构，在中低复杂度板可做到 94.9%–100% clean-pass，但高密板仍是开放难题。
- **PCBgen / PCBSchemaGen / IoTGen**（[DAC'26 PCBgen](https://dl.acm.org/doi/10.1145/3770743.3803934)、[arXiv:2602.00510](https://arxiv.org/pdf/2602.00510v2)、[IoTGen](https://dl.acm.org/doi/pdf/10.1145/3745756.3809239)）：原理图侧因具备 **知识图谱 + SPICE/5 层确定性结构验证器** 的引脚级错误定位奖励，进展显著快于纯视觉/坐标布局。

### 4. 嘉立创 EDA 专业版三档接入路径（面向工作坊梯度）

1. **内置 AI 助手扩展**（`JLCEDA Design Copilot`、`DeepSeek Harness`、`Kimi AI助手`）：零配置、开箱即用，适合 2–4 小时创客体验课做电路解析、查料号与网表理解。
2. **官方 Agent Skill 接入**（`easyeda-api-skill`）：基于 Agent Skills 标准（`SKILL.md` + 本地 HTTP/WebSocket Bridge + `run-api-gateway.eext`），协议标准、门槛低，适合进阶工作坊与 AI 编程营。
3. **MCP Server 深度集成**（`JLCEDA-MCP`、`jlcmcp` 59 工具、`jlceda` 72 工具）：适合实验室/项目仓库的自动化全流程流水线，但需在公共机上限定仅监听 `127.0.0.1` 并锁定 Node.js（≥ 18）与客户端版本。

## 转化为本仓库工程与教学规则

1. **双引擎策略**：开源教学、无头 CI 与本地铣板（SRM-20 / Carvera）走 **KiCad + `kicad-cli` + Seeed `kicad-mcp-server`**；国内创客快速打样与 SMT 贴片走 **嘉立创 EDA 专业版 + `easyeda-api-skill` / MCP**。
2. **约束文件（`constraints.yaml`）一等公民**：所有项目先由人类审定一份机器可读的 `constraints.yaml`（机械外形、安装孔、工艺最小线宽/线距、丝印规则、去耦距离、电源线宽分级），生成器、校验器与文档规格表共享单一真相源。
3. **九项确定性门禁 + G1–G5 人工签核闸门**：在原有 6 项门禁基础上补齐 **丝印工艺与防压焊盘（#7）、Courtyard 净空与去耦距离（#8）、GND 连续性与缝合过孔（#9）**；教学与验收清单明确区分“机器自动绿灯”与“人类签核红线”。
