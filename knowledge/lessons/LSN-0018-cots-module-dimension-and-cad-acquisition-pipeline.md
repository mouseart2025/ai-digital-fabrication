---
id: LSN-0018
title: 外购产品模块结构尺寸与 3D 模型获取知识管线（杜绝脑补尺寸）
type: lesson
source_experiments: []
source_projects: [projects/01-fab-genome]
skills: [AI-00, FA-01, FA-05, FA-11, FA-14]
applies_to_process: [mechanical-design, 3d-printing, system-integration, dfma]
applies_to_hardware: [grove-modules, grove-servo, emax-es08a, 1218-n20, vl53l0x]
applies_to_tools: [python3, threejs, web-search]
lifecycle: draft
evidence: E1
created: 2026-12-06
last_reused: 2026-12-06
supersedes: []
---

# LSN-0018｜外购产品模块结构尺寸与 3D 模型获取知识管线（杜绝脑补尺寸）

## 一句话经验

**在没有拿到官方 Wiki 机械图、Datasheet 轮廓尺寸或原厂 STEP/DXF 模型前，严禁开始任何外购模块的支架、腔体或安装孔建模。** AI 对外购件“凭印象估算长宽深与法兰位置”，必然导致“打印件装不进去、螺孔根本不存在或孔距错位、3D 假模型掩盖穿壳冲突”。必须把**官方结构尺寸与模型获取 5 步管线**固化为所有硬件项目建模前的前置动作。

## 来源与上下文

- 实战来源：`projects/01-fab-genome` 在 v0.9.6 → v0.9.9 制造前审计中连续暴露的两轮外购模块尺寸事故：
  1. **v0.9.7 腔体偏紧事故**：未核查官方 Datasheet 前，前端双传感支架仅做了 `20 × 12 mm`（实际两块 Grove 模块各为 `20.0 × 20.0 mm`，总宽需 `> 40 mm`）；路线 A 舵机腔净宽 `10.8 mm`（实际 `11.5 mm`）；路线 B `1218-N20` 腔净宽 `9.8 mm`（实际 `12.0 mm`）。
  2. **v0.9.9 安装孔缺失与舵机法兰失真事故**：通过检索 [Seeed Grove System Wiki](https://wiki.seeedstudio.com/Grove_System/) 与 [Seeed Grove - Servo Wiki](https://wiki.seeedstudio.com/Grove-Servo/) 发现：
     - **Grove 1×1 模块**：标准方板 `20.0 × 20.0 mm`，内置 **2 颗 `Ø2.1 mm`（M2）安装孔，精确孔距 `20.0 mm`**（原支架完全没做 M2 螺孔，只能靠卡槽硬塞）；
     - **Grove-Servo（同款 EMAX ES08A II）**：官方标称 **`32 × 11.5 × 24 mm`**（主壳 `23.0 × 11.5 × 20.0 mm` + 轴台 `4.0 mm`，**双侧 32.0 mm 安装法兰位于正面轴台后方仅 `4.2 mm` 处**，两颗 M2 螺孔中心距 **`27.50 mm`**，输出轴距壳端 `5.8 mm`）。而此前 3D 预览将壳深压缩为 `16.5 mm` 且把法兰错画在尾部，直接掩盖了真实 `20.0 mm` 深壳体在弯曲陶钵内的净距风险。
- 关联规则：[LSN-0009](LSN-0009-limit-switch-and-homing-envelope.md)、[LSN-0015](LSN-0015-real-stl-mesh-collision-and-tool-access-gates.md)、[LSN-0017](LSN-0017-cockpit-delivery-qa-and-manufacturing-standards.md)。

## 预期与实际

- 预期：知道模块大类名称（如“9g 舵机”“Grove 传感器”）就能按常规经验预留安装空间。
- 实际：不同厂商、不同生态的同类器件在**法兰位置、轴偏心、板厚、接插件出线方向、固定孔距**上差异极大。仅靠大类经验画出来的支架，轻则缺少螺丝安装孔无法固定，重则壳体深度/宽度直接碰撞或被邻近立柱堵死螺孔。

## 标准知识管线：外购模块结构尺寸与模型获取 5 步法（COTS-CAD Pipeline）

凡在项目中引入任何外购标准件（传感器、执行器、开发板、开关、接插件、光学镜片），在编写 `generate_3d_stl.py` 或 `guide/index.html` 之前，必须按顺序完成以下 5 步，并产出可追溯的尺寸记录：

### Step 1｜官方原始文档检索（Wiki / Datasheet / 机械图纸优先）

必须优先检索并读取产品官方页面（如 `wiki.seeedstudio.com`、原厂 Datasheet PDF、官方商城规格表），强制提取 **6 项核心机械事实**（缺一不可，缺失项必须显式标为 `待实测/待补充`）：

1. **三向总包络（L × W × H）与主体轮廓**：区分“仅主体壳/PCB”与“含轴台/耳片/插头”的尺寸；
2. **安装孔直径与精确中心距（Pitch）**：例如 Grove `1×1` 为 `Ø2.1 mm @ 20.0 mm`，EMAX ES08A II 为 `Ø2.0 mm @ 27.50 mm`；
3. **安装法兰/凸耳偏移（Flange Offset）**：明确安装面相对前端面或后端面的准确距离（例如 ES08A 法兰距正面 `4.2 mm`，而非位于尾部）；
4. **关键特征偏心（Axis / Lens Offset）**：输出轴、光学发射窗、敏感面中心到板边/壳边的精确偏移量（例如 ES08A 轴距顶端 `5.8 mm`）；
5. **板外接插件朝向与尾隙（Connector & Cable Tail Clearance）**：明确插座在正面还是背面、垂直还是水平出线，以及插头插入后的最小让位深度（如 Grove 支架中部必须镂空 `Z=27..43 mm` 让位背面 HY2.0 插头）；
6. **运动或装配工具包络**：舵机摇臂旋转半径、螺丝刀垂直拧入通道。

### Step 2｜官方 2D/3D CAD 与封装文件优先获取（STEP / DXF / Eagle / KiCad）

- 若官方 Wiki、GitHub 或资源页提供 **Mechanical Drawing ZIP、STEP/IGES 模型、DXF 轮廓或 Eagle/KiCad Footprint**，优先直接下载并读取精确轮廓与孔坐标，**严禁用目测估计替代已有 CAD 数据**。
- 对开源硬件生态（如 Seeed Grove、XIAO、Qwiic/STEMMA QT），应把生态标准尺寸（如 `20×20 mm`、`20×40 mm`、拼图缺口与孔距）沉淀为项目级公共参数或模板，跨项目复用。

### Step 3｜原厂同款代工型号交叉验证（Cross-Reference）

- 当套件商 Wiki 只给出总包络而省略局部机械尺寸时（例如 `Grove-Servo` 页面只写 `32×11.5×24 mm` 却未写法兰偏移与孔距），必须追查文档中标注的**原厂本体型号**（如页面明确指出同款为 `EMAX 9g ES08A`），继续检索原厂机械图纸补全法兰高度、轴偏心与孔距。

### Step 4｜单源参数注释固化 + 3D 预览 1:1 真实建模

- 将核实后的官方参数、来源 URL 与 FDM 打印公差（内腔单边 `+0.25~0.5 mm`，通孔按 `标称+0.1~0.2 mm`）写入生成器函数 docstring（或项目参数文件）。
- **WebGL 3D 预览（如 `guide/index.html`）必须 1:1 使用核实后的真实三维尺寸与真实螺孔**——严禁为了在视觉上“塞进去”而擅自压扁模型深度、省略法兰或用实心无孔方块代替，否则 3D 审查会完全失真。

### Step 5｜Gate S5 真实 STL 腔体与安装孔射线硬门禁

在 `verify_stl_assembly_gate.py` 中对每一件外购模块执行两项自动化硬校验：
1. **实测内腔宽度/高度断言**：用水平射线直接测量导出 `.stl` 腔壁内距，断言 `腔体净宽 >= 官方实测宽 + 打印公差`；
2. **安装螺孔轴线畅通射线断言**：对每个安装 M2/M3 螺孔中心沿拧入方向发射射线（如 `_check_y_bore_clear()`），确保螺孔真实存在且不被邻近立柱、加强筋或底盘堵死。

## 典型外购模块官方尺寸速查（已核验归档）

| 模块 | 官方来源 | 核心轮廓 (mm) | 安装孔与关键偏移 | 本项目 STL 对应门禁参数 |
|---|---|---|---|---|
| **Grove 1×1 标准板**（VL53L0X ToF / Light v1.2） | [Grove System Wiki](https://wiki.seeedstudio.com/Grove_System/) | `20.0 × 20.0` | 2× `Ø2.1 mm`（M2）孔，精确孔距 **`20.0 mm`**；背面带 HY2.0-4P 插座 | 双槽各宽 `20.2 mm`，M2 孔 @ `Z=25.0/45.0 mm`（`ΔZ=20.0`），中部镂空让位插头 |
| **Seeed Grove-Servo**（EMAX ES08A II） | [Grove - Servo Wiki](https://wiki.seeedstudio.com/Grove-Servo/) | 总 `32 × 11.5 × 24`（主壳 `23 × 11.5 × 20` + 轴台 `4`） | 法兰厚 `2.2 mm` 距正面 **`4.2 mm`**；双 M2 孔距 **`27.50 mm`**；轴距壳顶 `5.8 mm` | 腔宽 `12.0 mm`，下耳卡槽 `Z=22.55 mm`，顶 M2 孔 `Z=50.05 mm`（`ΔZ=27.5`） |
| **1218-N20 微型蜗轮电机**（6V 236:1） | [1218-N20 Manual](https://manuals.plus/ae/3256808656674568) | 减速箱 `12.0 × 18.0 × 10.0`；电机身 `Ø12 × 10` | `Ø3.0 mm` D 型输出轴；6V 堵转仅 `120 mA`，全金属蜗轮自锁 | 四面槽净宽 **`12.4 × 11.2 mm`** + 顶压板双 M2 锁死 |

## 适用与不适用条件

- 适用：所有包含外购电子模块、执行器、传感器、开关、接插件与结构件的数字制造项目。
- 不适用：完全由单一体积块 3D 打印且无任何外购件配合的纯雕塑模型。

## 反模式

- **“先随便画个框，等打印出来看合不合适再说”**：浪费耗材与工时，且容易把隐藏的壳体/立柱碰撞带到后期。
- **只查了总长宽、不查安装孔距和法兰偏移**：知道 Grove 是 `20×20 mm` 却没做 `20.0 mm` 孔距的 M2 螺孔，或把舵机法兰错画在尾部，导致模块根本无法锁紧或壳体尾部撞墙。
- **3D 预览偷工减料**：在 Three.js 里把 `20 mm` 深的舵机画成 `16.5 mm` 充数，导致所有视觉复审都给出虚假的“安全通过”信号。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-06 | Project 01 v0.9.7–v0.9.9 外购模块核验 | — | 通过核查 Seeed Wiki 与 EMAX 规格补齐 4×M2 Grove 螺孔、修正 ES08A 前置法兰并扩腔 1218-N20，Gate S5 全量拦截并验证通过 | — |
