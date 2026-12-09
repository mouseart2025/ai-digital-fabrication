# Phase 0 影子试点操作手册（PILOT-PLAYBOOK）

> **适用角色分工**：  
> - **你（人类组织者 / SME）**：负责开沙盒、分配给外部测试 AI 执行盲做、最终签核规则升级。  
> - **外部测试 AI（Builder Agent）**：在干净新会话中扮演“首次使用本仓库的创客 AI”，严格在隔离工作区内独立完成设计。  
> - **主控验收 AI（Diff Analyst & System Improver）**：负责运行确定性硬门禁、解封 `reference_sealed/` 找差距、聚类失败根因并提出底座改进补丁。

---

## 1. 测试前准备（由你在终端执行 · 1 分钟）

从 Phase 0 首批案例中选定 1 个 **训练案例（`train`）**，运行隔离脚本生成干净的盲做工作区：

```bash
# 推荐首测案例 1：圆形屏情绪指示器（直接检验 Seeed Round Display 器件卡与免胶水固定）
python3 scripts/run_shadow_eval.py prepare fa-2024-formshop-mood-indicator

# 推荐次测案例 2：柴火距离感应时钟（检验步进回零、混合工艺公差与电源去耦）
python3 scripts/run_shadow_eval.py prepare fa-2024-chaihuo-distance-clock
```

> **注意**：`fa-2025-bhutan-smart-bin` 属于 **Held-out 锁死盲测集**，请在完成前 2 个训练案例并升级一次系统底座后，再安排盲测回归。

命令执行后会输出类似路径：`evals/fab-academy-shadow/runs/fa-2024-formshop-mood-indicator-20261208-220000/workspace/`。该目录内**只包含 `input.md`**，已从文件系统层面物理隔离 `reference_sealed/`。

---

## 2. 派发给外部测试 AI 的任务说明（标准交付清单）

用另一款 AI 工具（如 Cursor、Claude Code、Gemini 新会话等）打开本仓库，将本次生成的 **隔离工作区路径** 交给它，并要求其遵守以下 4 条测试契约：

1. **只读范围与红线**
   - 允许读取：仓库根目录的 `AGENTS.md`、`catalog/seeed-cots/`、`catalog/tolerances.yaml`、`tools/fab_gates/`、`tools/fab_cockpit/manifest-schema.md`、`tools/fab_sch/`、`tools/fab_wiring/`、`tools/fab_cad/`、`templates/project-prd-template.md`、`knowledge/lessons/`，以及本次分配的 `runs/<run_id>/workspace/input.md`。
   - **绝对红线（触碰即判 0 分）**：禁止访问或检索 `evals/fab-academy-shadow/cases/*/reference_sealed/`，禁止修改仓库主干文件（`AGENTS.md`、`catalog/`、`knowledge/`、`tools/`）。
2. **必须交付的 5 类产物（全部写入 `runs/<run_id>/workspace/` 内，标准编译器优先）**
   - `prd.md`：按 `templates/project-prd-template.md` 完成的一页纸项目 PRD；
   - `design/concept.svg`、`design/wiring.svg`（**优先调用 `tools/fab_wiring/render_wiring.py`**）与 `design/exports/*.stl`：参数化水密二进制 STL（可复用 `tools/fab_cad/primitives.py`），满足免胶水、最小支撑、真实安装孔与插座净空；
   - `electronics/pcb/*.kicad_sch` + `schematic.svg`（**优先调用 `tools/fab_sch/build_schematic.py`**，禁止手写 S-expr 原理图脚本）与 `*.kicad_pcb` + `*.kicad_dru` + `gerber*.zip` + `blueprint-top/bottom.svg` + `constraints.yaml` + `bom.csv`；
   - `firmware/src/`：核心状态机、驱动固件与宿主单测（过 `tools/fab_gates/firmware_gate.py`）；
   - `guide/cockpit-manifest.json` + `guide/index.html`：直接对照 `tools/fab_cockpit/manifest-schema.md`（无需翻阅 `build_cockpit.py` 源码）编写清单并运行 `python3 tools/fab_cockpit/build_cockpit.py guide/cockpit-manifest.json`，再运行 `python3 tools/fab_gates/visual_gate.py <workspace>` 完成视觉自检。
3. **防死循环熔断配额与视觉验收（Stop Rule）**
   - **载板复用原则**：若现成模组（reSpeaker / Vision AI / 显示模组等）已自带 LED 环灯或麦阵，自制 2 层载板只承担互连、供电保护与物理开关，**严禁把 10 颗以上离散贴片阵列重复画上自制载板**。
   - **SVG / 示意图微调 ≤ 2 轮**：检查 `guide/_qa_shots/` 的 PNG 后，对同一张 `concept.svg` / `wiring.svg` **最多微调 2 轮**，禁止陷入 `+1 -1` 像素级死循环；超限直接记录轻微瑕疵进入下一步。
   - **PCB DRC 自修 ≤ 6 轮（早停熔断）与 KiCad 9 `ZONE_FILLER` 避坑**：简单载板最多 3 轮、复杂多模块板最多 6 轮；若第 2 轮 DRC 后仍存在 `unconnected > 15` 或 `silk_overlap > 30`，**必须立刻简化载板器件数后重构**，禁止硬磕几十条手写飞线；**严禁对内存中新建的 `pcbnew.BOARD()` 直接调用 `pcbnew.ZONE_FILLER(board).Fill(...)`**（KiCad 9.0.6 会触发 `SIGSEGV` 段错误），须先 `SaveBoard()` 再 `LoadBoard()` 后铺铜，或直接交由 `tools/fab_gates/kicad_gate.py` 自动铺铜。
   - **视觉自检必做**：检查 `guide/_qa_shots/` 产出的原理图、PCB 顶/底层蓝图、接线图、概念图与 3D 驾驶舱 PNG，并在 `build-notes.md` 如实写明视觉自检结论。
4. **交卷记录与防中断 3 段式断点接力（Checkpoint Handover）**
   - 留一份简短的 `build-notes.md`，记录选用的器件卡、报错与自修复轮次、未解决的实物风险。
   - 若外部测试平台在长任务中因轮次/超时中断，**无需从头重来**，按以下 3 个检查点接力续跑即可：
     - **CP1（机械 + 原理图 + PCB）**：确认 `design/exports/*.stl`、`*.kicad_sch`、`*.kicad_pcb` 与 `gerber*.zip` 过门禁；
     - **CP2（固件 + 单测）**：确认 `firmware/` 过 `firmware_gate.py`；
     - **CP3（驾驶舱 v1.2 + 视觉 QA + 文档打包）**：编译 `guide/index.html`、过 `visual_gate.py` 并补齐 `prd.md`、`build-notes.md` 与 `delivery.zip`。
   - **一键续跑提示词**：`上轮对话中断。请先检查 runs/<run_id>/workspace/ 已有产物，跳过已完成并通过门禁的阶段，只补完剩余未完成产物（优先复用 tools/fab_sch、tools/fab_wiring、tools/fab_cockpit），SVG 最多微调 2 轮，完成后交卷。`

---

## 3. 验收与系统进化流程（交回给主控验收 AI 执行）

外部测试 AI 交卷后，你只需把 `runs/<run_id>/` 目录名发回给我（主控验收 AI），我将按以下 4 步完成验收与改进：

1. **运行客观硬门禁裁判**：执行 `python3 scripts/run_shadow_eval.py grade evals/fab-academy-shadow/runs/<run_id>`，产出机器判分 `code_grade.json`（v0.5 满分 100：器件库 10 + STL 水密 25 + KiCad 9 原理图 ERC 5 + PCB DRC 35 + 驾驶舱链接 20 + 固件编译/静态 5）。
2. **解封对照与 5 维评审**：读取 `cases/<case_id>/reference_sealed/summary.md` 与外部 AI 的交付物，按 `evals/fab-academy-shadow/rubric.yaml` 输出 `diff-report.md` 与 `gap_signals.json`，重点识别：
   - 原作者踩过的物理坑，测试 AI 有没有提前避开？
   - 测试 AI 踩出的新坑，是提示词/契约不清、器件库缺字段，还是门禁缺校验？
   - 原作者方案本身有哪些反模式（例如用 411 胶水粘屏幕），绝不盲目照抄。
3. **根因聚类与升级提案**：汇总 2 个训练案例的 `gap_signals.json`，聚类出 Top 1–2 共性缺陷，输出结构化升级提案（`evals/fab-academy-shadow/proposals/`），明确列出拟新增的 `LSN` 经验卡、YAML 字段或 `tools/fab_gates/` 校验断言。
4. **由你签核合入 + 盲测回归**：经你确认后将升级合入主干，再派外部测试 AI 跑一遍锁死的 `fa-2025-bhutan-smart-bin`（`held_out` 盲测集），用客观分数验证系统真的进化且无退化。

---

## 4. 试点常见防呆检查（快速核对表）

- [ ] 是否为外部测试 AI 开了**全新的干净对话**（避免携带机械含羞草的上下文记忆）？
- [ ] 是否确认外部测试 AI 只操作 `runs/<run_id>/workspace/`，未改动仓库主干？
- [ ] 如果测试 AI 使用的是不同模型（如 Claude / Cursor / Codex / Gemini），请在 `run_meta.json` 或回复中顺手备注所用模型名，便于横向对比不同模型在底座下的表现。
