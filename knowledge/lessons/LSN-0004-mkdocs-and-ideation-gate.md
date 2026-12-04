---
id: LSN-0004
title: 创意人工拍板门禁与 MkDocs 单源仓库 CI 部署避坑
type: lesson
source_experiments: []
source_projects: [01-fab-genome]
skills: [FA-00, AI-00, AI-03, AI-06]
applies_to_process: [project-management, ci-cd]
applies_to_hardware: [all]
applies_to_tools: [mkdocs, github-actions]
lifecycle: draft
evidence: E2
created: 2026-12-04
last_reused: 2026-12-04
supersedes: []
---

# LSN-0004｜创意人工拍板门禁与 MkDocs 单源仓库 CI 部署避坑

## 一句话经验

在启动任何新硬件项目时，必须先经过 1 次人工创意、难度分级与造型风格拍板（`Log 00`）再放手让 AI 自主迭代全栈设计；同时若采用单仓库根目录 `mkdocs.yml` 部署 GitHub Pages，必须在 CI 中将文档暂存到独立子目录 `docs/` 并补齐 `actions/configure-pages@v5`，避免 `docs_dir` 为父目录或 `site_dir` 嵌套报错。

## 来源与上下文

- 来源项目：[Log 00](../../projects/01-fab-genome/log/log-00-ideation-and-precedents.md)、[Log 01](../../projects/01-fab-genome/log/log-01-git-and-public-site.md)

## 预期与实际

- **节奏预期 vs 实际**：AI 早期在创意未定稿前就生成了占位工程规格，后来经人工叫停并按分阶段策略把“3D 打印 PCB 模组”留作 Project 02、首项目收敛为“机械含羞草”，效率反而更高。
- **MkDocs 部署预期 vs 实际**：直接配 `docs_dir: .` 与 `site_dir: site` 连续在 GitHub Actions 失败 3 次（先后命中 `exclude_docs` 链接冲突、`site_dir` 嵌套在 `docs_dir`、`docs_dir` 为配置文件父目录 3 个硬限制）；改为 CI 暂存至 `/tmp/mkdocs-build/docs` 后一次跑绿上线。

## 原始证据

- 仓库配置与上线日志：[mkdocs.yml](../../mkdocs.yml)、[Log 01](../../projects/01-fab-genome/log/log-01-git-and-public-site.md)
- 成功上线提交：`195c39f`

## 根因与替代解释

- **根因**：(1) AI 偏向立刻收敛到工程细节而跳过人类的目标权衡；(2) MkDocs 强制要求 `docs_dir` 是配置文件所在目录的子目录且不包含 `site_dir`。

## 修复与复测

- 固化为标准两步法启动流程（先 `Log 00` 人工拍板，再 AI 自主交付设计完成态），并在 `.github/workflows/deploy-docs.yml` 中固定使用 Python `shutil.copytree` 暂存构建。

## 可复用规则

1. **新项目启动铁律**：永远先用 1 轮轻对话完成“分阶段难度评估 + 先例拆解 + 造型/边界拍板”，拍板后再放手让 AI 一次性迭代交付设计完成态页面。
2. **MkDocs 单源仓库部署模板**：直接复用当前 `.github/workflows/deploy-docs.yml` 的暂存子目录构建模式，不再尝试 `docs_dir: .`。

## 适用与不适用条件

- 适用：所有采用“单 Git 仓库 + GitHub Pages 公开连载”的 Fab Academy / 硬件研发项目。

## 反模式

- **跳过人类创意拍板直接全栈生成**：极易产出精致但不是用户真正想造的“占位作品”。
- **把被 `exclude_docs` 排除的文件写成 Markdown 相对链接**：会触发 `mkdocs build --strict` 失败。

## 资产更新

- 流程与规范：[docs/PRD-v0.1.md](../../docs/PRD-v0.1.md)、[AGENTS.md](../../AGENTS.md)
- 复盘：[REVIEW-0001](../reviews/REVIEW-0001-project01-design-complete.md)

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-04 | 01-fab-genome | 首次沉淀 | GitHub Pages 已稳定绿灯部署 | — |

## 失效与替代

暂无失效记录。
