---
id: LOG-01
title: Log 01｜仓库治理、自动化校验与 GitHub Pages 公开站上线
project: 01-fab-genome
fab_modules: [FA-00]
ai_crosscutting: [AI-03, AI-08, AI-09]
status: in-progress
evidence: E2
date: 2026-12-04
---

# Log 01｜仓库治理、自动化校验与 GitHub Pages 公开站上线

> **本节一句话总结：** 按照 Fab Academy *Project Management* 的要求，将本地知识库、前沿研究与实战过程日志统一为单一 Git 仓库，配置零依赖自动校验与 MkDocs Material 静态站，实现“写 Markdown 即自动质检并发布到 GitHub Pages”。

## 1. 本节目标与想法

- **对应 Fab Academy 模块与验收要求**：`FA-00` Project Management（搭建版本控制、公开过程文档站、明确文件卫生与开源复现规则）。
- **核心工程问题**：如何避免“研究知识库”和“公开过程日志”维护两套重复文档？
- **采用方案**：**Single Source of Truth（单一事实源）**——所有文档统一使用标准 Markdown 存放在同一仓库，通过 `mkdocs.yml`（`docs_dir: .`）直接渲染对外网站，并由 GitHub Actions 在每次推送时自动检查死链、元数据规范和证据门禁。

## 2. 仓库架构与自动化流程设计

- **文档站引擎**：`MkDocs Material`（支持中文全文搜索、深浅模式切换、代码一键复制、以及直接挂载源码和 JSON Schema 供读者下载）。
- **双轨 CI 门禁**：
  1. [validate.yml](../../../.github/workflows/validate.yml)：每次 `push` / `pull_request` 自动运行 `scripts/validate_repo.py`（检查相对路径断链、YAML Frontmatter 必填字段与枚举、以及 `E2`/`E3` 必须附本地证据链接的红线）与 `validate_genome.py`。
  2. [deploy-docs.yml](../../../.github/workflows/deploy-docs.yml)：每次推送到 `main` 自动执行 `mkdocs build --strict` 并部署到 GitHub Pages。
- **媒体文件卫生约定**：每章图片放入同级 `assets/` 目录，统一压缩为 JPG/WebP（单张建议 < 300 KB，宽约 1200 px）；演示视频采用外链或高压缩短视频，避免 Git 仓库体积膨胀。

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| 仓库瘦身与契约化 | 审视初始 14 份规划文档的冗余与机器可读性缺口 | 合并 `research-note` 与 `resource-card`、新增 `AGENTS.md`、`context/lab-profile.md` 与 `validate_repo.py` | 全部采纳，并明确以 Fab Academy 节奏对外连载 |
| 公开站与 CI 搭建 | 生成 MkDocs Material 配置与 GitHub Actions 双工作流 | 产出 `mkdocs.yml`、`requirements-docs.txt`、`validate.yml`、`deploy-docs.yml` 与 `templates/build-log.md` | 修正 `exclude_docs` 以避免 `mkdocs build --strict` 拦截源码/JSON 链接 |

## 4. 验证与踩坑记录

- **本地校验结果**：运行 `python3 scripts/validate_repo.py` 与 `python3 projects/01-fab-genome/generators/validate_genome.py` 均 0 errors / 0 warnings 通过。
- **提前规避的一个坑**：初版 `mkdocs.yml` 曾把 `**/*.json` 和 `**/*.py` 放进 `exclude_docs`，但在 `mkdocs build --strict` 模式下会导致正文指向 `platform-v0.1.json` 和 `validate_genome.py` 的相对链接报错。已改为仅排除 `.git/`、`.github/`、`site/` 等非内容目录，同时让读者可以直接从网站查看源文件。
- **待上线核验**：推送至 GitHub 并开启 GitHub Pages 后，在此补充线上公网 URL 与首次 Actions 绿灯截图。

## 5. 可复现源文件清单

- 公开站配置：[mkdocs.yml](../../../mkdocs.yml)
- 文档站依赖：[requirements-docs.txt](../../../requirements-docs.txt)
- 仓库校验脚本：[scripts/validate_repo.py](../../../scripts/validate_repo.py)
- AI 协作操作契约：[AGENTS.md](../../../AGENTS.md)
- CI 校验工作流：[validate.yml](../../../.github/workflows/validate.yml)
- Pages 部署工作流：[deploy-docs.yml](../../../.github/workflows/deploy-docs.yml)

## 6. 本节沉淀（反哺技能树与知识库）

- **把文档纪律变成 CI 门禁**：与其靠人工记住“不能无证据升级 E2/E3”或“改路径后同步所有文档”，不如在 `Log 01` 就把零依赖校验脚本挂进 GitHub Actions，后续每一篇日志和实验都能自动守住底线。
