#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("repro", Path(__file__).with_name("reproducibility.py"))
repro = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repro)


class DerivationEvidenceTest(unittest.TestCase):
    def test_legacy_flat_graph(self):
        graph = {
            "/nix/store/source.drv": {"outputs": {"out": {
                "path": "/nix/store/source", "hashAlgo": "r:sha256", "hash": "a" * 64}}},
            "/nix/store/program.drv": {"outputs": {"out": {"path": "/nix/store/program"}}},
        }
        evidence = repro.derivation_evidence(graph)
        self.assertIsNone(evidence["derivation_json_version"])
        self.assertEqual(evidence["derivation_count"], 2)
        self.assertEqual(evidence["fixed_output_derivations"],
                         {"/nix/store/source.drv": {"out": "a" * 64}})

    def test_version_four_graph_as_in_ci(self):
        # Nix 2.35.6 uses a versioned envelope, bare store names and
        # content-addressed outputs with method and SRI hash fields.
        source = "a" * 32 + "-source.drv"
        program = "b" * 32 + "-program.drv"
        hash_value = "sha256-" + "A" * 43 + "="
        graph = {"version": 4, "derivations": {
            source: {"outputs": {"out": {"method": "nar", "hash": hash_value}}},
            program: {"outputs": {"out": {"path": "c" * 32 + "-program"}}},
        }}
        evidence = repro.derivation_evidence(graph)
        self.assertEqual(evidence["derivation_json_version"], 4)
        self.assertEqual(evidence["derivation_count"], 2)
        self.assertEqual(evidence["fixed_output_derivations"],
                         {source: {"out": hash_value}})
        canonical = json.dumps(graph, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(evidence["derivation_graph_sha256"],
                         hashlib.sha256(canonical).hexdigest())

    def test_reject_unknown_version(self):
        for version in (5, "4", True, None):
            with self.subTest(version=version):
                with self.assertRaisesRegex(RuntimeError, "unsupported.*version"):
                    repro.derivation_evidence({"version": version, "derivations": {}})

    def test_reject_invalid_derivation_map(self):
        for graph in ([], {}, {"version": 4, "derivations": []},
                      {"version": 4, "derivations": {"source.drv": 42}}):
            with self.subTest(graph=graph):
                with self.assertRaises(RuntimeError):
                    repro.derivation_evidence(graph)

    def test_reject_invalid_outputs(self):
        for outputs in (None, {}, {"out": 42}, {"out": {"hash": 42}},
                        {"out": {"hash": ""}}):
            with self.subTest(outputs=outputs):
                with self.assertRaises(RuntimeError):
                    repro.derivation_evidence({"source.drv": {"outputs": outputs}})

    def test_reject_missing_fixed_output_evidence(self):
        with self.assertRaisesRegex(RuntimeError, "expected fixed-output"):
            repro.derivation_evidence({"program.drv": {"outputs": {"out": {"path": "program"}}}})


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
