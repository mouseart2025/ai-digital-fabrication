---
id: RES-0026
title: "离线 WebGL 驾驶舱无头视觉回归判据与 image_to_3d / laser_slicer 适配器桥接边界调研"
type: guide
url: https://argos-ci.com/blog/playwright-screenshots-differ-macos-linux
lifecycle: triaged
evidence: E1
last_verified: 2026-12-22
---

# RES-0026｜离线 WebGL 驾驶舱无头视觉回归判据与 `image_to_3d` / `laser_slicer` 适配器桥接边界调研

## 1. 调研背景与核心结论

在完成 Batch 1–3 后，`ai-digital-fabrication` 已拥有 8 个可选适配器清单（`tools/adapters/*/adapter.json`），其中 6 个具备可执行 `bridge.py`（`slicer_cli`、`easyeda_cli`、`ngspice_cli`、`vpype_cli`、`sculta_cli`、`freerouting_cli`），仅余 `image_to_3d` 与 `laser_slicer` 尚未补齐可执行桥接；同时，驾驶舱门禁（`cockpit_gate.py` + `visual_gate.py`）目前以静态源码检查和纯 Python PNG 方差为主，尚未形成可自动发现“WebGL 首帧白屏、暗/浅色文字对比度失效、浮动 HUD 遮挡或按钮截断”的无头浏览器视觉回归闭环（对应 `knowledge/research-queue.md` 中的 `Q-0014`）。

围绕 **Playwright 离线 WebGL 视觉回归抗脆性设计** 与 **`image_to_3d` / `laser_slicer` 许可证与几何清洗边界** 完成调研后，核心结论如下：

1. **禁止采用跨操作系统黄金 PNG 像素比对（`toHaveScreenshot`）作为主门禁，改用“确定性 DOM + WebGL 就绪 + 像素方差”六项不变量**：2026 年 10 月 Argos CI 在 Playwright 1.63 上的实测表明，即便自托管字体并加 `--font-render-hinting=none`，macOS 与 Linux 渲染同一页面仍相差 **≥ 1,907 像素**（系统字体下高达 **> 37,000 像素**）。对本仓库这种同时在开发者 macOS 与 GitHub Linux Runner 上运行的零 CDN 离线驾驶舱，黄金像素 Diff 必然高频误报；正确解法是在 Playwright 无头 Chromium（SwiftShader 软光栅 WebGL）中校验 **6 项确定性不变量**（零运行时 JS 报错、WebGL 画布非白屏方差、零水平溢出与按钮截断、HUD 面板零互相重叠、暗/浅色主题 WCAG 对比度达标、运动学滑块交互无崩溃），且在未安装 Playwright 的机器上优雅返回 `SKIPPED_NO_PLAYWRIGHT`，不破坏零依赖核心。
2. **`image_to_3d` 桥接器必须严守“子进程/BYOK 隔离 + 单位立方体网格归一化交接”边界**：TripoSR（MIT，~6 GB 显存）与 Hunyuan3D 2.1（社区协议含 MAU 与地域限制，10–29 GB 显存）及商业 CLI（Tripo/Meshy）许可证与硬件差异极大，且生成网格普遍位于 `[-1, 1]` 归一化单位立方体、缺少真实毫米尺寸与水密壁厚。`tools/adapters/image_to_3d/bridge.py` 仅做只读探针、子进程外调、基础 STL 尺度/包围盒体检，以及向 `tools/fab_cad/organic_shell.py`（参数化缩放 + SDF 水密抽壳 + 承插口）的清晰交接，无 CLI 时优雅回退至 `organic_shell.py` 纯 NumPy SDF。
3. **`laser_slicer` 桥接器必须严守“AGPL-3.0 子进程隔离 + `laser_gate.py` 二次真几何裁决”边界**：`marcelfarres/lamina` 为 **AGPL-3.0** 许可证（基于 `trimesh` 截面 + `shapely` 多边形生成 waffle / stacked / radial / curve / folded 切片 SVG/DXF）。`tools/adapters/laser_slicer/bridge.py` 严禁进程内 `import lamina`，只通过外部 `lamina` CLI 子进程交换 `.stl` → `.svg`/`.dxf`，并强制将产出交由 `tools/fab_gates/laser_gate.py` 校验真几何合法性；无 `lamina` 时优雅回退至 `tools/fab_cad/laser_primitives.py`。

---

## 2. 专题一：离线 WebGL 驾驶舱零脆弱性视觉回归判据

### 2.1 为什么不选跨平台像素 Diff

| 维度 | 传统黄金截图 Diff（`toHaveScreenshot`） | 结构化不变量 + 像素方差（推荐） |
|---|---|---|
| macOS vs Linux 跨端一致性 | 极差（字体光栅/抗锯齿差异 ≥ 1,907 px，系统字体 > 37,000 px） | **100% 一致**（基于 DOM 几何、计算样式与像素标准差，无跨平台噪点） |
| 维护成本 | 每次微调文案或换 Docker 镜像都要重拍基线 PNG | 零基线 PNG 提交，Git 仓库无二进制膨胀 |
| 真实缺陷检出率 | 高（但淹没在大量假阳性中） | 精准覆盖硬件驾驶舱最致命的 6 类真实故障（白屏、遮挡、截断、对比度、JS 报错、滑块崩溃） |

### 2.2 无头 WebGL 启动参数与六项确定性不变量（`V1–V6`）

- **统一无头 Chromium 启动参数**（与 `visual_gate.py` 保持一致）：
  `--headless=new --use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --enable-webgl --ignore-gpu-blocklist`
- **六项必检不变量**（由 `tools/fab_gates/cockpit_visual_regression.py` 执行）：
  1. **`V1_CONSOLE_CLEAN`（零应用级报错）**：监听 `pageerror` 与 `console.error`，过滤已知无头 SwiftShader/WebGL 驱动提示（如 `WEBGL_debug_renderer_info`），其余任何未捕获 JS/Three.js 异常直接 `FAIL`。
  2. **`V2_WEBGL_NONBLANK`（WebGL 首帧非白屏/黑屏）**：确认 `<canvas>` 存在且尺寸 `>= 300 × 200 px`，`getContext('webgl2') || getContext('webgl')` 非空（或 Three.js 已渲染），并对整页及画布截图跑纯 Python `_analyze_png_nonblank()` 断言像素标准差 `std_dev > 3.0`。
  3. **`V3_NO_OVERFLOW_CLIPPING`（零横向溢出与按钮截断）**：校验 `document.documentElement.scrollWidth <= window.innerWidth + 2`，并抽查所有可见 `<button>` / `.tab-btn` / `.pill`，确保无严重文字溢出（`scrollWidth <= clientWidth + 4`）或高度塌陷。
  4. **`V4_HUD_NO_COLLISION`（浮动 HUD 零互相遮挡）**：读取可见浮动面板（`.hud-stack > *`、`.kinematics-panel`、顶栏/底栏控制区）的 `getBoundingClientRect()`，检测任意两个独立面板之间是否发生非嵌套重叠（重叠面积 > 16 px² 即报 `FAIL`），并确认关键按钮均落在视口范围内。
  5. **`V5_THEME_CONTRAST`（暗/浅色主题 WCAG 对比度）**：遍历主要标题、正文与按钮的计算样式 `color` 与实际有效背景色（向上穿透透明父元素），计算 WCAG 2.1 相对亮度对比度（`>= 4.5` 正文 / `>= 3.0` 大字与控件）；若页面提供主题切换按钮，则自动切换主题后再复检一次。
  6. **`V6_KINEMATICS_SMOKE`（运动学滑块冒烟）**：若页面存在运动学滑块（`input[type="range"]`），模拟拖动至中位与极值并触发 `input` 事件，断言零新增 JS 报错且画布持续存活。

### 2.3 与现有门禁的分层关系

- **零依赖基线层（不变）**：`cockpit_gate.py` 与 `visual_gate.py` 保持纯 Python 3.9+ stdlib，继续在 `check_release.py` 中 100% 必跑。
- **可选浏览器回归层（新增）**：`tools/fab_gates/cockpit_visual_regression.py` 支持 `--html <file>` 或 `--audit-showcases`；若本机已安装 Python `playwright`（及 Chromium），执行完整 `V1–V6` 巡检；若未安装，则明确返回 `SKIPPED_NO_PLAYWRIGHT` 与安装命令（`pip install playwright && playwright install chromium`），不误报 `PASS` 也不阻断纯 Python 环境。

---

## 3. 专题二：`image_to_3d` 与 `laser_slicer` 适配器桥接规范

完成以下两项桥接后，仓库全部 **8/8 可选适配器**将 100% 具备可执行 `bridge.py` + `SKILL.md` + `adapter.json`：

### 3.1 `tools/adapters/image_to_3d/bridge.py`

- **探针逻辑**：只读检查 `IMAGE_TO_3D_CLI`、`hunyuan3d-cli`、`tripo-cli`、`meshy-cli`，以及 BYOK 环境变量（`TRIPO_API_KEY`、`MESHY_API_KEY`、`HUNYUAN3D_ENDPOINT`）。
- **执行与写保护**：
  - 遵循 `read_only_default=True`：向工作区写入生成网格文件必须显式传入 `allow_write=True`。
  - 通过子进程调用外部 CLI 生成 `.stl`/`.obj`，记录 JSONL 审计日志。
  - **纯标准库 STL 体检（Mesh Hygiene）**：生成后自动解析二进制/ASCII STL 统计三角面数与原始包围盒（`bbox_mm`），若检测到单位立方体尺度（最大边 `< 5.0`），在返回结果中自动给出 `recommended_scale_to_target` 与交接 `tools/fab_cad/organic_shell.py` 的参数建议。
- **优雅降级**：无 CLI 时返回 `fallback_used: true`，指向 `tools/fab_cad/organic_shell.py`。

### 3.2 `tools/adapters/laser_slicer/bridge.py`

- **许可证隔离红线**：`lamina` 为 **AGPL-3.0**，严禁 `import lamina`；仅通过外部子进程（`LAMINA_CLI` / `LASER_SLICER_CLI` / PATH / `~/.local/bin/lamina`）以文件契约 `.stl` → `.svg`/`.dxf` 调用。
- **支持切片模式与参数校验**：白名单校验 `mode in {"waffle", "stacked", "radial", "curve", "folded"}`、`thickness_mm > 0`、`kerf_mm >= 0`；强制 `read_only_default=True` 写保护与 JSONL 审计日志。
- **优雅降级**：无 `lamina` 时返回 `fallback_used: true`，指向 `tools/fab_cad/laser_primitives.py`（Track C 纯 Python 华夫格/插槽/盒体原语）。

---

## 4. 参考来源（已核验）

- Argos CI — Why Playwright Screenshots Differ Between macOS, Linux and Docker（Playwright 1.63 实测，2026-10-20）：`https://argos-ci.com/blog/playwright-screenshots-differ-macos-linux`
- TestQuality — Playwright Visual Regression: Baselines, Flake & CI Guide 2026（2026-05-08）：`https://testquality.com/playwright-visual-regression-guide/`
- ContextQA — Playwright Visual Regression Testing Without Flaky Tests：`https://contextqa.com/blog/playwright-visual-regression-testing-screenshot-comparison/`
- LobeHub Skills — Three.js / WebGL Headless Browser Testing Best Practices（2026-12-18）：`https://lobehub.com/zh/skills/ramihollings-mr.technology-qa-browser-testing?activeTab=resources`
- `marcelfarres/lamina` — Open-Source Slicer for Fusion 360 Alternative（AGPL-3.0, trimesh → shapely → SVG/DXF）：`https://github.com/marcelfarres/lamina`
- TripoSR vs Hunyuan3D (2026) — VRAM, Speed & License Comparison（2026-08-15）：`https://triposr.org/blog/triposr-vs-hunyuan3d`
- Hunyuan3D-2.1 `surface_loaders.py` — Unit-Cube Mesh Normalization Reference：`https://huggingface.co/spaces/ivanfioravanti/Hunyuan3D-2.1/blob/main/hy3dshape/hy3dshape/surface_loaders.py`
- 内部前置调研与规范：`research/RES-0019-agent-toolbox-ecosystem-and-adapter-architecture.md`、`research/RES-0020-ai-wow-id-and-hybrid-organic-shell-pipeline.md`、`research/RES-0023-render-to-3d-to-laser-slicer-landscape.md`

---

## 5. Batch 4 工程落地拆分计划（经确认后编码）

1. **Part A — 补齐 `tools/adapters/image_to_3d/bridge.py` + `tools/adapters/laser_slicer/bridge.py`**：
   - 使全部 **8/8 可选适配器** 100% 具备可执行子进程桥接、写保护、JSONL 审计、STL 体检/切片模式校验与优雅降级；配套单元测试。
2. **Part B — 离线 WebGL 驾驶舱视觉回归门禁（`tools/fab_gates/cockpit_visual_regression.py`）**：
   - 实现 `V1–V6` 确定性视觉不变量（Playwright 无头 Chromium + SwiftShader WebGL + WCAG 对比度 + HUD 重叠检测 + 滑块冒烟 + 纯 Python 非白屏方差），无 Playwright 时返回 `SKIPPED_NO_PLAYWRIGHT`；配套单元测试与纯逻辑离线验证。
