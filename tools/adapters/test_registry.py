#!/usr/bin/env python3
"""Unit tests for tools/adapters/registry.py and all checked-in adapter.json manifests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.adapters.registry import (  # noqa: E402
    discover_adapters,
    probe_all_adapters,
    validate_adapter_manifest,
)


class TestAdapterRegistry(unittest.TestCase):
    def test_all_checked_in_adapters_valid(self) -> None:
        adapters = discover_adapters()
        ids = {a["id"] for a in adapters}
        self.assertTrue(
            {"easyeda_cli", "slicer_cli", "sculta_cli", "ngspice_cli", "vpype_cli", "image_to_3d", "laser_slicer", "freerouting_cli"}.issubset(ids),
            f"Unexpected adapter IDs: {ids}",
        )
        by_id = {a["id"]: a for a in adapters}
        self.assertEqual(by_id["laser_slicer"]["license"], "AGPL-3.0")
        self.assertEqual(by_id["laser_slicer"]["isolation"], "subprocess")
        self.assertEqual(by_id["freerouting_cli"]["license"], "GPL-3.0")
        self.assertEqual(by_id["freerouting_cli"]["isolation"], "subprocess")
        for a in adapters:
            self.assertEqual(
                a["_validation_errors"],
                [],
                f"Adapter {a['id']} failed validation: {a['_validation_errors']}",
            )

    def test_copyleft_in_process_rejected(self) -> None:
        bad = {
            "id": "bad_gpl",
            "name": "Bad GPL In-Process",
            "domain": "cad",
            "capabilities": ["cad.test"],
            "profiles": ["fablab-full"],
            "license": "GPL-3.0-or-later",
            "isolation": "in-process",
            "fallback_to": "core",
            "probe": {"binaries": ["bad"]},
        }
        errs = validate_adapter_manifest(bad, folder_name="bad_gpl")
        self.assertTrue(any("License isolation violation" in e for e in errs), errs)

    def test_agpl_subprocess_accepted(self) -> None:
        good = {
            "id": "good_agpl",
            "name": "Good AGPL Subprocess",
            "domain": "slicing",
            "capabilities": ["print.slice_estimate"],
            "profiles": ["maker-pro"],
            "license": "AGPL-3.0",
            "isolation": "subprocess",
            "fallback_to": "dfm_gate.py",
            "probe": {"binaries": ["orca-slicer"]},
        }
        self.assertEqual(validate_adapter_manifest(good, folder_name="good_agpl"), [])

    def test_profiles_and_probe_readonly(self) -> None:
        report = probe_all_adapters()
        self.assertIn("starter", report["profiles"])
        self.assertIn("maker-pro", report["profiles"])
        self.assertIn("fablab-full", report["profiles"])
        self.assertEqual(report["profiles"]["starter"]["status"], "READY")
        self.assertGreaterEqual(report["all_adapters_count"], 5)

        starter_only = probe_all_adapters(profile="starter")
        self.assertEqual(starter_only["adapters"], [])

        maker_only = probe_all_adapters(profile="maker-pro")
        maker_ids = {a["id"] for a in maker_only["adapters"]}
        self.assertEqual(maker_ids, {"easyeda_cli", "freerouting_cli", "slicer_cli"})

    def test_nonzero_version_probe_stub_marked_unavailable(self) -> None:
        from unittest import mock
        from tools.adapters.registry import probe_adapter

        fake_adapter = {
            "id": "freerouting_cli",
            "name": "FreeRouting CLI",
            "domain": "pcb",
            "capabilities": ["pcb.autoroute"],
            "profiles": ["maker-pro"],
            "license": "GPL-3.0",
            "isolation": "subprocess",
            "fallback_to": "tools/fab_pcb/router.py",
            "probe": {"binaries": ["java"], "version_args": ["-version"]},
            "install_hints": {"Darwin": "brew install --cask temurin"},
        }
        fake_proc = mock.MagicMock(
            returncode=1,
            stdout="",
            stderr="The operation couldn't be completed. Unable to locate a Java Runtime.",
        )
        with mock.patch("tools.adapters.registry.shutil.which", return_value="/usr/bin/java"), \
             mock.patch("tools.adapters.registry.subprocess.run", return_value=fake_proc):
            res = probe_adapter(fake_adapter, sys_name="Darwin")

        self.assertFalse(res["available"])
        self.assertEqual(res["detected_path"], "")
        self.assertIn("temurin", res["install_hint"])


if __name__ == "__main__":
    unittest.main()
