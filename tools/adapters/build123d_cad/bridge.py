#!/usr/bin/env python3
"""Executable bridge for the optional `build123d_cad` (OpenCASCADE B-Rep) adapter.

Provides read-only probing (`--probe`) and Stage 1 -> Stage 3 clamshell
compilation via `tools/fab_cad/massing_shell_engine.py` with automatic
3-tier degradation (`build123d` -> `manifold3d` -> pure-Python `sdf`).

Usage:
    python3 tools/adapters/build123d_cad/bridge.py --probe
    python3 tools/adapters/build123d_cad/bridge.py design/massing-spec.json --out-dir design/exports
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.fab_cad.massing_shell_engine import (  # noqa: E402
    compile_massing_shell,
    detect_available_backends,
    resolve_backend,
)


def probe_build123d() -> dict[str, Any]:
    """Read-only probe for build123d / OCCT and fallback geometry backends."""
    avail = detect_available_backends()
    chosen, chain = resolve_backend("auto")
    version = ""
    if avail["build123d"]:
        try:
            import build123d  # type: ignore

            version = str(getattr(build123d, "__version__", "installed"))
        except Exception:
            version = "installed"
    return {
        "adapter": "build123d_cad",
        "available": bool(avail["build123d"]),
        "version": version,
        "backends": avail,
        "active_auto_backend": chosen,
        "fallback_chain": chain,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="build123d B-Rep CAD adapter bridge (auto-fallback enabled).")
    parser.add_argument("spec_json", nargs="?", default=None, help="Optional path to design/massing-spec.json")
    parser.add_argument("--out-dir", default=None, help="Output directory for shell-lower/shell-upper STL/STEP")
    parser.add_argument("--backend", default="auto", choices=("auto", "build123d", "manifold3d", "sdf"))
    parser.add_argument("--probe", action="store_true", help="Print read-only capability probe JSON and exit")
    args = parser.parse_args(argv)

    if args.probe or not args.spec_json:
        print(json.dumps(probe_build123d(), ensure_ascii=False, indent=2))
        return 0

    if not args.out_dir:
        parser.error("--out-dir is required when compiling a massing-spec.json")

    spec = json.loads(Path(args.spec_json).read_text(encoding="utf-8"))
    report = compile_massing_shell(spec, Path(args.out_dir), backend=args.backend)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
