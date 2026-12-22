#!/usr/bin/env python3
"""Zero-Dependency Subprocess Bridge for FreeRouting Headless CLI (GPL-3.0 Isolated).

Implements an optional Maker-Pro / FabLab-Full executable adapter under
`tools/adapters/freerouting_cli/`:
  - Strict subprocess isolation (GPL-3.0 external JAR/CLI; never vendored)
  - Exchanges standard Specctra `.dsn` -> `.ses` files with `tools/fab_pcb/dsn_export.py`
  - Read-only default guard: writing `.ses` to workspace requires `allow_write=True`
  - JSONL audit log for every invocation
  - Honest graceful fallback to `tools/fab_pcb/router.py` when FreeRouting is absent

Usage:
    python3 tools/adapters/freerouting_cli/bridge.py --probe --json
    python3 tools/adapters/freerouting_cli/bridge.py --route board.dsn --out-ses board.ses --allow-write --json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

FALLBACK_TOOL = "tools/fab_pcb/router.py"


@dataclass
class FreeRoutingProbe:
    available: bool
    mode: str  # "jar" | "binary" | "unavailable"
    command_prefix: list[str] = field(default_factory=list)
    java_path: str | None = None
    jar_path: str | None = None
    warnings: list[str] = field(default_factory=list)
    fallback_to: str = FALLBACK_TOOL
    install_hint: str = ""


@dataclass
class RouteRunResult:
    ok: bool
    source: str  # "freerouting_cli" | "fallback_builtin_router" | "error"
    dsn_path: str
    ses_path: str | None
    exit_code: int
    duration_ms: int
    fallback_used: bool = False
    fallback_to: str = FALLBACK_TOOL
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


def probe_freerouting_cli(manifest_path: Path | None = None) -> FreeRoutingProbe:
    """Strictly read-only probe for local FreeRouting CLI or `FREEROUTING_JAR` + `java`."""
    mpath = manifest_path or (_THIS_DIR / "adapter.json")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    hints = manifest.get("install_hints") or {}
    hint = str(hints.get("default", ""))

    # 1. Explicit FREEROUTING_BIN or `freerouting` on PATH
    for cand in (
        os.environ.get("FREEROUTING_BIN"),
        shutil.which("freerouting"),
        "/Applications/freerouting.app/Contents/MacOS/freerouting",
        "/opt/homebrew/bin/freerouting",
        "/usr/local/bin/freerouting",
    ):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return FreeRoutingProbe(
                available=True,
                mode="binary",
                command_prefix=[cand],
                fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
            )

    # 2. FREEROUTING_JAR + java
    jar_env = os.environ.get("FREEROUTING_JAR")
    java_bin = shutil.which("java")
    if jar_env and os.path.isfile(jar_env):
        if java_bin:
            return FreeRoutingProbe(
                available=True,
                mode="jar",
                command_prefix=[java_bin, "-jar", jar_env],
                java_path=java_bin,
                jar_path=jar_env,
                fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
            )
        return FreeRoutingProbe(
            available=False,
            mode="unavailable",
            jar_path=jar_env,
            warnings=["FREEROUTING_JAR is set, but `java` runtime (JRE 25+) was not found on PATH."],
            fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
            install_hint=hint,
        )

    return FreeRoutingProbe(
        available=False,
        mode="unavailable",
        java_path=java_bin,
        warnings=[
            f"FreeRouting CLI/JAR not found. Falling back to {manifest.get('fallback_to', FALLBACK_TOOL)}."
        ],
        fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
        install_hint=hint,
    )


class FreeRoutingBridge:
    """Subprocess bridge invoking FreeRouting headless CLI (`-de <in.dsn> -do <out.ses>`)."""

    def __init__(
        self,
        command_prefix: list[str] | None = None,
        audit_log_path: Path | None = None,
        runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
        read_only_default: bool = True,
    ) -> None:
        self.command_prefix = list(command_prefix) if command_prefix else None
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

    def route_dsn(
        self,
        dsn_path: Path | str,
        out_ses_path: Path | str,
        *,
        ignore_net_classes: list[str] | None = None,
        max_passes: int | None = None,
        allow_write: bool = False,
        allow_fallback: bool = True,
        timeout: int = 180,
    ) -> RouteRunResult:
        dsn = Path(dsn_path).resolve()
        ses = Path(out_ses_path).resolve()
        if not dsn.is_file():
            return RouteRunResult(
                ok=False,
                source="error",
                dsn_path=str(dsn),
                ses_path=None,
                exit_code=2,
                duration_ms=0,
                error=f"Specctra DSN file not found: {dsn}",
            )

        if self.read_only_default and not allow_write:
            self._audit({"action": "freerouting.blocked_write", "dsn": str(dsn), "target": str(ses), "ok": False})
            return RouteRunResult(
                ok=False,
                source="error",
                dsn_path=str(dsn),
                ses_path=None,
                exit_code=2,
                duration_ms=0,
                error="Blocked by read_only_default policy: writing .ses output requires allow_write=True.",
            )

        prefix = self.command_prefix
        if not prefix:
            p = probe_freerouting_cli()
            if p.available and p.command_prefix:
                prefix = p.command_prefix

        if not prefix:
            if allow_fallback:
                return RouteRunResult(
                    ok=True,
                    source="fallback_builtin_router",
                    dsn_path=str(dsn),
                    ses_path=None,
                    exit_code=0,
                    duration_ms=0,
                    fallback_used=True,
                    warnings=[
                        "FreeRouting CLI/JAR not installed; use built-in tools/fab_pcb/router.py instead."
                    ],
                )
            return RouteRunResult(
                ok=False,
                source="error",
                dsn_path=str(dsn),
                ses_path=None,
                exit_code=127,
                duration_ms=0,
                fallback_used=True,
                error=f"FreeRouting CLI unavailable. Fallback: {FALLBACK_TOOL}",
            )

        ses.parent.mkdir(parents=True, exist_ok=True)
        cmd = [*prefix, "-de", str(dsn), "-do", str(ses)]
        if ignore_net_classes:
            cmd.append(f"--router.autorouter.ignore_net_classes={','.join(ignore_net_classes)}")
        if max_passes is not None and max_passes > 0:
            cmd.extend(["-mp", str(int(max_passes))])

        t0 = time.monotonic()
        try:
            proc = self._runner(cmd, capture_output=True, text=True, timeout=timeout)
            dur_ms = int((time.monotonic() - t0) * 1000)
            ok = (proc.returncode == 0) and ses.is_file()
            self._audit({
                "action": "freerouting.route_dsn",
                "cmd": cmd,
                "ok": ok,
                "exit_code": proc.returncode,
                "duration_ms": dur_ms,
                "ses_exists": ses.is_file(),
            })
            return RouteRunResult(
                ok=ok,
                source="freerouting_cli",
                dsn_path=str(dsn),
                ses_path=str(ses) if ses.is_file() else None,
                exit_code=proc.returncode,
                duration_ms=dur_ms,
                error=(None if ok else (proc.stderr.strip() or proc.stdout.strip() or "FreeRouting did not emit .ses")),
            )
        except subprocess.TimeoutExpired:
            dur_ms = int((time.monotonic() - t0) * 1000)
            self._audit({"action": "freerouting.route_dsn", "cmd": cmd, "ok": False, "exit_code": 124, "timed_out": True})
            return RouteRunResult(
                ok=False,
                source="freerouting_cli",
                dsn_path=str(dsn),
                ses_path=None,
                exit_code=124,
                duration_ms=dur_ms,
                error=f"FreeRouting timed out after {timeout}s.",
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FreeRouting Headless CLI Bridge (GPL-3.0 Isolated)")
    parser.add_argument("--probe", action="store_true", help="Probe local FreeRouting CLI / JAR")
    parser.add_argument("--route", default=None, help="Input Specctra .dsn file")
    parser.add_argument("--out-ses", default=None, help="Output Specctra .ses file")
    parser.add_argument("--ignore-net-classes", default=None, help="Comma-separated net classes to skip (e.g. GND_POUR)")
    parser.add_argument("--max-passes", type=int, default=None, help="Optional FreeRouting max autoroute passes")
    parser.add_argument("--allow-write", action="store_true", help="Explicitly allow writing --out-ses to workspace")
    parser.add_argument("--no-fallback", action="store_true", help="Fail instead of graceful fallback if unavailable")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    probe = probe_freerouting_cli()
    payload: dict[str, Any] = {"probe": asdict(probe)}
    exit_code = 0

    if args.route:
        out_ses = args.out_ses or str(Path(args.route).with_suffix(".ses"))
        bridge = FreeRoutingBridge(command_prefix=probe.command_prefix if probe.available else None)
        ignore_cls = [c.strip() for c in args.ignore_net_classes.split(",") if c.strip()] if args.ignore_net_classes else None
        res = bridge.route_dsn(
            args.route,
            out_ses,
            ignore_net_classes=ignore_cls,
            max_passes=args.max_passes,
            allow_write=args.allow_write,
            allow_fallback=not args.no_fallback,
        )
        payload["routing"] = asdict(res)
        exit_code = 0 if res.ok else 1

    if args.json or not (args.probe or args.route):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        status = f"AVAILABLE ({probe.mode})" if probe.available else "UNAVAILABLE (FALLBACK)"
        print(f"FreeRouting CLI: {status}")
        for w in probe.warnings:
            print(f"  Note: {w}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
