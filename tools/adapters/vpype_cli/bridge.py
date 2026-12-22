#!/usr/bin/env python3
"""Zero-Dependency Subprocess Bridge for vpype 2D Laser & Plotter Path Optimizer.

Implements an optional FabLab-Full executable adapter under `tools/adapters/`:
  - Strict subprocess isolation (`vpype`, MIT external CLI)
  - Runs `linemerge` + `linesort` to merge duplicate overlapping laser cuts and
    minimize air-travel distance before sending SVGs to a laser cutter
  - Read-only default guard: optimizes into an isolated temp file to report
    before/after vector path reduction unless `allow_write=True` is explicitly
    passed to write the optimized SVG to the user workspace
  - JSONL audit trail for every subprocess invocation
  - Honest graceful fallback to pure-Python SVG path inspection +
    `tools/fab_cad/laser_primitives.py` when `vpype` is not installed

Usage:
    python3 tools/adapters/vpype_cli/bridge.py --probe --json
    python3 tools/adapters/vpype_cli/bridge.py --optimize laser/panel.svg --json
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
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.adapters.registry import probe_adapter

MIN_VERSION = "1.14.0"
FALLBACK_TOOL = "tools/fab_cad/laser_primitives.py"

_SEMVER_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")
_SVG_SHAPE_TAGS = {"path", "line", "polyline", "polygon", "rect", "circle", "ellipse"}


def _parse_semver(raw: str | None) -> tuple[int, int, int] | None:
    if not raw:
        return None
    m = _SEMVER_RE.search(str(raw))
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))


@dataclass
class VpypeProbe:
    available: bool
    binary: str | None
    version: str | None
    meets_min_version: bool
    warnings: list[str] = field(default_factory=list)
    fallback_to: str = FALLBACK_TOOL
    install_hint: str = ""


@dataclass
class SvgVectorStats:
    element_count: int = 0
    path_count: int = 0
    file_bytes: int = 0


@dataclass
class VpypeOptimizeResult:
    ok: bool
    source: str  # "vpype_cli" | "fallback_svg_audit" | "error"
    input_svg: str
    output_svg: str | None
    exit_code: int
    duration_ms: int
    before: SvgVectorStats | None = None
    after: SvgVectorStats | None = None
    fallback_used: bool = False
    fallback_to: str = FALLBACK_TOOL
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


def probe_vpype_cli(manifest_path: Path | None = None) -> VpypeProbe:
    """Probe local vpype installation strictly read-only."""
    mpath = manifest_path or (_THIS_DIR / "adapter.json")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    status = probe_adapter(manifest)

    binary = status.get("detected_path") or None
    ver = status.get("detected_version") or None
    min_v = str(manifest.get("min_version", MIN_VERSION))
    warnings: list[str] = []

    meets_min = False
    if status.get("available"):
        v_cur = _parse_semver(ver)
        v_min = _parse_semver(min_v)
        if v_cur is not None and v_min is not None:
            meets_min = v_cur >= v_min
            if not meets_min:
                warnings.append(f"Detected vpype v{ver} < minimum recommended v{min_v}.")
        else:
            meets_min = True
    else:
        warnings.append(
            f"vpype CLI not found. Falling back to {manifest.get('fallback_to', FALLBACK_TOOL)}."
        )

    return VpypeProbe(
        available=bool(status.get("available")) and meets_min,
        binary=binary,
        version=ver,
        meets_min_version=meets_min,
        warnings=warnings,
        fallback_to=str(manifest.get("fallback_to", FALLBACK_TOOL)),
        install_hint=str(status.get("install_hint", "")),
    )


def analyze_svg_paths(svg_path: Path) -> SvgVectorStats:
    """Pure-Python SVG vector element counter for before/after comparison."""
    raw = svg_path.read_bytes()
    elem_count = 0
    path_count = 0
    try:
        root = ET.fromstring(raw)
        for el in root.iter():
            tag = el.tag.split("}")[-1].lower()
            if tag in _SVG_SHAPE_TAGS:
                elem_count += 1
                if tag == "path":
                    path_count += 1
    except ET.ParseError:
        pass
    return SvgVectorStats(element_count=elem_count, path_count=path_count, file_bytes=len(raw))


class VpypeBridge:
    """Subprocess bridge for vpype laser SVG path optimization."""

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

    def optimize_svg(
        self,
        input_svg: Path | str,
        *,
        output_svg: Path | str | None = None,
        merge_tolerance_mm: float = 0.05,
        linesort: bool = True,
        allow_write: bool = False,
        allow_fallback: bool = True,
        timeout: int = 60,
    ) -> VpypeOptimizeResult:
        src = Path(input_svg).resolve()
        if not src.is_file():
            return VpypeOptimizeResult(
                ok=False,
                source="error",
                input_svg=str(src),
                output_svg=None,
                exit_code=2,
                duration_ms=0,
                error=f"Input SVG not found: {src}",
            )

        dst = Path(output_svg).resolve() if output_svg else None
        if dst is not None and self.read_only_default and not allow_write:
            self._audit({"action": "vpype.blocked_write", "input": str(src), "target": str(dst), "ok": False})
            return VpypeOptimizeResult(
                ok=False,
                source="error",
                input_svg=str(src),
                output_svg=str(dst),
                exit_code=2,
                duration_ms=0,
                error="Blocked by read_only_default policy: writing optimized SVG to workspace requires allow_write=True.",
            )

        before = analyze_svg_paths(src)
        binary = self.binary
        if not binary:
            p = probe_vpype_cli()
            if p.available and p.binary:
                binary = p.binary

        if not binary:
            if allow_fallback:
                return VpypeOptimizeResult(
                    ok=True,
                    source="fallback_svg_audit",
                    input_svg=str(src),
                    output_svg=None,
                    exit_code=0,
                    duration_ms=0,
                    before=before,
                    after=before,
                    fallback_used=True,
                    warnings=[
                        "vpype binary not installed; returned pure-Python SVG element audit without modifying toolpaths. "
                        f"Use {FALLBACK_TOOL} for direct laser SVG generation."
                    ],
                )
            return VpypeOptimizeResult(
                ok=False,
                source="error",
                input_svg=str(src),
                output_svg=None,
                exit_code=127,
                duration_ms=0,
                before=before,
                fallback_used=True,
                error=f"vpype CLI unavailable. Fallback: {FALLBACK_TOOL}",
            )

        t0 = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="fab_vpype_") as tmpdir:
            target = dst if dst is not None else (Path(tmpdir) / f"{src.stem}.opt.svg")
            if dst is not None:
                dst.parent.mkdir(parents=True, exist_ok=True)
            cmd = [
                binary,
                "read",
                str(src),
                "linemerge",
                "--tolerance",
                f"{merge_tolerance_mm:.3f}mm",
            ]
            if linesort:
                cmd.append("linesort")
            cmd.extend(["write", str(target)])
            try:
                proc = self._runner(cmd, capture_output=True, text=True, timeout=timeout)
                dur_ms = int((time.monotonic() - t0) * 1000)
                if proc.returncode != 0:
                    err = (proc.stderr or proc.stdout or f"Exit code {proc.returncode}").strip()
                    self._audit({"action": "vpype.optimize_svg", "cmd": cmd, "ok": False, "exit_code": proc.returncode})
                    return VpypeOptimizeResult(
                        ok=False,
                        source="vpype_cli",
                        input_svg=str(src),
                        output_svg=str(dst) if dst else None,
                        exit_code=proc.returncode,
                        duration_ms=dur_ms,
                        before=before,
                        error=err,
                    )
                after = analyze_svg_paths(target) if target.is_file() else before
                self._audit({
                    "action": "vpype.optimize_svg",
                    "cmd": cmd,
                    "ok": True,
                    "exit_code": 0,
                    "duration_ms": dur_ms,
                    "elements_before": before.element_count,
                    "elements_after": after.element_count,
                })
                return VpypeOptimizeResult(
                    ok=True,
                    source="vpype_cli",
                    input_svg=str(src),
                    output_svg=str(dst) if dst else None,
                    exit_code=0,
                    duration_ms=dur_ms,
                    before=before,
                    after=after,
                )
            except subprocess.TimeoutExpired:
                dur_ms = int((time.monotonic() - t0) * 1000)
                self._audit({"action": "vpype.optimize_svg", "cmd": cmd, "ok": False, "exit_code": 124, "timed_out": True})
                return VpypeOptimizeResult(
                    ok=False,
                    source="vpype_cli",
                    input_svg=str(src),
                    output_svg=str(dst) if dst else None,
                    exit_code=124,
                    duration_ms=dur_ms,
                    before=before,
                    error=f"vpype timed out after {timeout}s.",
                )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="vpype 2D Laser SVG Path Optimizer Bridge")
    parser.add_argument("--probe", action="store_true", help="Probe local vpype binary")
    parser.add_argument("--optimize", default=None, help="Input SVG path to optimize")
    parser.add_argument("--out", default=None, help="Optional output SVG path (requires --allow-write)")
    parser.add_argument("--tolerance", type=float, default=0.05, help="linemerge tolerance in mm (default: 0.05)")
    parser.add_argument("--no-linesort", action="store_true", help="Skip linesort travel optimization")
    parser.add_argument("--allow-write", action="store_true", help="Explicitly allow writing --out to workspace")
    parser.add_argument("--no-fallback", action="store_true", help="Fail instead of graceful fallback if vpype is missing")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    probe = probe_vpype_cli()
    payload: dict[str, Any] = {"probe": asdict(probe)}
    exit_code = 0

    if args.optimize:
        bridge = VpypeBridge(binary=probe.binary if probe.available else None)
        res = bridge.optimize_svg(
            args.optimize,
            output_svg=args.out,
            merge_tolerance_mm=args.tolerance,
            linesort=not args.no_linesort,
            allow_write=args.allow_write,
            allow_fallback=not args.no_fallback,
        )
        payload["optimize"] = asdict(res)
        exit_code = 0 if res.ok else 1

    if args.json or not (args.probe or args.optimize):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        status = f"AVAILABLE ({probe.version})" if probe.available else "UNAVAILABLE (FALLBACK)"
        print(f"vpype CLI: {status}")
        if probe.binary:
            print(f"  Binary: {probe.binary}")
        for w in probe.warnings:
            print(f"  Note:   {w}")
        if "optimize" in payload:
            opt = payload["optimize"]
            b = opt.get("before") or {}
            a = opt.get("after") or {}
            print(
                f"  Optimize [{opt['source']}]: elements {b.get('element_count')} -> {a.get('element_count')}"
            )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
