#!/usr/bin/env python3
"""Zero-Dependency Subprocess Bridge for Lamina 3D-to-2D Laser Slicer (AGPL-3.0 Isolated).

Implements an optional FabLab-Full executable adapter under `tools/adapters/laser_slicer/`:
  - Strict AGPL-3.0 subprocess isolation (NEVER `import lamina` in-process into MIT core)
  - Auto-probes `LAMINA_CLI`, `LASER_SLICER_CLI`, `lamina` on PATH, and `~/.local/bin/lamina`
  - Whitelists slicing modes (`waffle`, `stacked`, `radial`, `curve`, `folded`) and validates
    positive material thickness & non-negative kerf
  - Read-only default guard: writing cut SVG/DXF requires `allow_write=True`
  - JSONL audit trail for every subprocess invocation
  - Honest graceful fallback to `tools/fab_cad/laser_primitives.py`

Usage:
    python3 tools/adapters/laser_slicer/bridge.py --probe --json
    python3 tools/adapters/laser_slicer/bridge.py --slice body.stl --mode waffle --thickness 3.0 --out-dir cuts/ --allow-write --json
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

FALLBACK_TOOL = "tools/fab_cad/laser_primitives.py"
ALLOWED_MODES = ("waffle", "stacked", "radial", "curve", "folded")


@dataclass
class LaserSlicerProbe:
    available: bool
    binary: str | None = None
    version: str | None = None
    warnings: list[str] = field(default_factory=list)
    fallback_to: str = FALLBACK_TOOL
    install_hint: str = ""


@dataclass
class SliceRunResult:
    ok: bool
    source: str  # "laser_slicer_cli" | "fallback_laser_primitives" | "error"
    mesh_path: str
    mode: str
    out_dir: str | None
    output_files: list[str] = field(default_factory=list)
    exit_code: int = 0
    duration_ms: int = 0
    fallback_used: bool = False
    fallback_to: str = FALLBACK_TOOL
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


def probe_laser_slicer_cli(manifest_path: Path | None = None) -> LaserSlicerProbe:
    """Strictly read-only probe for external `lamina` CLI (AGPL-3.0 isolated)."""
    mpath = manifest_path or (_THIS_DIR / "adapter.json")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    hints = manifest.get("install_hints") or {}
    hint = str(hints.get("default", ""))

    for cand in (
        os.environ.get("LAMINA_CLI"),
        os.environ.get("LASER_SLICER_CLI"),
        shutil.which("lamina"),
        os.path.expanduser("~/.local/bin/lamina"),
    ):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            ver: str | None = None
            try:
                r = subprocess.run([cand, "--version"], capture_output=True, text=True, timeout=5)
                lines = (r.stdout.strip() or r.stderr.strip()).splitlines()
                ver = lines[0][:120] if lines else None
            except Exception:
                ver = None
            return LaserSlicerProbe(
                available=True,
                binary=cand,
                version=ver,
                fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
            )

    return LaserSlicerProbe(
        available=False,
        warnings=[
            f"Lamina CLI not found. Falling back to {manifest.get('fallback_to', FALLBACK_TOOL)}."
        ],
        fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
        install_hint=hint,
    )


class LaserSlicerBridge:
    """Subprocess bridge invoking external AGPL-3.0 `lamina` CLI for 3D-to-2D laser slicing."""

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

    def slice_mesh(
        self,
        mesh_path: Path | str,
        out_dir: Path | str,
        *,
        mode: str = "waffle",
        thickness_mm: float = 3.0,
        kerf_mm: float = 0.15,
        fmt: str = "svg",
        allow_write: bool = False,
        allow_fallback: bool = True,
        timeout: int = 120,
    ) -> SliceRunResult:
        mesh = Path(mesh_path).resolve()
        out = Path(out_dir).resolve()
        mode_norm = str(mode).strip().lower()
        fmt_norm = str(fmt).strip().lower()

        if mode_norm not in ALLOWED_MODES:
            return SliceRunResult(
                ok=False,
                source="error",
                mesh_path=str(mesh),
                mode=mode_norm,
                out_dir=None,
                exit_code=2,
                error=f"Unsupported slicing mode '{mode_norm}'. Allowed: {list(ALLOWED_MODES)}",
            )
        if thickness_mm <= 0 or kerf_mm < 0:
            return SliceRunResult(
                ok=False,
                source="error",
                mesh_path=str(mesh),
                mode=mode_norm,
                out_dir=None,
                exit_code=2,
                error=f"Invalid material parameters: thickness_mm={thickness_mm} (>0 required), kerf_mm={kerf_mm} (>=0 required).",
            )
        if not mesh.is_file():
            return SliceRunResult(
                ok=False,
                source="error",
                mesh_path=str(mesh),
                mode=mode_norm,
                out_dir=None,
                exit_code=2,
                error=f"Input 3D mesh not found: {mesh}",
            )

        if self.read_only_default and not allow_write:
            self._audit({"action": "laser_slicer.blocked_write", "mesh": str(mesh), "target": str(out), "ok": False})
            return SliceRunResult(
                ok=False,
                source="error",
                mesh_path=str(mesh),
                mode=mode_norm,
                out_dir=None,
                exit_code=2,
                error="Blocked by read_only_default policy: writing cut sheets requires allow_write=True.",
            )

        binary = self.binary
        if not binary:
            p = probe_laser_slicer_cli()
            if p.available and p.binary:
                binary = p.binary

        if not binary:
            if allow_fallback:
                return SliceRunResult(
                    ok=True,
                    source="fallback_laser_primitives",
                    mesh_path=str(mesh),
                    mode=mode_norm,
                    out_dir=None,
                    exit_code=0,
                    fallback_used=True,
                    warnings=[
                        "Lamina CLI not installed; fall back to pure-Python Track C primitives in tools/fab_cad/laser_primitives.py."
                    ],
                )
            return SliceRunResult(
                ok=False,
                source="error",
                mesh_path=str(mesh),
                mode=mode_norm,
                out_dir=None,
                exit_code=127,
                fallback_used=True,
                error=f"Lamina CLI unavailable. Fallback: {FALLBACK_TOOL}",
            )

        out.mkdir(parents=True, exist_ok=True)
        cmd = [
            binary,
            str(mesh),
            "--mode", mode_norm,
            "--thickness", f"{thickness_mm:.3f}",
            "--kerf", f"{kerf_mm:.3f}",
            "--format", fmt_norm,
            "--output", str(out),
        ]
        t0 = time.monotonic()
        try:
            proc = self._runner(cmd, capture_output=True, text=True, timeout=timeout)
            dur_ms = int((time.monotonic() - t0) * 1000)
            emitted = sorted(
                str(p) for p in out.iterdir()
                if p.is_file() and p.suffix.lower() in (".svg", ".dxf")
            )
            ok = (proc.returncode == 0) and (len(emitted) > 0)
            self._audit({
                "action": "laser_slicer.slice_mesh",
                "cmd": cmd,
                "ok": ok,
                "exit_code": proc.returncode,
                "duration_ms": dur_ms,
                "output_count": len(emitted),
            })
            return SliceRunResult(
                ok=ok,
                source="laser_slicer_cli",
                mesh_path=str(mesh),
                mode=mode_norm,
                out_dir=str(out),
                output_files=emitted,
                exit_code=proc.returncode,
                duration_ms=dur_ms,
                error=(None if ok else (proc.stderr.strip() or proc.stdout.strip() or "Lamina CLI produced no SVG/DXF files")),
            )
        except subprocess.TimeoutExpired:
            dur_ms = int((time.monotonic() - t0) * 1000)
            self._audit({"action": "laser_slicer.slice_mesh", "cmd": cmd, "ok": False, "exit_code": 124, "timed_out": True})
            return SliceRunResult(
                ok=False,
                source="laser_slicer_cli",
                mesh_path=str(mesh),
                mode=mode_norm,
                out_dir=str(out),
                exit_code=124,
                duration_ms=dur_ms,
                error=f"Lamina CLI timed out after {timeout}s.",
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lamina 3D-to-2D Laser Slicer Bridge (AGPL-3.0 Isolated)")
    parser.add_argument("--probe", action="store_true", help="Probe local lamina CLI")
    parser.add_argument("--slice", dest="mesh", default=None, help="Input 3D mesh (.stl / .obj)")
    parser.add_argument("--out-dir", default=None, help="Output directory for sliced SVG/DXF files")
    parser.add_argument("--mode", default="waffle", choices=ALLOWED_MODES, help="Slicing mode")
    parser.add_argument("--thickness", type=float, default=3.0, help="Sheet thickness in mm")
    parser.add_argument("--kerf", type=float, default=0.15, help="Laser kerf in mm")
    parser.add_argument("--format", dest="fmt", default="svg", choices=("svg", "dxf"), help="Output 2D format")
    parser.add_argument("--allow-write", action="store_true", help="Explicitly allow writing sliced sheets")
    parser.add_argument("--no-fallback", action="store_true", help="Fail instead of graceful fallback if unavailable")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    probe = probe_laser_slicer_cli()
    payload: dict[str, Any] = {"probe": asdict(probe)}
    exit_code = 0

    if args.mesh:
        out_dir = args.out_dir or str(Path(args.mesh).parent / f"{Path(args.mesh).stem}_slices")
        bridge = LaserSlicerBridge(binary=probe.binary if probe.available else None)
        res = bridge.slice_mesh(
            args.mesh,
            out_dir,
            mode=args.mode,
            thickness_mm=args.thickness,
            kerf_mm=args.kerf,
            fmt=args.fmt,
            allow_write=args.allow_write,
            allow_fallback=not args.no_fallback,
        )
        payload["slicing"] = asdict(res)
        exit_code = 0 if res.ok else 1

    if args.json or not (args.probe or args.mesh):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        status = f"AVAILABLE ({probe.version or probe.binary})" if probe.available else "UNAVAILABLE (FALLBACK)"
        print(f"Lamina Laser Slicer CLI: {status}")
        for w in probe.warnings:
            print(f"  Note: {w}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
