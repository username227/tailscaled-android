#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Check the actual four shipping derivations with Nix's rebuild comparison.

Two check-mode invocations per derivation must succeed. Nix rebuilds the
requested derivation and compares its output against the existing store
output; the dependency closure is reused, not rebuilt from scratch. No
release or installation is performed by this script.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import tempfile
import threading
import sys
import zipfile

TARGETS = {
    "tailscaled": "bin/tailscaled",
    "iptables": "bin/xtables-legacy-multi",
    "rsync": "bin/rsync",
    "default": None,
}
ROUNDS = 2


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def installable(target):
    return f".#packages.aarch64-linux.{target}^out"


def build_command(target, *, out_link=None, rebuild=False):
    command = ["nix", "build", "--no-update-lock-file", "--print-build-logs",
               "--print-out-paths", installable(target)]
    if rebuild:
        require(out_link is None, "rebuild must not change output links")
        command += ["--rebuild", "--no-link"]
    else:
        require(out_link is not None, "baseline output must be rooted")
        command += ["--out-link", str(out_link)]
    return command


def read_path(stdout):
    paths = stdout.splitlines()
    require(len(paths) == 1 and paths[0].startswith("/nix/store/"),
            f"expected one Nix output path, got {stdout!r}")
    return Path(paths[0])


def derivation_evidence(graph):
    """Validate legacy and Nix 2.33+ version-4 derivation JSON."""
    require(isinstance(graph, dict), "expected a Nix derivation JSON object")
    version = None
    if "version" in graph or "derivations" in graph:
        version = graph.get("version")
        require(type(version) is int and version == 4,
                f"unsupported Nix derivation JSON version: {version!r}")
        derivations = graph.get("derivations")
    else:
        derivations = graph
    require(isinstance(derivations, dict) and derivations,
            "expected a nonempty Nix derivation map")
    fixed = {}
    for path, drv in sorted(derivations.items()):
        require(path.endswith(".drv") and isinstance(drv, dict),
                f"invalid Nix derivation entry: {path!r}")
        outputs = drv.get("outputs")
        require(isinstance(outputs, dict) and outputs,
                f"invalid Nix derivation outputs: {path}")
        hashes = {}
        for name, entry in outputs.items():
            require(isinstance(entry, dict),
                    f"invalid Nix derivation output: {path}!{name}")
            if "hash" in entry:
                value = entry["hash"]
                require(isinstance(value, str) and value,
                        f"invalid fixed-output hash: {path}!{name}")
                hashes[name] = value
        if hashes:
            fixed[path] = hashes
    require(fixed, "expected fixed-output input hashes in recursive derivation graph")
    canonical = json.dumps(graph, sort_keys=True, separators=(",", ":")).encode()
    return {
        "derivation_json_version": version,
        "derivation_graph_sha256": hashlib.sha256(canonical).hexdigest(),
        "derivation_count": len(derivations),
        "fixed_output_derivations": fixed,
    }


def snapshot(paths, archive):
    """Bind the ZIP and its three member bytes to the actual checked outputs."""
    require(archive.resolve().parent == paths["default"].resolve(),
            "validated archive is not from the checked module derivation")
    require(list(paths["default"].glob("tailscaled-magisk-*.zip")) == [archive.resolve()],
            "expected exactly the validated archive in module output")
    hashes = {"archive": digest(archive)}
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        require(len(names) == len(set(names)), "duplicate ZIP entry")
        for target, member in TARGETS.items():
            if member is None:
                continue
            source = paths[target] / member
            require(source.is_file(), f"missing derivation binary: {source}")
            name = f"system/product/{member}"
            with package.open(name) as stream:
                packed = hashlib.file_digest(stream, "sha256").hexdigest()
            actual = digest(source)
            require(actual == packed, f"archive member differs from {target} output")
            hashes[target] = actual
    return hashes


def check_rounds(paths, archive, report, run, save):
    """Record successful *check-mode* builds, not normal cached build calls."""
    expected = snapshot(paths, archive)
    report["baseline_sha256"] = expected
    report["checks"] = []
    save()
    for round_number in range(1, ROUNDS + 1):
        for target in TARGETS:
            command = build_command(target, rebuild=True)
            check = {"round": round_number, "target": target, "command": command,
                     "status": "running"}
            report["checks"].append(check)
            save()
            try:
                actual = read_path(run(command, f"round-{round_number}-{target}"))
                require(actual == paths[target], f"{target}: output path changed")
                require(snapshot(paths, archive) == expected, "baseline output bytes changed")
            except Exception as exc:
                check.update(status="failed", error=str(exc))
                save()
                raise
            check["status"] = "matched"
            save()
    report["final_sha256"] = snapshot(paths, archive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--report-dir", required=True, type=Path)
    args = parser.parse_args()
    directory = args.report_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    report = {"schema": 1, "status": "failed", "rounds_required": ROUNDS}

    def save():
        (directory / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")

    def run(command, label):
        # Keep Nix's own check-mode diagnostics (including mismatch errors) in
        # both the Actions log and report artifact. stdout is strictly parsed as
        # the path returned by --print-out-paths.
        print("+", *command, flush=True)
        log = directory / f"{label}.log"
        with log.open("w") as out:
            process = subprocess.Popen(command, text=True, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE)
            def tee_stderr():
                for line in process.stderr:
                    out.write(line)
                    out.flush()
                    sys.stderr.write(line)
                    sys.stderr.flush()
            thread = threading.Thread(target=tee_stderr)
            thread.start()
            stdout = process.stdout.read()
            process.wait()
            thread.join()
            out.write(stdout)
        require(process.returncode == 0, f"{label}: Nix exited {process.returncode}; inspect CI log")
        return stdout.strip()

    try:
        require(platform.machine() in ("aarch64", "arm64"), "native ARM64 CI is required")
        require(not output("git", "status", "--porcelain", "--untracked-files=no"),
                "tracked source tree is dirty")
        lock_before = digest("flake.lock")
        report.update(commit=output("git", "rev-parse", "HEAD"),
                      tree=output("git", "rev-parse", "HEAD^{tree}"),
                      machine=platform.machine(), nix=output("nix", "--version"),
                      lock_sha256=lock_before, flake_sha256=digest("flake.nix"),
                      locked_inputs=json.loads(Path("flake.lock").read_text()),
                      patch_sha256={str(p): digest(p) for p in sorted(Path("patches").glob("*.patch"))})
        save()
        with tempfile.TemporaryDirectory(prefix="repro-roots-") as tmp:
            paths = {target: read_path(run(build_command(target, out_link=Path(tmp) / target),
                                           f"baseline-{target}")) for target in TARGETS}
            graph = json.loads(output("nix", "derivation", "show", "--recursive",
                                      "--no-update-lock-file", *map(installable, TARGETS)))
            report.update(output_paths={k: str(v) for k, v in paths.items()},
                          **derivation_evidence(graph),
                          output_info=json.loads(output("nix", "path-info", "--json", *map(str, paths.values()))))
            save()
            check_rounds(paths, args.archive.resolve(), report, run, save)
            require(digest("flake.lock") == lock_before, "lock file changed during verification")
            require(not output("git", "status", "--porcelain", "--untracked-files=no"),
                    "tracked source tree changed during verification")
        report["status"] = "passed"
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        save()
    print(f"PASS: {ROUNDS} Nix check-mode rebuilds for every shipping derivation")


if __name__ == "__main__":
    main()
