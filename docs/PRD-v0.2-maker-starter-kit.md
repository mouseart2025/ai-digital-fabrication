# PRD v0.2｜AI Digital Fabrication Maker Starter Kit（柴火 × Seeed 孵化版）

> **状态**：v0.2 正式规划稿（2026-12-08）  
> **适用仓库**：`ai-digital-fabrication`  
> **前序文档**：[PRD v0.1 讨论稿](PRD-v0.1.md) ｜ [柴火 × Seeed 90 天孵化路线图](ROADMAP-chaihuo-seeed.md)

---

## 1. 背景与目标

`Project 01（机械含羞草 v0.9.12）` 已在单品上完整跑通「参数化代码 → STL 0 碰撞门禁 → KiCad 9.0.6 原生铺铜 0 错误 Gerber → 真 VL53L0X 固件 → 交互式 3D 驾驶舱与 6 目录 ZIP 交付包」全链路，并沉淀了 18 份实战经验卡（`LSN-0001`～`LSN-0018`）。

本版 PRD 的核心目标，是将仓库从**“作者个人的研究与标杆项目仓库”**升级为**“朋友拿到就能用自己的 AI 读懂并动手造出自己科创项目的 AI-Readable Maker Starter Kit”**，并作为 **柴火创客空间 × Seeed Studio 生态内的增长与教学引擎** 孵化。

### 核心目标指标（面向 2 天后内部分享）
1. **跨 AI 工具零摩擦启动**：朋友使用任意主流 AI 工具（Cursor、Claude Code、Gemini CLI、Windsurf、Antigravity 等）打开本仓库，AI 自动读取统一契约上岗。
2. **先对齐 PRD 与概念草图，再写第一行代码**：严格遵循 Fab Academy Week 1 工程方法，AI 不得在拿到一句话需求后直接胡乱生成 3D/PCB，必须先引导用户共创**一页纸项目 PRD**并输出**多视角概念草图 + 系统框图**，经人类明确拍板后再进入代码化设计与门禁校验。
3. **杜绝“AI 凭空捏造器件尺寸”**：提供首批 Seeed / 常用机电模块实测级数字孪生库（`catalog/seeed-cots/`），含外形包络、安装孔、立式插座拔插净空与 KiCad 封装。
4. **新项目结构与质量标准自动继承**：通过脚手架与通用门禁，让朋友新建的任意项目天然具备与 Project 01 同等级的可制造性校验与交付结构。

---

## 2. 目标用户与使用场景

- **种子用户（本期分享对象）**：熟悉 AI 对话/编程工具、有硬件想法但容易在结构配合、PCB 封装或跨学科集成上返工的创客朋友、硬件极客、STEAM 讲师。
- **延伸用户（柴火工作坊 / Seeed 社区）**：希望基于 XIAO + Grove 生态快速定制互动装置、教学教具或原型产品的 Maker。

---

## 3. 核心用户旅程（遵循 Fab Academy 制造流程）

朋友拿到仓库后，与自己的 AI 按 **6 阶段门禁流** 推进新项目：

| 阶段 | 主导方 | 核心动作与产出 | 人工签核闸门 |
|---|---|---|---|
| **Stage 0｜需求对齐与一页纸 PRD** | 人类 + AI 共创 | AI 按 [项目 PRD 模板](../templates/project-prd-template.md) 通过 1–2 轮结构化提问，锁定：使用场景、交互状态机、核心功能边界、可用制造设备（3D 打印/激光/打样）、尺寸与供电预算，产出 `projects/<slug>/prd.md` | **Gate 0**：用户确认目标、边界与成功标准 |
| **Stage 1｜概念草图与系统框图** | AI 出图 + 人类拍板 | 在写任何 CAD/PCB 代码前，AI 生成：① **外观与交互形态概念草图**（多视角草图/渲染图或干净 SVG 三视图）；② **结构分解草图**（外壳、传动、拆装方式）；③ **电源树与信号框图**，并从 `catalog/seeed-cots/` 锁定初步器件选型 | **Gate 1**：用户对外观、结构思路与器件选型签核 |
| **Stage 2｜实测尺寸核验与单源约束** | AI 检索 + 人类核对 | 查 `catalog/seeed-cots/`（库中缺失则强制按 `LSN-0018` 检索官方 Wiki/Datasheet 补录入库），调用 `scripts/init_project.py` 建立项目骨架并生成 `constraints.yaml` 与 `genome.json` | **Gate 2**：核对关键尺寸、公差与供电安全红线 |
| **Stage 3｜代码化机电软同源生成** | AI 主导 | 单源生成参数化 3D/2D 生成器（STL/SVG）、2 层 PCB 生成器（`.kicad_pcb` + `.kicad_dru`）、嵌入式状态机固件与 1:1 BOM CSV | 自动进入 Stage 4 |
| **Stage 4｜真引擎硬门禁自检** | 机器自动门禁 | 自动执行 STL 流形/防穿模/螺孔通畅校验（Gate S1–S7）与 KiCad 9 原生铺铜 + DRC + 双面蓝图导出（无 KiCad 时自动给出安装指引并降级提示） | **Gate 3**：0 碰撞、0 DRC 错误、0 断路 |
| **Stage 5｜交互驾驶舱与实物制造闭环** | 人类验收 + 实物回写 | 产出交互式 `guide/index.html` 与 6 目录制造 ZIP；用户按 G1–G5 清单打样装机并记录关键照片，把实测公差回写知识库 | **Gate 4/5**：5V 限流首测与连续运行验收 |

---

## 4. 功能范围与架构规划（P0 / P1 / P2）

### P0（2 天分享前必交付）

1. **多 AI 工具统一契约入口**
   - 升级 `AGENTS.md`：在顶部增加 **「新建你的科创项目（6 阶段 Fab Academy 流程）」** 强制工作流，明确区分“新建用户项目”与“维护知识库”，要求 AI 必须先完成 **Stage 0（PRD）→ Stage 1（概念草图）** 人工签核，禁止跳过直接生成 STL/PCB。
   - 根目录新增轻量入口指针 `CLAUDE.md`（供 Claude Code 自动读取）与 `.cursorrules`（供 Cursor 自动读取），内容统一指向 `AGENTS.md`，避免多份维护漂移。
2. **朋友 3 分钟上手指南 + 同步首页 `README.md`**
   - 升级 `README.md`：同步 Project 01 至 **v0.9.12** 最新成果（12 水密 STL、KiCad 9.0.6 原生双面覆铜蓝图、0 错误 Gerber ZIP、6 目录交付包），并在首屏新增 **「3 步用你的 AI 开始造自己的项目」**。
   - 新增 `docs/START-YOUR-PROJECT.md`：提供 **3 套开箱即用的启动 Prompt 模板**（① 从模糊想法出发共创 PRD + 概念草图；② 基于现有器件快速做桌搭/互动装置；③ 复刻并改造机械含羞草），附本机环境清单（Python 3 + 可选 KiCad 9）与常见问题排查。
3. **标准化项目 PRD 模板**
   - 新增 `templates/project-prd-template.md`：涵盖产品故事、交互状态机、功能/非功能边界、制造工艺与材料约束、COTS 器件清单、概念草图区与签核栏，确保每个新项目起步即对齐 Fab Academy 工程标准。
4. **Seeed 实测级 COTS 器件库 v1（`catalog/seeed-cots/`）**
   - 新增 `catalog/seeed-cots/README.md`（Schema 规范与贡献规则）+ 首批 **8 个已实测核验的 YAML 器件卡**：
     - `xiao-esp32s3.yaml`（Seeed XIAO ESP32-S3）
     - `grove-vl53l0x.yaml`（Grove ToF 测距，含 20×20 mm 安装孔与立式 HY2.0-4P 背面净空）
     - `grove-light-sensor.yaml`（Grove 环境光传感，20×20 mm + 立式插座净空）
     - `grove-servo-es08a.yaml`（Seeed Grove-Servo / EMAX ES08A II 实测腔体与出轴偏心）
     - `motor-1218-n20-worm.yaml`（1218-N20 6V 236:1 蜗轮电机 + Ø3mm D 轴）
     - `drv8833-2x6-module.yaml`（TI DRV8833 2×6 排针双 H 桥模块）
     - `led-ws2812b-5050.yaml`（WS2812B 灯珠与 4.4V 降压/330Ω 阻尼约定）
     - `connectors-2mm-jst-grove.yaml`（HY2.0-4P & JST-PH 2.00 mm 接插件封装与拔插净空）
5. **新项目一键初始化脚手架（`scripts/init_project.py`）**
   - 用法：`python3 scripts/init_project.py <project-slug> --title "项目中文名"`
   - 自动在 `projects/<project-slug>/` 下创建标准目录（`design/exports/`、`electronics/pcb/`、`firmware/src/`、`generators/`、`guide/`、`log/`、`reproduction/`、`releases/`），并拷贝预填充的 `prd.md`、`constraints.yaml` 与 `README.md`。

### P1（分享前争取 / 同步完善）

6. **通用门禁工具箱抽离（`tools/fab_gates/`）**
   - 抽离不依赖含羞草硬编码的通用校验模块：
     - `stl_gate.py`：通用 STL 水密性（`open_edges == 0`）、包围盒与射线通孔校验工具；
     - `kicad_gate.py`：通用 KiCad 9 CLI 铺铜 + DRC + Gerber ZIP + 双面蓝图导出器（检测不到 `kicad-cli` 时输出友好安装指引，不崩溃）；
     - `package_gate.py`：通用 6 目录制造 ZIP 打包器。
7. **90 天孵化路线图文档**
   - 已沉淀至 [docs/ROADMAP-chaihuo-seeed.md](ROADMAP-chaihuo-seeed.md)。

### P2（分享后基于朋友反馈迭代）

8. **数据驱动通用驾驶舱模板（`templates/cockpit-starter.html`）**：支持通过项目 `manifest.json` 自动渲染 3D 视口、零件清单、PCB 双面蓝图与 G1–G5 验收单。
9. **本地一键 Web Studio（ComfyUI 模式）**：面向柴火工作坊零代码学员，一条命令启动本地服务，在浏览器中完成“对话出 PRD → 看概念草图 → 调参过门禁 → 下载制造包”。

---

## 5. 验收标准（Definition of Done）

分享给朋友前，必须同时满足以下 3 项硬验收：
1. **仓库门禁全绿**：`python3 scripts/validate_repo.py` 报告 **0 errors / 0 warnings**，全部相对链接有效。
2. **脚手架实测可用**：运行 `python3 scripts/init_project.py _smoke-test --dry-run`（或临时目录实测后清理）成功生成完整骨架与 PRD 模板。
3. **冷启动盲测通过**：新开干净对话，仅输入 `docs/START-YOUR-PROJECT.md` 中的标准提示词，AI 能够严格按流程**先引导出 PRD、再出概念草图并等待用户签核**，且主动引用 `catalog/seeed-cots/` 中的实测尺寸，不跳过门禁直接写代码。

---

## 6. 2 天冲刺排期

- **Day 1（2026-12-08）**：落地全部 **P0**（`PRD v0.2`、`ROADMAP`、`project-prd-template.md`、`START-YOUR-PROJECT.md`、`AGENTS.md` + `CLAUDE.md` + `.cursorrules`、同步 `README.md`、`catalog/seeed-cots/` 首批 8 器件、`scripts/init_project.py`）并通过 `validate_repo.py`。
- **Day 2（2026-12-09）**：落地 **P1**（`tools/fab_gates/` 通用门禁模块），完成 1 次干净会话冷启动盲测并微调提示词，执行 `git push origin main` 后即可发给朋友试用。
