#!/usr/bin/env python3
"""Validate the final Magisk ZIP (not just its source/build directory)."""
import argparse
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import subprocess
import tempfile
import zipfile

BIN = "system/product/bin/"
BINARIES = tuple(BIN + name for name in ("tailscaled", "xtables-legacy-multi", "rsync"))
ANDROID_PAGE_SIZE = 16 * 1024
EXEC_SCRIPTS = {"META-INF/com/google/android/update-binary", "service.sh", "uninstall.sh"}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def check_static_arm64(name, data):
    # Check the ELF image itself without requiring a cross-target readelf.
    require(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01", f"{name}: not ELF64 little endian")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    _, kind, machine, version, entry, phoff, _, _, _, phsize, phnum, *_ = header
    require(kind in (2, 3) and machine == 183 and version == 1 and entry != 0,
            f"{name}: not an executable AArch64 ELF")
    require(phsize == 56 and phnum > 0 and phoff + phsize * phnum <= len(data),
            f"{name}: invalid program headers")
    has_executable_load = False
    load_alignments = []
    for i in range(phnum):
        typ, flags, offset, vaddr, _, size, memsz, align = struct.unpack_from(
            "<IIQQQQQQ", data, phoff + i * phsize)
        require(offset + size <= len(data), f"{name}: invalid program segment")
        if typ == 1:  # PT_LOAD, including data and read-only segments.
            require(size <= memsz, f"{name}: PT_LOAD {i} filesz exceeds memsz")
            require(align >= ANDROID_PAGE_SIZE and align & (align - 1) == 0,
                    f"{name}: PT_LOAD {i} alignment {align:#x} is not a power of two >= 16 KiB")
            require((vaddr - offset) % align == 0,
                    f"{name}: PT_LOAD {i} file offset/virtual address not congruent modulo {align:#x}")
            load_alignments.append(align)
            if flags & 1:
                has_executable_load = True
        require(typ != 3, f"{name}: dynamically loaded interpreter")
        if typ == 2:
            require(size % 16 == 0, f"{name}: malformed dynamic table")
            for pos in range(offset, offset + size, 16):
                tag, _ = struct.unpack_from("<qQ", data, pos)
                if tag == 0:
                    break
                require(tag != 1, f"{name}: has DT_NEEDED shared library")
    require(has_executable_load, f"{name}: no executable load segment")
    print(f"{name}: {len(load_alignments)} PT_LOAD segment(s), minimum alignment "
          f"{min(load_alignments):#x}; 4/16 KiB ELF alignment and congruence verified")


def verify_archive(archive, source, destination):
    match = re.fullmatch(r"tailscaled-magisk-([0-9][0-9A-Za-z.+-]*)\.zip", archive.name)
    require(match is not None, f"unexpected archive filename: {archive.name}")
    version = match[1]
    expected = {p.relative_to(source).as_posix(): p for p in source.rglob("*") if p.is_file()}
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        require(len(names) == len(set(names)), "duplicate ZIP entries")
        require(set(names) == set(expected) | set(BINARIES), f"archive entries differ: {set(names) ^ (set(expected) | set(BINARIES))}")
        require(z.testzip() is None, "ZIP CRC validation failed")
        for entry in infos:
            name = entry.filename
            path = PurePosixPath(name)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in name, f"unsafe archive path: {name}")
            mode = entry.external_attr >> 16
            require(entry.create_system == 3 and stat.S_ISREG(mode), f"{name}: not a regular Unix file")
            require(not mode & 0o7022 and not entry.flag_bits & 1, f"{name}: unsafe mode or encrypted")
            if name in BINARIES or name in EXEC_SCRIPTS:
                require(stat.S_IMODE(mode) == 0o755, f"{name}: executable mode is not 0755")
            data = z.read(entry)
            if name in BINARIES:
                check_static_arm64(name, data)
            else:
                original = expected[name].read_bytes()
                if name == "module.prop":
                    original = original.replace(b"@version@", version.encode())
                    require(b"\nversion=v" + version.encode() + b"\n" in data and b"@version@" not in data,
                            "module version not substituted")
                    require(data.startswith(b"id=tailscaled\n"), "module ID changed")
                require(data == original, f"{name}: packaged bytes differ from source")
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(stat.S_IMODE(mode))
    print(f"Verified archive layout, exact shipped script bytes, {version=} and static AArch64 binaries")
    return version


def smoke_versions(directory, version):
    # Version queries only; never start a daemon or touch host network state.
    bin_dir = directory / BIN
    for name, target in (("tailscale", "tailscaled"), ("iptables", "xtables-legacy-multi"),
                         ("ip6tables", "xtables-legacy-multi")):
        (bin_dir / name).symlink_to(target)
    for name, args, expected in (
        ("tailscaled", ["--version"], version),
        ("tailscale", ["version"], version),
        ("iptables", ["--version"], "(legacy)"),
        ("ip6tables", ["--version"], "(legacy)"),
        ("rsync", ["--version"], "rsync"),
    ):
        result = subprocess.run([str(bin_dir / name), *args], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                check=True, timeout=15, env={"PATH": os.defpath, "LC_ALL": "C"})
        require(expected in result.stdout, f"{name}: unexpected version output: {result.stdout}")
        print(f"{name}: {result.stdout.splitlines()[0]}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("module_source", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="magisk-zip-") as tmp:
        directory = Path(tmp)
        version = verify_archive(args.archive, args.module_source, directory)
        if args.smoke:
            smoke_versions(directory, version)


if __name__ == "__main__":
    main()
