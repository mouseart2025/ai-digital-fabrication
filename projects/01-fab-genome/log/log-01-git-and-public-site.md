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
  1. `.github/workflows/validate.yml`：每次 `push` / `pull_request` 自动运行 `scripts/validate_repo.py`（检查相对路径断链、YAML Frontmatter 必填字段与枚举、以及 `E2`/`E3` 必须附本地证据链接的红线）与 `validate_genome.py`。
  2. `.github/workflows/deploy-docs.yml`：每次推送到 `main` 自动执行 `mkdocs build --strict` 并部署到 GitHub Pages。
- **媒体文件卫生约定**：每章图片放入同级 `assets/` 目录，统一压缩为 JPG/WebP（单张建议 < 300 KB，宽约 1200 px）；演示视频采用外链或高压缩短视频，避免 Git 仓库体积膨胀。

## 3. AI 协作实录

| 环节 | 交给 AI 的任务与上下文 | AI 产出 | 人工审核与修改（采纳／改写／否决） |
|---|---|---|---|
| 仓库瘦身与契约化 | 审视初始 14 份规划文档的冗余与机器可读性缺口 | 合并 `research-note` 与 `resource-card`、新增 `AGENTS.md`、`context/lab-profile.md` 与 `validate_repo.py` | 全部采纳，并明确以 Fab Academy 节奏对外连载 |
| 公开站与 CI 搭建 | 生成 MkDocs Material 配置与 GitHub Actions 双工作流 | 产出 `mkdocs.yml`、`requirements-docs.txt`、`validate.yml`、`deploy-docs.yml` 与 `templates/build-log.md` | 修复 `mkdocs build --strict` 排除目录链接冲突，并补齐 `actions/configure-pages@v5` |

## 4. 验证与踩坑记录

- **首次推送实测（Commit `2273c85`）**：
  - `Validate Repository & Genomes` #1 在 10 秒内通过。
  - `Deploy MkDocs to GitHub Pages` #1 失败，排查发现两个原因：(1) 本文件正文中存在指向 `.github/workflows/*.yml` 和 `requirements-docs.txt` 的相对链接，而这两个路径在 `mkdocs.yml` 的 `exclude_docs` 中，导致 `mkdocs build --strict` 报错；(2) `deploy-docs.yml` 缺少 `actions/configure-pages@v5` 步骤。
- **修复方案**：将 `.github/workflows/*.yml` 和 `requirements-docs.txt` 改为行内路径文本，并在 `deploy-docs.yml` 中补齐 `actions/configure-pages@v5`。

## 5. 可复现源文件清单

- 公开站配置：[mkdocs.yml](../../../mkdocs.yml)
- 仓库校验脚本：[scripts/validate_repo.py](../../../scripts/validate_repo.py)
- AI 协作操作契约：[AGENTS.md](../../../AGENTS.md)
- 文档站依赖与 CI 工作流（仓库内路径）：`requirements-docs.txt`、`.github/workflows/validate.yml`、`.github/workflows/deploy-docs.yml`

## 6. 本节沉淀（反哺技能树与知识库）

- **把文档纪律变成 CI 门禁**：与其靠人工记住“不能无证据升级 E2/E3”或“改路径后同步所有文档”，不如在 `Log 01` 就把零依赖校验脚本挂进 GitHub Actions，后续每一篇日志和实验都能自动守住底线。
- **MkDocs `--strict` 避坑**：凡是被 `exclude_docs` 排除的文件（如 `.github/`、`.gitignore`），正文里只能用行内代码提及路径，不能写 Markdown 相对链接。
