---
id: LSN-0023
title: 高面数 STL 驾驶舱渲染禁止隔面抽稀与 MkDocs 双语链接规范
type: lesson
source_experiments: []
source_projects:
  - evals/fab-academy-shadow/runs/pilot-07-smart-planter
  - evals/fab-academy-shadow/runs/pilot-06-voice-hub
skills: [FA-01, FA-02, FA-05, FA-14]
applies_to_process: [mechanical-design, documentation, system-integration]
applies_to_hardware: []
applies_to_tools: [python3, webgl, mkdocs]
lifecycle: draft
evidence: E2
created: 2026-12-10
last_reused: 2026-12-10
supersedes: []
---

# LSN-0023｜高面数 STL 驾驶舱渲染禁止隔面抽稀与 MkDocs 双语链接规范

## 一句话经验

**在 WebGL 3D 驾驶舱中，绝对禁止通过步长跳采样（`for i in range(0, n_tris, step)`）压缩高面数 STL——步长变为 2 会直接丢弃 50% 三角形，把水密外壳撕成对角线破洞；正确做法是 100% 保留全部三角形并改为前端 JS 实时计算面法线（体积反降 23%–50%）。同时，MkDocs 站内双语切换必须使用标准 Markdown 相对链接，严禁用原生 HTML `<a href="...en.md">` 导致目录路由 404。**

## 来源与上下文

- 实战来源：Wave 4 `pilot-07-smart-planter` 视觉验收与 GitHub Pages 双语文档上线实测：
  1. **高面数 STL 隔面抽稀撕裂 Bug（[tools/fab_cockpit/build_cockpit.py](../../tools/fab_cockpit/build_cockpit.py)）**：
     - 现象：`pilot-07` 的蓝色干区电子塔 `electronics-tower.stl` 经独立拓扑检查为 `10,496` 面、`open_edges=0`、`wind_bad=0` 的完美水密实体，但在浏览器 3D 驾驶舱中却呈现满屏对角线破洞与柱面竖条撕裂。
     - 根因：旧版 `build_cockpit.py` 的 `_load_binary_stl_webgl(max_tris=8000)` 用 `step = (n_tris + 7999) // 8000` 做隔面抽稀；当单个 STL 超过 8,000 面时 `step=2`，把每个矩形面的两片三角形生生砍掉一片。
     - 修复：移除隔面跳采样，100% 输出全部有效三角形；同时删除 JSON 中的 `nrm_b64` 字段，改为前端 WebGL 初始化时由 `computeFlatNormals(pos)` 从顶点即时计算面法线。重编 `pilot-07` 后，25,394 个面完整实心渲染，且单文件 HTML 体积反而从 `3.12 MB` 降至 `2.40 MB`（`-23%`）。
  2. **MkDocs 原生 HTML 链接不重写 `.md` 路径（[docs/DEMO-GUIDE-for-teachers.md](../../docs/DEMO-GUIDE-for-teachers.md)）**：
     - 现象：在线访问 `/docs/DEMO-GUIDE-for-teachers/` 点击右上角 `English` 报 404。
     - 根因：MkDocs 启用目录式 URL（`use_directory_urls: true`）时，仅自动将标准 Markdown 链接（指向同目录 `.en.md`）重写为 `../<slug>.en/`，**不会重写原生 HTML `<a href="...md">` 标签**。
     - 修复：将全站 8 个双语 Markdown 文档的语言切换栏统一改为标准 Markdown 语法。

## 三条可执行工程规范

1. **三角网格严禁步长抽稀**：任何 STL → WebGL / 渲染器导入脚本必须 100% 保留完整三角面片；若需减体积，优先采用去冗余法线（前端现算）、顶点索引量化或专业边折叠简化（QEM），严禁 `range(0, n, step)` 丢面。
2. **肉眼视觉验收不可替代**：即便 `stl_gate.py` 报 `open_edges=0`，仍必须打开编译后的 `guide/index.html`（或渲染 PNG）目视检查 3D 渲染实体是否完整无破面。
3. **跨平台文档链接规范**：同时发布到 GitHub 与 MkDocs 的 Markdown 文件，站内相对跳转一律使用标准 Markdown 相对链接语法，禁止写裸 HTML `<a href="...md">`。

## 适用与不适用条件

- 适用：本仓库所有 `build_cockpit.py` 生成的离线 3D 驾驶舱与全部 MkDocs / GitHub Pages 双语文档。
- 不适用：外部绝对 `https://` URL（不受 MkDocs 相对 `.md` 路径重写影响）。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-10 | `pilot-07` 3D 破面修复与全站双语文档修复 | 高面数 STL（>8000 tris）+ MkDocs 双语站点 | 破面彻底消除、HTML 缩小 23%、双语路由全部恢复正常 | 首次归档并固化进 `build_cockpit.py` |
