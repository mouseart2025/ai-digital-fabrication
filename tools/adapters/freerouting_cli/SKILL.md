# FreeRouting Headless CLI Adapter (`freerouting_cli`)

- **定位**：高密度 / 细间距 / 4 层 PCB 的可选外部自动布线器适配器，通过纯文本 Specctra `.dsn` → `.ses` 文件契约与 `tools/fab_pcb/dsn_export.py` 及 `tools/fab_pcb/build_pcb.py` 无缝对接，全程无需启动 KiCad GUI。
- **许可证隔离红线**：FreeRouting 采用 **GPL-3.0** 许可证，严禁将任何源码或 JAR 打包入本仓库；必须严格通过 `bridge.py` 经由外部子进程（`java -jar freerouting.jar -de in.dsn -do out.ses`）或容器调用。
- **调研依据**：[RES-0025｜单源原理图/PCB 网表架构、FreeRouting Specctra DSN/SES 高密回环与 KiCad 10/11 IPC API 迁移调研](../../../research/RES-0025-single-source-eda-freerouting-and-kicad-ipc-api.md)。

## 典型闭环用法

```bash
# 1. 只读探针检查本地 FreeRouting / Java 环境
python3 tools/adapters/freerouting_cli/bridge.py --probe --json

# 2. 用 fab_pcb 导出 Specctra .dsn
python3 tools/fab_pcb/build_pcb.py pcb-manifest.json -o out/ --export-dsn --skip-kicad

# 3. 子进程调用 FreeRouting 生成 .ses（写盘需显式 --allow-write）
python3 tools/adapters/freerouting_cli/bridge.py \
  --route out/board.dsn --out-ses out/board.ses --allow-write --json

# 4. 将 .ses 回填为 .kicad_pcb 并走原生 KiCad DRC 门禁
python3 tools/fab_pcb/build_pcb.py pcb-manifest.json -o out/ --import-ses out/board.ses
```

## 优雅降级

若本机未安装 FreeRouting JAR / CLI（或缺少对应 Java JRE），`bridge.py` 返回结构化 `fallback_used: true`，自动提示回退至内置纯 Python 2 层 A* 路由器 `tools/fab_pcb/router.py`。
