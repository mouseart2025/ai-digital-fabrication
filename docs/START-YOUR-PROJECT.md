# 3 分钟上手指南｜用本仓库开始你的科创项目

<p align="left">
  <strong>简体中文</strong> ｜ <a href="START-YOUR-PROJECT.en.md">English</a>
</p>

本仓库是一套遵循 Fab Academy 工程流程的开源数字制造底座，内置实测器件库（`catalog/seeed-cots/`）、一页纸 PRD 模板（`templates/project-prd-template.md`）、新项目脚手架（`scripts/init_project.py`）与自动化门禁体系。

## 第 1 步：本地获取仓库

将本仓库克隆到本地，并用你常用的 AI 编程或对话工具（Cursor、Claude Code、Gemini CLI、Windsurf 等）打开根目录（目录内已内置 `AGENTS.md` 等统一协作契约文件）。

- **必备环境**：Python 3.9+（核心生成器与校验脚本保持零第三方依赖）。
- **推荐选装**：[KiCad 9.0+](https://www.kicad.org/)（用于原生双面覆铜、0 错误 DRC、导出嘉立创 Gerber ZIP 与双面铜箔蓝图；未安装时也可完整跑完 PRD、概念草图与 3D 结构阶段）。

## 第 2 步：3 种典型开场方式

| 你的起点 | 建议向 AI 说明的内容 | 预期第一轮产出 |
|---|---|---|
| **A. 从零构思新项目（推荐）** | 说明你的产品想法（例如“桌面自动浇花器”）、手头设备，并要求先按 `templates/project-prd-template.md` 整理一页纸 PRD，确认后再出概念草图与框图 | 1 轮聚焦提问 → `prd.md` → 概念草图与供电/信号框图 |
| **B. 手头已有 Seeed 模块** | 列出你现有的 XIAO / Grove 模块与 3D 打印机，请 AI 结合 `catalog/seeed-cots/` 给出 2 个周末可完成的互动装置方案 | 2 个可行方向对比 → 选定后进入 Stage 0 PRD |
| **C. 二次改造机械含羞草** | 指定基于 `projects/01-fab-genome/` 的 Ø78mm 圆形底座，说明你想改造的花冠外观或触发方式 | 改动影响清单 → 新项目 PRD 与概念草图 |

## 第 3 步：6 阶段 Fab Academy 工程闭环

1. **Stage 0｜一页纸 PRD（Gate 0 人工签核）**：与 AI 对齐使用场景、交互状态机（≤5 态）、MVP 做与不做边界、尺寸与供电预算，产出 `projects/<slug>/prd.md`。
2. **Stage 1｜概念草图与系统框图（Gate 1 人工签核）**：写任何 CAD/PCB 代码前，先看多视角外观概念草图、分件装配思路与电源/信号框图，拍板后再开工。
3. **Stage 2｜实测尺寸与脚手架**：查阅 `catalog/seeed-cots/` 核定真实外形与接口净空，运行 `python3 scripts/init_project.py <slug> --title "<项目名>"` 生成标准目录并锁定 `constraints.yaml`。
4. **Stage 3｜机电软同源生成**：用 Python 参数化脚本单源生成水密 STL、激光 SVG、2 层 KiCad PCB、嵌入式固件与 1:1 BOM CSV。
5. **Stage 4｜真引擎硬门禁自检**：通过 STL 流形/防穿模校验与 KiCad 9 原生铺铜 + 0 错误 DRC + 双面蓝图导出。
6. **Stage 5｜交互驾驶舱与实物制造**：在浏览器检视 `guide/index.html`，下载 6 目录制造 ZIP 打印打样，按 G1–G5 验收单拍照记录并把实测公差回写知识库。

## 常见问题

- **未安装 KiCad 9 能否使用？** 可以。Stage 0–3、3D STL 与几何防穿模校验均不依赖 KiCad；正式投板前再安装 KiCad 9 运行原生 DRC 与 Gerber 导出即可。
- **器件不在 `catalog/seeed-cots/` 里怎么办？** 遵循 [LSN-0018](../knowledge/lessons/LSN-0018-cots-module-dimension-and-cad-acquisition-pipeline.md)，先查官方 Wiki / Datasheet 核定三向尺寸、安装孔距与插座朝向并补录 YAML，杜绝估算尺寸。
- **如何确认仓库文档与链接健康？** 运行 `python3 scripts/validate_repo.py` 确认 0 错误。
