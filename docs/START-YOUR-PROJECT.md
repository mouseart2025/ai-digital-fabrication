# 3 分钟上手指南｜用本仓库开始你的科创项目

**简体中文** ｜ [English](START-YOUR-PROJECT.en.md)

本仓库是一套遵循 Fab Academy 工程流程的开源数字制造底座（v0.7.0），内置实测器件库（`catalog/seeed-cots/`）、一页纸 PRD 模板（`templates/project-prd-template.md`）、新项目脚手架（`scripts/init_project.py`）、**渐进式活文档驾驶舱（`tools/fab_cockpit/` v1.4）**与真引擎自动化门禁体系。

## 第 1 步：把仓库交给你的 AI 工具

将本仓库克隆到本地，并用你常用的 AI 工具（**WorkBuddy、Cursor、Claude Code、Gemini CLI、Windsurf** 等）打开根目录（目录内已内置 `AGENTS.md` / `.cursorrules` / `CLAUDE.md` 统一协作契约）。如果使用支持联网执行命令的 Agent，也可以直接把本仓库 GitHub 地址发给它，让它先克隆到工作区再开始。

- **必备环境**：Python 3.9+（核心生成器、STL 检查与驾驶舱编译器保持零第三方重依赖）。
- **推荐选装**：
  - [KiCad 9.0+](https://www.kicad.org/)（启用原生原理图 ERC、`ZONE_FILLER` 双面覆铜、0 错误 DRC、Gerber ZIP 与双面蓝图导出；未安装时也可完整跑完 PRD、外观方案与 3D 结构阶段）。
  - `arduino-cli` 或 PlatformIO（启用 ESP32/MCU 固件真实编译验证）。

## 第 2 步：3 种典型开场方式

| 你的起点 | 建议向 AI 说明的内容 | 预期第一轮产出 |
|---|---|---|
| **A. 从零构思新项目（推荐）** | 说明你的产品想法（例如“桌面番茄钟旋钮”）、手头设备，要求先停留在 **Stage 0** 对齐需求、写 `prd.md`，并**立刻编译 Stage 0 骨架驾驶舱** | 3–5 个聚焦提问 → `prd.md` → 可在浏览器打开的 Stage 0 `guide/index.html`（含 `S0–S5` 进度条与暗房切换） |
| **B. 手头已有 Seeed 模块** | 列出你现有的 XIAO / Grove 模块与 3D 打印机，请 AI 结合 `catalog/seeed-cots/` 给出 2 个周末可完成的互动装置方案 | 2 个可行方向对比 → 选定后进入 Stage 0 PRD + 骨架驾驶舱 |
| **C. 二次改造机械含羞草** | 指定基于 `projects/01-fab-genome/` 的 Ø78mm 圆形底座，说明你想改造的花冠外观或触发方式 | 改动影响清单 → 新项目 PRD 与 Stage 1 外观变体方案 |

### 开箱即用的 3 句渐进式提示词

1. **Stage 0 启动（先对齐需求 + 点亮骨架驾驶舱）**：
   ```text
   请先阅读根目录的 AGENTS.md，按 6 阶段门禁流帮我做一个新硬件项目，项目目录建在 projects/ 下：
   【我想做一个：放在书桌上的番茄钟旋钮，用 XIAO ESP32-C3 + EC11 编码器 + 环形灯带，桌面 FDM 3D 打印，Type-C 供电】
   请先停留在 Stage 0：用 3–5 个简短问题对齐尺寸、交互、供电与手头设备；达成一致后生成 prd.md，并立刻用 tools/fab_cockpit/build_cockpit.py 编译出 Stage 0 骨架驾驶舱（guide/index.html），等我确认后再进入下一步，不要先写建模或 PCB 代码。
   ```
2. **Stage 1 外观比选（多方案画廊拍板）**：
   ```text
   PRD 确认没问题，进入 Stage 1：请给出 2–3 套风格不同的外观工业设计方案（含优缺点与打印耗时预估），写入 cockpit-manifest.json 的 concept_options 并重新编译驾驶舱，我对比拍板后再锁参建模。
   ```
3. **Stage 3–5 跨阶段新开会话接力（防上下文过长卡死）**：
   ```text
   请阅读根目录 AGENTS.md 以及 projects/<你的项目名>/ 下已有文件（prd.md、genome 与 guide/cockpit-manifest.json）。当前已完成【机械 3D 与 dfm_gate】，请继续推进【原理图与 2 层 PCB 并跑通 kicad_gate.py】，完成后重新编译驾驶舱。
   ```

## 第 3 步：6 阶段渐进式工程闭环（驾驶舱逐格点亮）

1. **Stage 0｜需求基线与骨架驾驶舱（Gate 0 人工签核）**：对齐使用场景、交互状态机（≤5 态）、MVP 做与不做边界，产出 `prd.md` 并立刻编译骨架版 `guide/index.html`（点亮 `S0`，右上角支持 `🌙 暗房 / ☀ 浅色` 切换）。
2. **Stage 1｜多外观工业设计方案比选（Gate 1 人工签核）**：写任何 CAD/PCB 代码前，先在驾驶舱的 `concept_options` 画廊里并排对比 2–3 套风格方案与制造权衡，拍板后再开工。
3. **Stage 2｜实测尺寸锁参与脚手架**：查阅 `catalog/seeed-cots/` 核定真实外形与接口净空，运行 `python3 scripts/init_project.py <slug> --title "<项目名>"` 生成标准目录并锁定参数。
4. **Stage 3｜分段机电软同源生成**：按 **3A 机械 3D（STL）→ 3B 原理图与 2 层 PCB → 3C 固件与 BOM** 顺序分段推进，每完成一段就刷新驾驶舱点亮对应视口。
5. **Stage 4｜真引擎硬门禁自检**：依次通过 `dfm_gate.py`（水密 + 0 干涉）、`kicad_gate.py`（原理图 ERC 0 错 + 原生铺铜 PCB DRC 0 错）与 `firmware_gate.py`（固件编译/单测）。
6. **Stage 5｜驾驶舱验收与实物制造**：在浏览器检视已全部点亮的 `guide/index.html`，下载制造包打印打样，按 G1–G5 验收单拍照记录并把实测公差回写知识库。

## 常见问题

- **为什么不建议让 AI 一轮聊完直接生成全部文件？** 硬件工程同时涉及 3D 几何、双层 PCB 布线与嵌入式固件。单次超长对话极易触发上下文压缩导致模型在 PCB 阶段循环报错或卡死；按 `S0 → S1 → 3A 机械 → 3B PCB → 3C 固件` 分步推进，并在长对话时**新开会话接力**，成功率与可控性都高得多（详见 [LSN-0027](../knowledge/lessons/LSN-0027-progressive-living-cockpit-and-multi-concept-id-workflow.md)）。
- **未安装 KiCad 9 能否使用？** 可以。Stage 0–2、外观画廊、3D STL 与几何防穿模校验均不依赖 KiCad；正式投板前再安装 KiCad 9 运行原生 DRC 与 Gerber 导出即可。
- **器件不在 `catalog/seeed-cots/` 里怎么办？** 遵循 [LSN-0018](../knowledge/lessons/LSN-0018-cots-module-dimension-and-cad-acquisition-pipeline.md)，先查官方 Wiki / Datasheet 核定三向尺寸、安装孔距与插座朝向并补录 YAML，杜绝估算尺寸。
- **如何确认仓库文档与链接健康？** 运行 `python3 scripts/validate_repo.py` 确认 0 错误。
