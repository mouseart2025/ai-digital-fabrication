# Fab Academy 2026 能力基线 v0.1

本文件是项目的传统能力骨架，不代表每个模块已经完成 AI 研究。后续技能点可以拆分、合并或增加依赖关系，但需保留到此基线的映射。

结构化依赖与首项目纵向切片见 [AI 数字制造技能树 v0.1](skill-tree-v0.1.md)。外部研究与内部实践如何更新能力状态，见[自主迭代学习型知识库](../knowledge/README.md)。

## 官方课程与任务映射

| ID | Fab Academy 模块 | 传统合格产出／能力 | AI 研究起点 |
|---|---|---|---|
| FA-00 | Principles & Practices / Project Management | 项目定义、版本控制、过程文档与计划 | 需求澄清、知识库、任务分解、可追溯文档 |
| FA-01 | Computer-Aided Design | 2D／3D、参数化、渲染、动画或仿真，保留设计源文件 | 文本／图像到可编辑 CAD、约束建模、生成式设计、设计检查 |
| FA-02 | Computer-Controlled Cutting | 设备表征、kerf 与间隙补偿、参数化套件、切割文件 | 排版与结构生成、参数建议、可制造性检查、实物公差反馈 |
| FA-03 | Embedded Programming | 阅读数据手册、工具链、输入输出与通信程序、调试 | 代码生成、寄存器与接口解释、测试生成、日志排错 |
| FA-04 | 3D Scanning and Printing | 打印设计规则、增材设计、扫描、切片和实物验证 | 网格修复、可打印性分析、生成式结构、切片参数与缺陷识别 |
| FA-05 | Electronics Design | 电路仿真、EDA、器件选型、规则检查、可制造设计 | 需求到原理图、器件与库存匹配、ERC／DRC、设计审查 |
| FA-06 | Computer-Controlled Machining | 大尺寸加工、runout／alignment／fixturing、速度进给与刀路 | CAM 辅助、刀路与夹持检查、参数推荐、加工风险识别 |
| FA-07 | Electronics Production | PCB 制造、焊接、装配、测试与质量控制 | 工艺文件生成、AOI／缺陷识别、测试与返修辅助 |
| FA-08 | Input Devices | 传感器选型、信号读取、模拟／数字信号测量 | 传感器推荐、接口与校准代码、异常诊断、数据质量评估 |
| FA-09 | Output Devices | 执行器／显示／音频驱动与功耗测量 | 驱动代码、电气约束检查、控制策略与测试生成 |
| FA-10 | Networking and Communications | 有线／无线节点、地址、总线与消息通信 | 协议选型、接口代码、通信测试、网络异常诊断 |
| FA-11 | Mechanical Design / Machine Design | 机构、驱动、自动化、功能与界面集成，先手动后自动运行 | 机构方案、运动学／动力学辅助、模块接口、故障分析 |
| FA-12 | Molding and Casting | 材料安全、模具设计制造、试铸与工艺比较 | 模具与分模辅助、材料信息检索、缺陷分析和工艺记录 |
| FA-13 | Interface and Application Programming | 应用连接真实输入／输出设备，比较工具方案 | 界面与协议代码生成、硬件在环测试、交互诊断 |
| FA-14 | System Integration | 结构、电子、电源、布线、软件和封装的一体化设计 | 系统架构、接口一致性检查、测试矩阵、集成排错 |
| FA-15 | Wildcard Week | 用未覆盖的数字工艺设计并制作，可完整复现 | 新工艺扫描、跨工艺迁移与实验设计 |
| FA-16 | Applications & Implications / Project Development | 需求、先例、材料、成本、工艺、问题与评价计划 | 先例检索、方案权衡、BOM、风险与验收标准生成 |
| FA-17 | Invention, Intellectual Property & Income | 传播、许可、知识产权、成本与可持续性计划 | 许可检查、溯源、传播材料与商业情景分析 |
| FA-18 | Final Project & Presentation | 独立运行的综合项目、完整文档、展示与视频 | 需求—资产—测试追溯、证据汇编与复现检查 |

## 横向主题

2026 官方 schedule 还列出 version control、programming and debugging、AI、sustainability、machine building、fab ecosystem、education、Fab All-In、start-ups 等 recitations。这些主题适合作为横向能力，而不是孤立节点。

## 本项目需要新增的横向 AI 能力

| ID | 横向能力 | 要解决的问题 |
|---|---|---|
| AI-00 | 意图与规格 | 如何把模糊想法变成完整、可测试的制造需求？ |
| AI-01 | 多模态上下文 | 如何让 AI 正确使用图纸、照片、数据手册、库存、设备与历史失败？ |
| AI-02 | 专业工具调用 | AI 是否真正操作 CAD／EDA／CAM／仿真／测试工具，而非只输出描述？ |
| AI-03 | 工作流编排 | 多步任务如何保存状态、处理依赖、回退和复现？ |
| AI-04 | 数字验证 | 如何用约束、规则、仿真与测试在加工前发现错误？ |
| AI-05 | 物理反馈 | 如何把测量、照片、日志和测试结果反馈到源设计与下一轮迭代？ |
| AI-06 | 人机分工 | 哪些基础技能必须亲手掌握，哪些任务可委托，哪些必须人工批准？ |
| AI-07 | 安全与责任 | 如何限制危险操作、标记不确定性并保留人工急停与责任链？ |
| AI-08 | 溯源与许可 | 如何记录来源、模型／工具版本、生成资产、许可证与修改历史？ |
| AI-09 | 自主知识迭代 | 如何持续跟踪技术前沿与资源，并把实践经验转化为可复用、可验证、可弃用的知识？ |

## 基线中的综合项目要求

Fab Academy 的最终项目强调 2D／3D 设计、增材与减材工艺、电子设计与生产、嵌入式、界面与编程、系统集成与封装，并要求记录功能、先例、材料、成本、制作过程、评价与结果。本项目沿用这种“以综合项目检验能力”的方式，但额外记录 AI 参与、人工干预和验证证据。

## 来源

- 官方 2026 Schedule：https://fabacademy.org/2026/schedule.html
- ChaiHuo 2026 Weekly Assignments：https://fabacademy.org/2026/labs/chaihuo/docs/assignments_requirements/

核对日期：2026-12-03。
