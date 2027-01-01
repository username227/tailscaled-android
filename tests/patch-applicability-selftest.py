#!/usr/bin/env python3
"""Real GNU patch rejection and sequential-application fixtures."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest

validator = runpy.run_path(str(Path(__file__).with_name("patch-applicability.py")))


def patch(old, new):
    return f"--- a/file\n+++ b/file\n@@ -1,3 +1,3 @@\n before\n-{old}\n+{new}\n after\n"


class PatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "file").write_text("before\nold\nafter\n")
        self.manifest = self.root / "manifest.json"
        self.inputs = {
            "stage": "source", "version": "fixture", "nixpkgsRev": "fixture",
            "source": str(self.source), "flags": validator["FLAGS"], "patches": [],
        }

    def add(self, content):
        p = self.root / f"{len(self.inputs['patches'])}.patch"
        p.write_text(content)
        self.inputs["patches"].append(str(p))

    def validate(self, expected):
        self.manifest.write_text(json.dumps(self.inputs))
        report_dir = self.root / "report"
        self.assertEqual(validator["validate"](self.manifest, report_dir), expected)
        self.assertEqual((self.source / "file").read_text(), "before\nold\nafter\n")
        return json.loads((report_dir / "report.json").read_text())

    def test_ordered_series(self):
        self.add(patch("old", "new"))
        self.add(patch("new", "final"))
        self.assertEqual([p["status"] for p in self.validate(True)["patches"]], ["passed", "passed"])

    def test_conflict_stops_following_patch(self):
        self.add(patch("wrong", "new"))
        self.add(patch("old", "final"))
        self.assertEqual([p["status"] for p in self.validate(False)["patches"]], ["failed", "not_attempted"])

    def test_reversed_or_already_applied(self):
        self.add(patch("old", "new"))
        self.add(patch("old", "new"))
        self.assertEqual(self.validate(False)["patches"][1]["status"], "failed")

    def test_fuzz_rejected(self):
        self.add(patch("old", "new").replace(" before", " wrong context"))
        self.validate(False)

    def test_exact_context_offset_allowed(self):
        self.add(patch("old", "new").replace("@@ -1,3 +1,3 @@", "@@ -2,3 +2,3 @@"))
        self.validate(True)

    def test_unsafe_flags_rejected(self):
        self.add(patch("old", "new"))
        self.inputs["flags"] = ["-p1"]
        self.validate(False)

    def test_missing_patch(self):
        self.inputs["patches"] = [str(self.root / "missing.patch")]
        self.validate(False)

    def test_empty_series(self):
        self.validate(False)

    def test_duplicate_path(self):
        self.add(patch("old", "new"))
        self.inputs["patches"] *= 2
        self.validate(False)


if __name__ == "__main__":
    unittest.main()
