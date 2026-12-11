---
id: LSN-0029
title: "端到端全链路实测（test6）机械承载、内部约束、PCB/固件与交付包断链硬规律"
type: lesson
source_experiments: []
source_projects: ["03-knob-light-pomodoro (test6 external run)"]
skills: []
applies_to_process: [3d-printing, pcb-design, embedded, packaging]
applies_to_hardware: [xiao-esp32c3, ws2812b, ec11]
applies_to_tools: [manifold3d, kicad, platformio, fab_cockpit, package_gate]
lifecycle: draft
evidence: E1
created: 2026-12-10
last_reused: 2026-12-10
supersedes: []
---

# 端到端全链路实测（test6）机械承载、内部约束、PCB/固件与交付包断链硬规律

## 一句话经验

在完整跑通 Stage 0–5 的真实硬件项目（`03-knob-light-pomodoro`，41 条可执行 `log/pitfalls.yaml` 不变量）中，机械承载/卡口解耦、内部器件显式定位、紧固件轴向实咬合、真实板卡实体替代 AABB 探针、**装配插入路径扫掠无倒扣**、圆/条形 PCB 焊盘实几何边距、ESP32-C3 引脚避雷、C++ 宿主宏冲突与“解压后 ZIP 断链”是单靠常规单点门禁极易漏网的高发真坑，必须前置写进结构断言与交付收口门禁。

## 来源与上下文

- 来源：独立端到端沙盒全流程实测（`test6/03-knob-light-pomodoro`，Stage 0–5 全闭环，3 块 KiCad 9 PCB + 4 件 FDM STL + PlatformIO ESP32-C3 固件 + 249 项 C++ 宿主 SIL 测试 + 6 目录制造包，41/41 `log/check_pitfalls.py` 通过，并经人工剖面图交叉复核）。
- 证据级别：`E1`（数字仿真、KiCad 9 DRC/ERC、PlatformIO 真编译与宿主 SIL 实测，尚未完成实物 E3 打样）。

## 预期与实际

- **机械承载与卡口解耦（PIT-009 / PIT-010 / PIT-014 / PIT-015）**：仅用“整机零碰撞”无法发现上壳/透光柱缺乏重力承托面或卡点偏心悬空；剥掉卡点凸点后把上件沿 `-Z` 平移 `0.3 mm`，入口角与锁紧角都必须立即与独立承托台产生正接触体积，且承载面与防脱锁紧面不得共面。
- **内部子板/模组显式机械约束与紧固件实咬合（PIT-027 / PIT-040）**：仅校验“内部零件包络不撞外壁”会让竖立灯条板、小板或传感器在腔内悬空；更隐蔽的是“纸面螺钉”——实测曾出现灯条通孔（法向沿 X）与底座立柱竖直底孔（法向沿 Z）正交、BOM 里的 M2×4 螺钉沿孔轴向与底座实体交集为 `0.000 mm³` 的致命零咬合，而四向逃逸探针根本未测该螺钉。
- **真实板卡实体替代 AABB 探针与板卡参考 STL 隔离（PIT-039 / PIT-041）**：用实心外接 AABB 盒代替真实板卡做逃逸检测，掩盖了“顶盖导向槽按 3.2 mm 整包络开槽、但最高灯珠低于槽口导致 1.6 mm 裸板在槽内晃动 ±0.9 mm”的真实缺陷，同时还会与新加卡槽产生假碰撞。应从单源约束导出真实 PCB 参考 STL，单独存放于 `design/exports/boards/` 与制造包 `03-PCB/reference-models/`（与 `01-3D-Print-STLs` 严格隔离以防误切片打印），并在驾驶舱 `parts[]` 中以 `category: "pcb"` 呈现。
- **装配插入路径扫掠无倒扣（静态零干涉盲区）**：复核 `PIT-040` 新增的立柱顶部定位卡槽剖面时发现，卡槽位于主板上方（`z=4.6..6.2`）且内侧槽壁比主板 Ø5.4 避让孔边缘往里探出 `0.5 mm`（双侧对称形成 `1.0 mm` 倒扣）。由于最终装配态下主板与卡槽仅在 `z=4.6` 贴面接触，`static clash == 0.0000 mm³` 照常通过，但真装机时刚性 PCB 沿 `-Z` 根本无法套过两个内探卡槽——**静态零干涉绝不等价于可装配**。
- **圆板/窄条板焊盘实几何边距与 ESP32-C3 避雷（PIT-020 / PIT-021 / PIT-024）**：按器件中心算半径容易把外侧焊盘推出圆板/窄板边缘，必须按**真实焊盘外包络**计算距板边余量；XIAO ESP32-C3 的 `GPIO2/8/9` 为启动 Strapping 脚、`GPIO5` 属 ADC2 采样异常，选脚时应直接排除。
- **C++ 宿主 SIL 宏冲突（PIT-033）**：将状态枚举命名为 `OVERFLOW` 在 macOS/POSIX 宿主 `clang++` 编译时会与 `<math.h>` 宏直接冲突（命名空间挡不住预处理器宏），固件逻辑状态名应避开标准 C 数学/errno 宏（或加前缀如 `State::kOverflow`）。
- **单源真相漂移（PIT-019 / PIT-035 / PIT-036 / PIT-037）**：多轮改版后，`bom.csv`、`cockpit-manifest.json` 采购/文案、`context_volumes` 与终版 `constraints.yaml`/固件极易分裂（实测曾残留已取消的热熔螺母、旧灯条板尺寸及旧状态机描述）。
- **交付 ZIP 解压后相对路径全断（PIT-038）**：`guide/index.html` 在项目目录树里用 `../design/exports/...` 跑 `package_gate.py` 会 `PASS`，但打包进 6 目录制造 ZIP 后目录层级改变，解压到临时目录点击 20 条下载链接全部 404。

## 根因与替代解释

- 通用门禁偏向“静态单文件/静态最终姿态合规”（如 STL 水密、装配终态零重叠、原目录链接存在），对“跨部件力学路径”“紧固件轴向咬合”“装配插入扫掠路径”“跨文件参数漂移”与“打包后相对路径重映射”缺乏端到端闭环校验。

## 修复与复测

- 工具链直接加固（主仓 v0.8.6 已吸收）：
  - `tools/fab_gates/package_gate.py` 新增 `check_zip_bundle()`，直接接受 `.zip` 参数并解压到临时目录逐条校验所有内嵌 HTML 的相对链接。
  - `tools/fab_gates/firmware_gate.py` 自动探测 `~/.platformio/penv/bin/pio` 且默认禁止 `SKIPPED_NO_TOOLCHAIN` 静默放行。
  - `tools/fab_sch/build_schematic.py` 新增图框安全区防溢出校验、`A4 -> A3` 自动升格与副标题折行。
  - `tools/fab_wiring/render_wiring.py` 新增端点解析失败与 0 连线硬报错。
  - `tools/fab_cockpit/build_cockpit.py` v1.4.5 升级 `00`–`06` 统一章节序列、原生多板卡 `pcb.boards`、顶部待办横幅、400 KB 图片体积预算、Knolling 零件矩阵平铺包含 `CTX_VOLS`（板卡/COTS/紧固件）及原生 `pcb`（自制 PCB 板卡）分类。
- 契约同步：`AGENTS.md` Rule 2 / Rule 3 补入内部 COTS 显式机械约束、承载/锁紧分离、紧固件轴向实咬合、真实板卡实体替代 AABB 探针与装配插入路径扫掠无倒扣检查；Stage 5 补入 `bom.csv`/`constraints.yaml`/固件口径同步与 `package_gate.py <delivery.zip>` 解压实测。

## 可复用规则

1. **剥凸点重力探针**：对卡口/旋锁结构，剥离卡点凸点后将上件沿 `-Z` 下移 `0.3 mm`，入口角与锁紧角均须在承托台产生正接触体积；承托面与防脱锁紧面分离。
2. **内部器件约束清单与真实板卡实体探针**：每个内部 PCB/模组除零碰撞外，必须记录其 X/Y/Z 定位特征（槽/柱/螺钉/卡扣），禁止腔内悬空；逃逸与配合探针须使用含器件/裸板台阶的**真实板卡实体**而非实心 AABB 盒，板卡参考 STL 单独归档于 `03-PCB/reference-models/` 不混入 `01-3D-Print-STLs`。
3. **BOM 紧固件轴向实咬合**：BOM 中每颗声明的螺钉必须沿其真实安装孔轴向构建圆柱扫掠体，断言与目标实体交集体积 `> 0`（杜绝孔轴正交或空转假螺钉）。
4. **装配插入路径扫掠无倒扣**：仅静态终态零干涉不够——对所有需按序套入/落座的刚性件（尤其是穿过底座立柱的 PCB 与卡入壳体的盖板），必须沿其装配插入轴做扫掠/分步平移干涉检查，确保上方凸台或卡槽不形成阻挡装配的倒扣。
5. **打包后原地解压复检**：凡生成制造交付 ZIP，必须运行 `python3 tools/fab_gates/package_gate.py <delivery.zip>` 确认解压后 0 断链。
6. **收口单源对账**：Stage 5 打包前逐项核对 `constraints.yaml`、`bom.csv`、`cockpit-manifest.json`（含 `hardware_items`、`context_volumes`、交互文案）与固件状态机口径 100% 一致。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-10 | `03-knob-light-pomodoro (test6)` | 首次全链路实测（Stage 0–5） | 41/41 门禁通过 + 剖面复核抓出装配倒扣，已回流主仓 v0.8.6 | 补入 PIT-039/040/041 与装配插入路径扫掠规则 |
