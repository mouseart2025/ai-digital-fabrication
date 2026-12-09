#!/usr/bin/env python3
"""Firmware Compile & Static Sanity Gate (ARCH v0.4).

Audits `firmware/` inside a project or shadow-eval workspace:
1. Detects `.ino`, `platformio.ini`, and `src/*.cpp`/`*.h` source files.
2. Runs lightweight static sanity checks (entry points, non-empty implementation,
   and optional host unit test files).
3. If `pio`/`platformio` (for PlatformIO projects) or `arduino-cli` (for `.ino`
   sketches) is available locally, executes a real compilation check; otherwise
   degrades gracefully to `SKIPPED_NO_TOOLCHAIN` with clear install instructions.

Usage:
    python3 tools/fab_gates/firmware_gate.py <workspace_dir>
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def _find_toolchains() -> dict[str, str | None]:
    return {
        "pio": shutil.which("pio") or shutil.which("platformio"),
        "arduino_cli": shutil.which("arduino-cli"),
    }


def run_firmware_gate(workspace_dir: Path, fqbn: str = "esp32:esp32:XIAO_ESP32S3") -> dict[str, Any]:
    """Audit firmware sources and run real compilation when toolchain is installed."""
    ws = workspace_dir.resolve()
    fw_dir = ws / "firmware"
    if not fw_dir.exists():
        return {"status": "EMPTY", "source_files": [], "error": "Missing firmware/ directory"}

    ino_files = sorted(fw_dir.rglob("*.ino"))
    cpp_files = sorted(fw_dir.rglob("*.cpp"))
    h_files = sorted(fw_dir.rglob("*.h")) + sorted(fw_dir.rglob("*.hpp"))
    pio_ini = fw_dir / "platformio.ini"
    all_src = ino_files + cpp_files + h_files

    if not all_src:
        return {"status": "EMPTY", "source_files": [], "error": "No C/C++/Arduino source files in firmware/"}

    joined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in all_src)
    has_arduino_entry = bool(re.search(r"\bvoid\s+setup\s*\(", joined) and re.search(r"\bvoid\s+loop\s*\(", joined))
    has_cpp_main = bool(re.search(r"\bint\s+main\s*\(", joined))
    has_host_tests = any("test" in p.name.lower() for p in cpp_files)

    static_ok = (has_arduino_entry or has_cpp_main) and len(joined.strip()) > 200
    toolchains = _find_toolchains()

    compile_status = "SKIPPED_NO_TOOLCHAIN"
    compiler_used = None
    compile_log = ""

    if pio_ini.exists() and toolchains["pio"]:
        compiler_used = "platformio"
        res = subprocess.run([toolchains["pio"], "run", "-d", str(fw_dir)], capture_output=True, text=True)
        compile_status = "PASS" if res.returncode == 0 else "FAIL"
        compile_log = (res.stdout + "\n" + res.stderr).strip()[-600:]
    elif ino_files and toolchains["arduino_cli"]:
        compiler_used = "arduino-cli"
        sketch_dir = ino_files[0].parent
        res = subprocess.run(
            [toolchains["arduino_cli"], "compile", "--fqbn", fqbn, str(sketch_dir)],
            capture_output=True,
            text=True,
        )
        compile_status = "PASS" if res.returncode == 0 else "FAIL"
        compile_log = (res.stdout + "\n" + res.stderr).strip()[-600:]

    if compile_status == "FAIL":
        overall = "FAIL"
    elif compile_status == "PASS":
        overall = "PASS"
    else:
        overall = "SKIPPED_NO_TOOLCHAIN" if static_ok else "FAIL_STATIC"

    return {
        "status": overall,
        "static_sanity_ok": static_ok,
        "has_arduino_entry": has_arduino_entry,
        "has_cpp_main": has_cpp_main,
        "has_host_tests": has_host_tests,
        "has_platformio_ini": pio_ini.exists(),
        "source_count": len(all_src),
        "source_files": [str(p.relative_to(ws)) for p in all_src[:12]],
        "compiler_used": compiler_used,
        "compile_status": compile_status,
        "compile_log_tail": compile_log,
        "install_hint": "Install `brew install arduino-cli` (and `arduino-cli core install esp32:esp32`) or `pip install platformio` to enable real MCU compilation.",
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_gates/firmware_gate.py <workspace_dir>", file=sys.stderr)
        return 2
    res = run_firmware_gate(Path(sys.argv[1]))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["status"] in ("PASS", "SKIPPED_NO_TOOLCHAIN") else 1


if __name__ == "__main__":
    sys.exit(main())
