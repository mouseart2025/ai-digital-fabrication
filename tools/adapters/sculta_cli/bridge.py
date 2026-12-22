#!/usr/bin/env python3
"""Adapter Bridge for Sculta CLI (Analytic B-Rep STEP / 3MF).

Thin adapter-contract wrapper under `tools/adapters/sculta_cli/` that delegates
core execution to `tools/fab_cad/sculta_bridge.py` while enforcing the unified
adapter contract:
  - Strict GPL-3.0-or-later subprocess isolation (never vendors Sculta code)
  - Read-only default guard: workspace `--out` writes require `allow_write=True`
  - JSONL audit trail for every subprocess invocation
  - Honest graceful fallback to `tools/fab_cad/primitives.py + manifold3d`

Usage:
    python3 tools/adapters/sculta_cli/bridge.py --probe --json
    python3 tools/adapters/sculta_cli/bridge.py --audit-step design/step/shell.step --json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.adapters.registry import probe_adapter
from tools.fab_cad.sculta_bridge import (
    ScultaError,
    audit_step_file,
    detect_script_warnings,
    eval_script,
)

FALLBACK_TOOL = "tools/fab_cad/primitives.py + manifold3d"


@dataclass
class ScultaProbe:
    available: bool
    binary: str | None
    version: str | None
    warnings: list[str] = field(default_factory=list)
    fallback_to: str = FALLBACK_TOOL
    install_hint: str = ""


@dataclass
class ScultaAdapterResult:
    ok: bool
    source: str  # "sculta_cli" | "fallback_manifold_csg" | "error"
    script_path: str
    duration_ms: int
    payload: dict[str, Any] = field(default_factory=dict)
    fallback_used: bool = False
    fallback_to: str = FALLBACK_TOOL
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


def probe_sculta_cli(manifest_path: Path | None = None) -> ScultaProbe:
    """Probe local Sculta CLI installation strictly read-only."""
    mpath = manifest_path or (_THIS_DIR / "adapter.json")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    status = probe_adapter(manifest)

    binary = status.get("detected_path") or None
    ver = status.get("detected_version") or None
    warnings: list[str] = []
    if not status.get("available"):
        warnings.append(
            f"Sculta CLI not found. Falling back to {manifest.get('fallback_to', FALLBACK_TOOL)}."
        )

    return ScultaProbe(
        available=bool(status.get("available")),
        binary=binary,
        version=ver,
        warnings=warnings,
        fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
        install_hint=str(status.get("install_hint", "")),
    )


class ScultaAdapterBridge:
    """Adapter-contract wrapper over `tools/fab_cad/sculta_bridge.py`."""

    def __init__(
        self,
        binary: str | None = None,
        audit_log_path: Path | None = None,
        read_only_default: bool = True,
    ) -> None:
        self.binary = binary
        self.audit_log_path = audit_log_path
        self.read_only_default = read_only_default

    def _audit(self, record: dict[str, Any]) -> None:
        if not self.audit_log_path:
            return
        self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": _dt.datetime.now(_dt.timezone.utc).isoformat(), **record}
        with self.audit_log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def eval_file(
        self,
        script_path: Path | str,
        *,
        outputs: list[Path | str] | None = None,
        scene: bool = False,
        strict: bool = True,
        allow_write: bool = False,
        allow_fallback: bool = True,
        allow_npx: bool = False,
    ) -> ScultaAdapterResult:
        src = Path(script_path).resolve()
        if not src.is_file():
            return ScultaAdapterResult(
                ok=False,
                source="error",
                script_path=str(src),
                duration_ms=0,
                error=f"Sculta script not found: {src}",
            )

        outs = list(outputs or [])
        if outs and self.read_only_default and not allow_write:
            self._audit({"action": "sculta.blocked_write", "script": str(src), "outputs": [str(o) for o in outs], "ok": False})
            return ScultaAdapterResult(
                ok=False,
                source="error",
                script_path=str(src),
                duration_ms=0,
                error="Blocked by read_only_default policy: exporting STEP/STL/3MF to workspace requires allow_write=True.",
            )

        script_text = src.read_text(encoding="utf-8")
        static_warnings = detect_script_warnings(script_text)

        binary = self.binary
        if not binary and not allow_npx:
            p = probe_sculta_cli()
            if p.available and p.binary:
                binary = p.binary

        if not binary and not allow_npx:
            if allow_fallback:
                return ScultaAdapterResult(
                    ok=True,
                    source="fallback_manifold_csg",
                    script_path=str(src),
                    duration_ms=0,
                    payload={"static_warnings": static_warnings},
                    fallback_used=True,
                    warnings=static_warnings
                    + [
                        "Sculta CLI not installed; skipped analytic B-Rep STEP export. "
                        f"Use {FALLBACK_TOOL} for zero-dependency mesh CSG."
                    ],
                )
            return ScultaAdapterResult(
                ok=False,
                source="error",
                script_path=str(src),
                duration_ms=0,
                fallback_used=True,
                error=f"Sculta CLI unavailable. Fallback: {FALLBACK_TOOL}",
            )

        t0 = time.monotonic()
        try:
            res = eval_script(
                script_text,
                outputs=outs,
                scene=scene,
                strict=strict,
                unit="mm",
                sculta_bin=binary,
                allow_npx=allow_npx,
            )
            dur_ms = int((time.monotonic() - t0) * 1000)
            self._audit({"action": "sculta.eval_file", "script": str(src), "ok": res.get("ok", False), "duration_ms": dur_ms})
            return ScultaAdapterResult(
                ok=bool(res.get("ok", False)),
                source="sculta_cli",
                script_path=str(src),
                duration_ms=dur_ms,
                payload=res,
                warnings=list(res.get("warnings") or []),
            )
        except ScultaError as exc:
            dur_ms = int((time.monotonic() - t0) * 1000)
            self._audit({"action": "sculta.eval_file", "script": str(src), "ok": False, "duration_ms": dur_ms, "error": str(exc)})
            return ScultaAdapterResult(
                ok=False,
                source="sculta_cli",
                script_path=str(src),
                duration_ms=dur_ms,
                warnings=static_warnings,
                error=str(exc),
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sculta CLI Adapter Bridge (B-Rep STEP / 3MF)")
    parser.add_argument("--probe", action="store_true", help="Probe local sculta binary")
    parser.add_argument("--eval", dest="eval_script_path", default=None, help="Evaluate a .sculta script")
    parser.add_argument("--out", "-o", action="append", default=[], help="Output path (.step/.stl/.3mf, requires --allow-write)")
    parser.add_argument("--scene", action="store_true", help="Export full assembly scene")
    parser.add_argument("--audit-step", default=None, help="Audit an ISO 10303-21 STEP file (read-only)")
    parser.add_argument("--allow-write", action="store_true", help="Explicitly allow writing --out files to workspace")
    parser.add_argument("--no-fallback", action="store_true", help="Fail instead of graceful fallback if sculta is missing")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    probe = probe_sculta_cli()
    payload: dict[str, Any] = {"probe": asdict(probe)}
    exit_code = 0

    if args.audit_step:
        audit = audit_step_file(args.audit_step)
        payload["step_audit"] = audit
        exit_code = 0 if (audit.get("valid_iso_10303_21") and audit.get("unit_mm")) else 1

    if args.eval_script_path:
        bridge = ScultaAdapterBridge(binary=probe.binary if probe.available else None)
        res = bridge.eval_file(
            args.eval_script_path,
            outputs=args.out,
            scene=args.scene,
            allow_write=args.allow_write,
            allow_fallback=not args.no_fallback,
        )
        payload["eval"] = asdict(res)
        exit_code = 0 if res.ok else 1

    if args.json or not (args.probe or args.eval_script_path or args.audit_step):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        status = f"AVAILABLE ({probe.version})" if probe.available else "UNAVAILABLE (FALLBACK)"
        print(f"Sculta CLI: {status}")
        if probe.binary:
            print(f"  Binary: {probe.binary}")
        for w in probe.warnings:
            print(f"  Note:   {w}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
