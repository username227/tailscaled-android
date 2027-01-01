#!/usr/bin/env python3
"""Test the ZIP validator's rejection paths without installed Android binaries."""
from pathlib import Path
import runpy
import stat
import struct
import tempfile
import unittest
import warnings
import zipfile

validator = runpy.run_path(str(Path(__file__).with_name("package-validation.py")))


def elf(machine=183, interpreter=False, needed=False, align=0x10000,
        data_align=None, incongruent=False, short_memory=False):
    # Header-level fixture only; not a runnable executable.
    types = [1] + ([1] if data_align is not None else []) + ([3] if interpreter else []) + ([2] if needed else [])
    end = 64 + 56 * len(types)
    data = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01" + bytes(9),
                       2, machine, 1, 0x400000, 64, 0, 0, 64, 56, len(types), 0, 0, 0)
    for i, typ in enumerate(types):
        if typ == 1:
            # Use a realistic power-of-two congruent offset/VA pair.
            segment_align = align if i == 0 else data_align
            data += struct.pack("<IIQQQQQQ", typ, 5 if i == 0 else 6, 0,
                                0x401000 if incongruent else 0x400000, 0,
                                64, 32 if short_memory else 64, segment_align)
        else:
            size = 16 if typ == 2 else 1
            data += struct.pack("<IIQQQQQQ", typ, 5, end, 0, 0, size, size, 1)
    data += struct.pack("<qQ", 1, 0) if needed else b"\x00"
    return data


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="zip-validator-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "module"
        self.source.mkdir()
        (self.source / "module.prop").write_text("id=tailscaled\nversion=v@version@\n")
        (self.source / "service.sh").write_text("#!/system/bin/sh\n")
        self.archive = self.root / "tailscaled-magisk-1.2.3.zip"
        self.entries = {"module.prop": (b"id=tailscaled\nversion=v1.2.3\n", 0o644),
                        "service.sh": (b"#!/system/bin/sh\n", 0o755)}
        self.entries.update({name: (elf(), 0o755) for name in validator["BINARIES"]})

    def validate(self, *, duplicate=False, symlink=None):
        with zipfile.ZipFile(self.archive, "w") as z:
            for name, (data, mode) in self.entries.items():
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.external_attr = ((stat.S_IFLNK if name == symlink else stat.S_IFREG) | mode) << 16
                z.writestr(info, data)
                if duplicate and name == "service.sh":
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", UserWarning)
                        z.writestr(info, data)
        dest = self.root / "extracted"
        dest.mkdir(exist_ok=True)
        validator["verify_archive"](self.archive, self.source, dest)

    def test_valid_metadata(self):
        self.validate()

    def test_wrong_architecture(self):
        self.entries[validator["BINARIES"][0]] = elf(machine=62), 0o755
        with self.assertRaisesRegex(AssertionError, "AArch64"):
            self.validate()

    def test_dynamic_interpreter(self):
        self.entries[validator["BINARIES"][0]] = elf(interpreter=True), 0o755
        with self.assertRaisesRegex(AssertionError, "interpreter"):
            self.validate()

    def test_shared_library(self):
        self.entries[validator["BINARIES"][0]] = elf(needed=True), 0o755
        with self.assertRaisesRegex(AssertionError, "DT_NEEDED"):
            self.validate()

    def test_exact_16k_alignment(self):
        for name in validator["BINARIES"]:
            self.entries[name] = elf(align=0x4000), 0o755
        self.validate()

    def test_4k_alignment_rejected_for_every_binary(self):
        for name in validator["BINARIES"]:
            with self.subTest(binary=name):
                self.entries[name] = elf(align=0x1000), 0o755
                with self.assertRaisesRegex(AssertionError, "alignment"):
                    self.validate()
                self.entries[name] = elf(), 0o755

    def test_invalid_power_of_two_alignment(self):
        for align in (0, 1, 0x6000):
            with self.subTest(align=align):
                self.entries[validator["BINARIES"][0]] = elf(align=align), 0o755
                with self.assertRaisesRegex(AssertionError, "alignment"):
                    self.validate()

    def test_incongruent_load_offset(self):
        self.entries[validator["BINARIES"][0]] = elf(incongruent=True), 0o755
        with self.assertRaisesRegex(AssertionError, "not congruent"):
            self.validate()

    def test_nonexecutable_load_also_requires_alignment(self):
        self.entries[validator["BINARIES"][0]] = elf(data_align=0x1000), 0o755
        with self.assertRaisesRegex(AssertionError, "PT_LOAD 1 alignment"):
            self.validate()

    def test_load_filesz_exceeds_memsz(self):
        self.entries[validator["BINARIES"][0]] = elf(short_memory=True), 0o755
        with self.assertRaisesRegex(AssertionError, "filesz exceeds memsz"):
            self.validate()

    def test_wrong_permissions(self):
        self.entries[validator["BINARIES"][0]] = elf(), 0o644
        with self.assertRaisesRegex(AssertionError, "0755"):
            self.validate()

    def test_duplicate(self):
        with self.assertRaisesRegex(AssertionError, "duplicate"):
            self.validate(duplicate=True)

    def test_symlink(self):
        with self.assertRaisesRegex(AssertionError, "regular Unix file"):
            self.validate(symlink="service.sh")

    def test_modified_script(self):
        self.entries["service.sh"] = b"different\n", 0o755
        with self.assertRaisesRegex(AssertionError, "differ from source"):
            self.validate()

    def test_unexpected_entry(self):
        self.entries["../escape"] = b"bad\n", 0o644
        with self.assertRaisesRegex(AssertionError, "archive entries differ"):
            self.validate()

    def test_missing_binary(self):
        del self.entries[validator["BINARIES"][0]]
        with self.assertRaisesRegex(AssertionError, "archive entries differ"):
            self.validate()


if __name__ == "__main__":
    unittest.main()
