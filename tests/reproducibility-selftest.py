#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("repro", Path(__file__).with_name("reproducibility.py"))
repro = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repro)


class ReproTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.paths = {target: root / target for target in repro.TARGETS}
        self.archive = self.paths["default"] / "tailscaled-magisk-1.0.zip"
        self.archive.parent.mkdir()
        with zipfile.ZipFile(self.archive, "w") as z:
            for target, member in repro.TARGETS.items():
                if member is None:
                    continue
                p = self.paths[target] / member
                p.parent.mkdir(parents=True)
                p.write_text(target)
                z.write(p, "system/product/" + member)
        self.calls = []
        self.report = {}

    def runner(self, command, label):
        self.calls.append((command, label))
        target = label.split("-", 2)[-1]
        return str(self.paths[target])

    def check(self, runner):
        with patch.object(repro, "read_path", side_effect=Path):
            repro.check_rounds(self.paths, self.archive, self.report, runner, lambda: None)

    def test_two_forced_checks_per_target(self):
        self.check(self.runner)
        self.assertEqual(len(self.calls), 8)
        self.assertEqual([r["status"] for r in self.report["checks"]], ["matched"] * 8)
        for command, label in self.calls:
            self.assertIn("--rebuild", command)
            self.assertIn("--no-link", command)
            self.assertIn("--no-update-lock-file", command)
        self.assertEqual(self.report["baseline_sha256"], self.report["final_sha256"])

    def test_check_failure_blocks_remaining_rounds(self):
        def fail(command, label):
            self.calls.append(label)
            raise RuntimeError("simulated Nix mismatch")
        with self.assertRaisesRegex(RuntimeError, "simulated Nix mismatch"):
            self.check(fail)
        self.assertEqual(self.calls, ["round-1-tailscaled"])
        self.assertEqual(self.report["checks"][0]["status"], "failed")

    def test_wrong_output_path_fails(self):
        with self.assertRaisesRegex(RuntimeError, "output path changed"):
            self.check(lambda *_: str(self.paths["rsync"]))

    def test_changed_binary_fails(self):
        def corrupt(command, label):
            (self.paths["tailscaled"] / "bin/tailscaled").write_text("changed")
            return self.runner(command, label)
        with self.assertRaisesRegex(RuntimeError, "archive member differs"):
            self.check(corrupt)

    def test_changed_zip_bytes_fails(self):
        def corrupt(command, label):
            # Change ZIP bytes without changing any contained binary.
            with zipfile.ZipFile(self.archive, "a") as z:
                z.comment = b"different archive metadata"
            return self.runner(command, label)
        with self.assertRaisesRegex(RuntimeError, "baseline output bytes changed"):
            self.check(corrupt)

    def test_wrong_archive_fails(self):
        other = self.archive.parent.parent / self.archive.name
        other.write_bytes(self.archive.read_bytes())
        with self.assertRaisesRegex(RuntimeError, "not from the checked"):
            repro.snapshot(self.paths, other)

    def test_two_archives_fail(self):
        (self.archive.parent / "tailscaled-magisk-other.zip").touch()
        with self.assertRaisesRegex(RuntimeError, "exactly the validated archive"):
            repro.snapshot(self.paths, self.archive)

    def test_multiple_output_paths_fail(self):
        with self.assertRaisesRegex(RuntimeError, "expected one"):
            repro.read_path("/nix/store/a\n/nix/store/b")


if __name__ == "__main__":
    unittest.main()
