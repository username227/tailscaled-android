#!/usr/bin/env python3
"""Strict, ordered patch preflight against immutable Nix build inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

FLAGS = ["-p1", "--fuzz=0", "--forward"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def writable_copy(source, target):
    shutil.copytree(source, target, symlinks=True)
    for root, dirs, files in os.walk(target):
        for path in [Path(root), *(Path(root) / name for name in dirs + files)]:
            if not path.is_symlink():
                path.chmod(stat.S_IMODE(path.stat().st_mode) | stat.S_IWUSR)


def validate(manifest, report_dir):
    report_dir.mkdir(parents=True, exist_ok=True)
    report = {"schema": 1, "status": "failed", "patches": []}
    try:
        inputs = json.loads(manifest.read_text())
        require(isinstance(inputs, dict), "invalid input manifest")
        for key in ("stage", "version", "nixpkgsRev", "source"):
            require(isinstance(inputs.get(key), str) and inputs[key], f"missing {key}")
            report[key] = inputs[key]
        require(inputs["stage"] in ("source", "vendor-netlink"), "unknown patch stage")
        require(inputs.get("flags") == FLAGS, "unexpected patch flags")
        report["flags"] = FLAGS
        if "upstream" in inputs:
            report["upstream"] = inputs["upstream"]
        source = Path(inputs["source"])
        require(source.is_dir(), f"source directory missing: {source}")
        patches = inputs.get("patches")
        require(isinstance(patches, list) and patches and
                all(isinstance(p, str) and p for p in patches), "empty or invalid patch list")
        require(len(patches) == len(set(patches)), "duplicate patch input")
        for i, raw in enumerate(patches, start=1):
            path = Path(raw)
            require(path.is_file(), f"patch missing: {path}")
            report["patches"].append({
                "index": i, "path": raw, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "status": "not_attempted", "log": f"{i:03d}.log",
            })
        with tempfile.TemporaryDirectory(prefix="patch-preflight-") as tmp:
            work = Path(tmp) / "source"
            writable_copy(source, work)
            for item in report["patches"]:
                path = Path(item["path"])
                print(f"[{item['index']}/{len(patches)}] {path.name}", flush=True)
                # Fail closed even if the process times out or cannot start.
                item["status"] = "failed"
                with path.open("rb") as stream:
                    result = subprocess.run(
                        ["patch", "--batch", *FLAGS], cwd=work, stdin=stream,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        env={**os.environ, "LC_ALL": "C"}, timeout=120,
                    )
                output = result.stdout.decode(errors="replace")
                (report_dir / item["log"]).write_text(output)
                print(output, end="", flush=True)
                item["returncode"] = result.returncode
                item["status"] = "passed" if result.returncode == 0 else "failed"
                require(result.returncode == 0, f"patch failed: {path.name}")
        report["status"] = "passed"
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        report["error"] = str(exc)
        print(f"FAIL: {exc}", flush=True)
    finally:
        (report_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report["status"] == "passed"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("report_dir", type=Path)
    args = parser.parse_args()
    raise SystemExit(0 if validate(args.manifest, args.report_dir) else 1)


if __name__ == "__main__":
    main()
