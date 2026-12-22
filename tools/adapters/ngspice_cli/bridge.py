#!/usr/bin/env python3
"""Zero-Dependency Subprocess Bridge for ngspice Batch Circuit Simulator.

Implements an optional FabLab-Full executable adapter under `tools/adapters/`:
  - Strict subprocess isolation (`ngspice -b`, BSD-3-Clause external binary)
  - Auto-probes `ngspice` via `adapter.json` (`NGSPICE_BIN`, PATH, Homebrew paths)
  - Parses `.meas` metrics, DC operating point node voltages, and SPICE errors
  - Read-only default guard: batch simulation runs in an isolated temp dir unless
    `allow_write=True` is explicitly passed for writing raw/log artifacts to workspace
  - JSONL audit trail for every subprocess invocation
  - Honest graceful fallback to `tools/fab_gates/kicad_gate.py` (static ERC) when
    `ngspice` is not installed

Usage:
    python3 tools/adapters/ngspice_cli/bridge.py --probe --json
    python3 tools/adapters/ngspice_cli/bridge.py --run circuit.cir --json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.adapters.registry import probe_adapter

MIN_MAJOR_VERSION = 40
FALLBACK_TOOL = "tools/fab_gates/kicad_gate.py"

_VER_RE = re.compile(r"(?:ngspice[- ]*|version\s+)(\d+)(?:\.(\d+))?", re.IGNORECASE)
_MEAS_RE = re.compile(r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", re.MULTILINE)
_OP_NODE_RE = re.compile(r"^\s*v\(([^)]+)\)\s+([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", re.IGNORECASE | re.MULTILINE)
_ERR_RE = re.compile(r"^\s*(?:Error|Fatal|doAnalyses:.*failed|Note:.*timestep too small).*$", re.IGNORECASE | re.MULTILINE)
_WARN_RE = re.compile(r"^\s*Warning:.*$", re.IGNORECASE | re.MULTILINE)


def _parse_major(raw: str | None) -> int | None:
    if not raw:
        return None
    m = _VER_RE.search(str(raw))
    if m:
        return int(m.group(1))
    m2 = re.search(r"\b(\d+)\b", str(raw))
    return int(m2.group(1)) if m2 else None


@dataclass
class NgspiceProbe:
    available: bool
    binary: str | None
    version: str | None
    meets_min_version: bool
    warnings: list[str] = field(default_factory=list)
    fallback_to: str = FALLBACK_TOOL
    install_hint: str = ""


@dataclass
class SpiceMetrics:
    measurements: dict[str, float] = field(default_factory=dict)
    operating_point_v: dict[str, float] = field(default_factory=dict)
    error_lines: list[str] = field(default_factory=list)
    warning_lines: list[str] = field(default_factory=list)


@dataclass
class SpiceRunResult:
    ok: bool
    source: str  # "ngspice_cli" | "fallback_static_erc" | "error"
    netlist_path: str
    exit_code: int
    duration_ms: int
    metrics: SpiceMetrics | None = None
    output_log: str | None = None
    fallback_used: bool = False
    fallback_to: str = FALLBACK_TOOL
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


def probe_ngspice_cli(manifest_path: Path | None = None) -> NgspiceProbe:
    """Probe local ngspice installation strictly read-only."""
    mpath = manifest_path or (_THIS_DIR / "adapter.json")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    status = probe_adapter(manifest)

    binary = status.get("detected_path") or None
    ver = status.get("detected_version") or None
    min_major = int(str(manifest.get("min_version", MIN_MAJOR_VERSION)).split(".")[0])
    warnings: list[str] = []

    meets_min = False
    if status.get("available"):
        maj = _parse_major(ver)
        if maj is not None:
            meets_min = maj >= min_major
            if not meets_min:
                warnings.append(f"Detected ngspice v{maj} < minimum recommended v{min_major}.")
        else:
            meets_min = True
    else:
        warnings.append(
            f"ngspice CLI not found. Falling back to {manifest.get('fallback_to', FALLBACK_TOOL)}."
        )

    return NgspiceProbe(
        available=bool(status.get("available")) and meets_min,
        binary=binary,
        version=ver,
        meets_min_version=meets_min,
        warnings=warnings,
        fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
        install_hint=str(status.get("install_hint", "")),
    )


def parse_ngspice_log(output_text: str) -> SpiceMetrics:
    """Extract `.meas` scalar results, DC operating point voltages, and error/warning lines."""
    measurements: dict[str, float] = {}
    for key, val in _MEAS_RE.findall(output_text):
        low = key.lower()
        if low in {"temp", "tnom", "index", "time", "frequency"}:
            continue
        try:
            measurements[key] = float(val)
        except ValueError:
            continue

    op_v: dict[str, float] = {}
    for node, val in _OP_NODE_RE.findall(output_text):
        try:
            op_v[node.strip()] = float(val)
        except ValueError:
            continue

    errors = [ln.strip() for ln in _ERR_RE.findall(output_text) if ln.strip()]
    warnings = [ln.strip() for ln in _WARN_RE.findall(output_text) if ln.strip()]

    return SpiceMetrics(
        measurements=measurements,
        operating_point_v=op_v,
        error_lines=errors[:20],
        warning_lines=warnings[:20],
    )


class NgspiceBridge:
    """Subprocess bridge for batch ngspice simulation (`ngspice -b`)."""

    def __init__(
        self,
        binary: str | None = None,
        audit_log_path: Path | None = None,
        runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
        read_only_default: bool = True,
    ) -> None:
        self.binary = binary
        self.audit_log_path = audit_log_path
        self._runner = runner or subprocess.run
        self.read_only_default = read_only_default

    def _audit(self, record: dict[str, Any]) -> None:
        if not self.audit_log_path:
            return
        self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": _dt.datetime.now(_dt.timezone.utc).isoformat(), **record}
        with self.audit_log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def run_batch(
        self,
        netlist_path: Path | str,
        *,
        output_log_path: Path | str | None = None,
        allow_write: bool = False,
        allow_fallback: bool = True,
        timeout: int = 60,
    ) -> SpiceRunResult:
        netlist = Path(netlist_path).resolve()
        if not netlist.is_file():
            return SpiceRunResult(
                ok=False,
                source="error",
                netlist_path=str(netlist),
                exit_code=2,
                duration_ms=0,
                error=f"SPICE netlist not found: {netlist}",
            )

        out_log = Path(output_log_path).resolve() if output_log_path else None
        if out_log is not None and self.read_only_default and not allow_write:
            self._audit({"action": "ngspice.blocked_write", "netlist": str(netlist), "target": str(out_log), "ok": False})
            return SpiceRunResult(
                ok=False,
                source="error",
                netlist_path=str(netlist),
                exit_code=2,
                duration_ms=0,
                error="Blocked by read_only_default policy: writing simulation log to workspace requires allow_write=True.",
            )

        binary = self.binary
        if not binary:
            p = probe_ngspice_cli()
            if p.available and p.binary:
                binary = p.binary

        if not binary:
            if allow_fallback:
                return SpiceRunResult(
                    ok=True,
                    source="fallback_static_erc",
                    netlist_path=str(netlist),
                    exit_code=0,
                    duration_ms=0,
                    metrics=SpiceMetrics(),
                    fallback_used=True,
                    warnings=[
                        "ngspice binary not installed; skipped transient/DC SPICE simulation. "
                        f"Use {FALLBACK_TOOL} for static ERC/netlist checks."
                    ],
                )
            return SpiceRunResult(
                ok=False,
                source="error",
                netlist_path=str(netlist),
                exit_code=127,
                duration_ms=0,
                fallback_used=True,
                error=f"ngspice CLI unavailable. Fallback: {FALLBACK_TOOL}",
            )

        t0 = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="fab_ngspice_") as tmpdir:
            log_file = out_log if out_log is not None else (Path(tmpdir) / f"{netlist.stem}.log")
            if out_log is not None:
                out_log.parent.mkdir(parents=True, exist_ok=True)
            cmd = [binary, "-b", "-o", str(log_file), str(netlist)]
            try:
                proc = self._runner(cmd, capture_output=True, text=True, timeout=timeout)
                dur_ms = int((time.monotonic() - t0) * 1000)
                combined = ""
                if log_file.is_file():
                    combined = log_file.read_text(encoding="utf-8", errors="ignore")
                combined = "\n".join(part for part in (combined, proc.stdout or "", proc.stderr or "") if part)
                metrics = parse_ngspice_log(combined)
                ok = (proc.returncode == 0) and (len(metrics.error_lines) == 0)
                self._audit({
                    "action": "ngspice.run_batch",
                    "cmd": cmd,
                    "ok": ok,
                    "exit_code": proc.returncode,
                    "duration_ms": dur_ms,
                    "measurements": len(metrics.measurements),
                    "errors": len(metrics.error_lines),
                })
                return SpiceRunResult(
                    ok=ok,
                    source="ngspice_cli",
                    netlist_path=str(netlist),
                    exit_code=proc.returncode,
                    duration_ms=dur_ms,
                    metrics=metrics,
                    output_log=str(out_log) if out_log is not None else None,
                    warnings=metrics.warning_lines,
                    error=(metrics.error_lines[0] if metrics.error_lines else (proc.stderr.strip() or None)) if not ok else None,
                )
            except subprocess.TimeoutExpired:
                dur_ms = int((time.monotonic() - t0) * 1000)
                self._audit({"action": "ngspice.run_batch", "cmd": cmd, "ok": False, "exit_code": 124, "timed_out": True})
                return SpiceRunResult(
                    ok=False,
                    source="ngspice_cli",
                    netlist_path=str(netlist),
                    exit_code=124,
                    duration_ms=dur_ms,
                    error=f"ngspice timed out after {timeout}s.",
                )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ngspice Batch Circuit Simulator Bridge")
    parser.add_argument("--probe", action="store_true", help="Probe local ngspice binary")
    parser.add_argument("--run", default=None, help="Path to SPICE netlist (.cir / .sp) to simulate")
    parser.add_argument("--out-log", default=None, help="Optional workspace path to persist simulation log")
    parser.add_argument("--allow-write", action="store_true", help="Explicitly allow writing --out-log to workspace")
    parser.add_argument("--no-fallback", action="store_true", help="Fail instead of graceful fallback if ngspice is missing")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    probe = probe_ngspice_cli()
    payload: dict[str, Any] = {"probe": asdict(probe)}
    exit_code = 0

    if args.run:
        bridge = NgspiceBridge(binary=probe.binary if probe.available else None)
        res = bridge.run_batch(
            args.run,
            output_log_path=args.out_log,
            allow_write=args.allow_write,
            allow_fallback=not args.no_fallback,
        )
        payload["simulation"] = asdict(res)
        exit_code = 0 if res.ok else 1

    if args.json or not (args.probe or args.run):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        status = f"AVAILABLE ({probe.version})" if probe.available else "UNAVAILABLE (FALLBACK)"
        print(f"ngspice CLI: {status}")
        if probe.binary:
            print(f"  Binary: {probe.binary}")
        for w in probe.warnings:
            print(f"  Note:   {w}")
        if "simulation" in payload:
            sim = payload["simulation"]
            m = sim.get("metrics") or {}
            print(
                f"  Simulation [{sim['source']}]: ok={sim['ok']}, "
                f"meas={len(m.get('measurements') or {})}, op_nodes={len(m.get('operating_point_v') or {})}"
            )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
