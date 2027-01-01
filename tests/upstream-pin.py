#!/usr/bin/env python3
"""Validate a reviewed upstream content pin and optionally an offline release candidate."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re

FIELDS = {"schema", "repository", "version", "tag", "commit", "sourceHash",
          "vendorHash", "goModSha256", "goSumSha256", "basePatches"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stable_version(value):
    require(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]*\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", value),
            "expected an exact stable version, without suffix")
    parts = tuple(map(int, value.split(".")))
    require(parts[1] % 2 == 0, "odd-minor unstable version")
    return parts


def fixed_hash(value):
    require(isinstance(value, str) and value.startswith("sha256-"), "expected sha256 SRI hash")
    try:
        digest = base64.b64decode(value[7:], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("invalid SRI hash") from exc
    require(len(digest) == 32 and base64.b64encode(digest).decode() == value[7:],
            "expected canonical 32-byte sha256 SRI hash")


def hex_hash(value, size, label):
    require(isinstance(value, str) and re.fullmatch(f"[0-9a-f]{{{size}}}", value),
            f"invalid {label}")


def validate_pin(pin):
    require(isinstance(pin, dict) and set(pin) == FIELDS and type(pin["schema"]) is int and pin["schema"] == 1,
            "invalid pin schema")
    require(pin["repository"] == "tailscale/tailscale", "unexpected upstream repository")
    stable_version(pin["version"])
    require(pin["tag"] == "v" + pin["version"], "tag/version mismatch")
    hex_hash(pin["commit"], 40, "source commit")
    for field in ("sourceHash", "vendorHash"):
        fixed_hash(pin[field])
    for field in ("goModSha256", "goSumSha256"):
        hex_hash(pin[field], 64, field)
    require(isinstance(pin["basePatches"], list), "invalid base patch inventory")
    commits = set()
    for patch in pin["basePatches"]:
        require(isinstance(patch, dict) and set(patch) == {"commit", "hash"}, "invalid base patch")
        hex_hash(patch["commit"], 40, "base patch commit")
        fixed_hash(patch["hash"])
        require(patch["commit"] not in commits, "duplicate base patch")
        commits.add(patch["commit"])


def validate_source(pin, manifest):
    require(manifest.get("stage") == "source" and manifest.get("version") == pin["version"]
            and manifest.get("upstream") == pin, "Nix manifest does not match upstream pin")
    source = Path(manifest["source"])
    require((source / "VERSION.txt").read_text().strip() == pin["version"], "upstream VERSION.txt mismatch")
    for name, key in (("go.mod", "goModSha256"), ("go.sum", "goSumSha256")):
        require(hashlib.sha256((source / name).read_bytes()).hexdigest() == pin[key], f"{name} hash mismatch")


def select_candidate(pin, release, stable_track_version):
    """Compare a GitHub release record with the official Android stable track.
    Deliberately offline; never fetch, modify the pin, or trigger a release.
    """
    validate_pin(pin)
    require(isinstance(release, dict) and release.get("draft") is False and release.get("prerelease") is False,
            "draft or prerelease is not eligible")
    require(isinstance(release.get("published_at"), str) and release["published_at"], "release is not published")
    tag = release.get("tag_name")
    require(isinstance(tag, str) and tag.startswith("v"), "missing release tag")
    candidate = stable_version(tag[1:])
    require(tag[1:] == stable_track_version, "GitHub release does not match Android stable track")
    active = stable_version(pin["version"])
    require(candidate >= active, "refusing a downgrade")
    return tag if candidate > active else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pin", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--candidate-release", type=Path)
    parser.add_argument("--stable-version")
    parser.add_argument("--print-version", action="store_true")
    args = parser.parse_args()
    try:
        pin = json.loads(args.pin.read_text())
        validate_pin(pin)
        if args.manifest:
            validate_source(pin, json.loads(args.manifest.read_text()))
        require(bool(args.candidate_release) == bool(args.stable_version), "candidate requires stable-track version")
        if args.candidate_release:
            candidate = select_candidate(pin, json.loads(args.candidate_release.read_text()), args.stable_version)
            print(candidate or "already pinned")
        elif args.print_version:
            print(pin["version"])
        else:
            print(f"Verified upstream pin {pin['tag']} @ {pin['commit']}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")


if __name__ == "__main__":
    main()
