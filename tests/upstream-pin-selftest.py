#!/usr/bin/env python3
"""Pin validation and fail-closed offline release selection tests."""
import copy
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest

validator = runpy.run_path(str(Path(__file__).with_name("upstream-pin.py")))
PIN = Path(__file__).resolve().parents[1] / "upstream/tailscale.json"


class PinTests(unittest.TestCase):
    def setUp(self):
        # The selection fixtures must remain valid after the real pin advances.
        self.pin = json.loads(PIN.read_text())
        self.pin["version"] = "1.104.7"
        self.pin["tag"] = "v1.104.7"
        self.pin["basePatches"] = [{"commit": "a" * 40, "hash": self.pin["sourceHash"]}]

    def test_real_pin(self):
        validator["validate_pin"](json.loads(PIN.read_text()))

    def test_invalid_pin_rejected(self):
        for key, value in (("tag", "v0.0.0"), ("commit", "main"), ("version", "1.105.0"),
                           ("sourceHash", "sha256-"), ("vendorHash", "not-a-hash"),
                           ("goModSha256", "x"), ("repository", "other/repo"),
                           ("basePatches", [self.pin["basePatches"][0]] * 2)):
            with self.subTest(key=key):
                pin = copy.deepcopy(self.pin)
                pin[key] = value
                with self.assertRaises(ValueError):
                    validator["validate_pin"](pin)

    def test_source_content_matches(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "VERSION.txt").write_text(self.pin["version"] + "\n")
            for name, key in (("go.mod", "goModSha256"), ("go.sum", "goSumSha256")):
                (path / name).write_text(name)
                self.pin[key] = hashlib.sha256(name.encode()).hexdigest()
            manifest = {"stage": "source", "version": self.pin["version"], "upstream": self.pin, "source": d}
            validator["validate_source"](self.pin, manifest)
            (path / "go.sum").write_text("changed")
            with self.assertRaisesRegex(ValueError, "go.sum hash mismatch"):
                validator["validate_source"](self.pin, manifest)

    def release(self, tag, **kwargs):
        return dict(tag_name=tag, draft=False, prerelease=False, published_at="2026-12-16T21:35:46Z") | kwargs

    def test_candidate_newer(self):
        self.assertEqual(validator["select_candidate"](self.pin, self.release("v1.106.7"), "1.106.7"), "v1.106.7")

    def test_same_pin_no_update(self):
        self.assertIsNone(validator["select_candidate"](self.pin, self.release(self.pin["tag"]), self.pin["version"]))

    def test_draft_prerelease_unstable_mismatch_downgrade(self):
        for release, track in ((self.release("v1.106.7", draft=True), "1.106.7"),
                               (self.release("v1.106.7", prerelease=True), "1.106.7"),
                               (self.release("v1.105.0"), "1.105.0"),
                               (self.release("v1.106.7-rc.1"), "1.106.7-rc.1"),
                               (self.release("v1.106.7"), "1.106.6"),
                               (self.release("v1.104.6"), "1.104.6"),
                               (self.release("v1.106.7", published_at=None), "1.106.7")):
            with self.subTest(release=release, track=track):
                with self.assertRaises(ValueError):
                    validator["select_candidate"](self.pin, release, track)


if __name__ == "__main__":
    unittest.main()
