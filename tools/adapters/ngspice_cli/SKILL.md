---
name: ngspice-cli
description: Optional FabLab-Full adapter for headless SPICE DC, AC, and transient circuit verification via ngspice batch mode (`ngspice -b`), with read-only defaults and graceful fallback to static ERC.
---

# ngspice Batch Circuit Simulator Adapter

Use this optional adapter when you want **SPICE-level electrical verification** (voltage dividers, RC filters, MOSFET switching rise/fall, LDO dropout, or current-limit checks) before freezing a PCB schematic.

## 1. Probe & Fallback First
Always probe local `ngspice` availability first:

```bash
python3 tools/adapters/ngspice_cli/bridge.py --probe --json
```

- **Binary & Isolation**: Runs `ngspice -b` (BSD-3-Clause) strictly out-of-process via `subprocess.run`. Custom binary override via `NGSPICE_BIN`.
- **Graceful Fallback**: If `ngspice` is not installed, `NgspiceBridge.run_batch()` returns `source: "fallback_static_erc"` and points to `tools/fab_gates/kicad_gate.py` so the hardware pipeline is never blocked.

## 2. Read-Only Batch Simulation & Audit Trail
Run a batch simulation against any `.cir` / `.sp` netlist (log output stays in an isolated temp directory by default):

```bash
python3 tools/adapters/ngspice_cli/bridge.py --run electronics/sim/power_rail.cir --json
```

- **Read-Only Default**: Persisting a simulation log into the project workspace via `--out-log` requires explicit `--allow-write` (`allow_write=True`).
- **Parsed Metrics**: Automatically extracts `.meas` scalar measurements (`measurements`), DC operating point voltages (`operating_point_v`), and convergence/syntax error lines (`error_lines`).

## References
- Adapter contract: `tools/adapters/README.md`
- Architecture survey: `research/RES-0019-agent-toolbox-ecosystem-and-adapter-architecture.md`
