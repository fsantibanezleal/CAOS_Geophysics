"""Prepare an unprivileged, revision-bound profile source proposal. Never install authority."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess


SOURCE_FILES = (
    "app/profile_linux_exec.py", "scripts/profile_linux_supervisor.py",
    "scripts/profile_linux_child.py", "scripts/process_profile_job.py",
    "scripts/process_supplied_profile.py", "data-pipeline/ert.py",
    "data-pipeline/traveltime.py", "data-pipeline/profile_mesh.py",
    "data-pipeline/supplied_profiles.py", "data-pipeline/sources.py",
    "data/source-ledger.json",
)
LEDGER = "data/source-ledger.json"
MAX_SOURCE = 2 * 1024**2


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def plain_path(path: Path) -> Path:
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("absolute path without parent traversal required")
    for item in (path, *path.parents):
        if item.exists() or item.is_symlink():
            info = item.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError("links and reparse points are forbidden")
    return path


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "--no-replace-objects", "-C", str(repo), *args], capture_output=True,
                          check=True, timeout=30).stdout


def source_blob(repo: Path, revision: str, name: str) -> bytes:
    if name not in SOURCE_FILES:
        raise ValueError("unsupported profile source")
    entry = git(repo, "ls-tree", "-z", revision, "--", name)
    try:
        meta, actual = entry.removesuffix(b"\0").split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
    except (ValueError, UnicodeError):
        raise ValueError("missing Git source: " + name) from None
    if actual != name.encode() or mode != "100644" or kind != "blob":
        raise ValueError("regular tracked source required: " + name)
    size = int(git(repo, "cat-file", "-s", oid))
    if not 0 < size <= MAX_SOURCE:
        raise ValueError("source byte bound exceeded: " + name)
    raw = git(repo, "cat-file", "blob", oid)
    actual_oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if len(raw) != size or actual_oid != oid:
        raise ValueError("Git blob identity differs: " + name)
    return raw


def check_source_contract(raw: bytes) -> None:
    tree = ast.parse(raw)
    values = [node.value for node in tree.body if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "SOURCE_FILES" for t in node.targets)]
    if len(values) != 1 or ast.literal_eval(values[0]) != SOURCE_FILES:
        raise ValueError("unsupported profile source contract")


def verify_commit(repo: Path, revision: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("full revision required")
    if git(repo, "cat-file", "-t", revision).strip() != b"commit":
        raise ValueError("revision must identify a commit")
    commit_size = int(git(repo, "cat-file", "-s", revision))
    if not 0 < commit_size <= MAX_SOURCE:
        raise ValueError("commit byte bound exceeded")
    commit = git(repo, "cat-file", "commit", revision)
    if (len(commit) != commit_size or hashlib.sha1(
            b"commit " + str(len(commit)).encode() + b"\0" + commit).hexdigest() != revision):
        raise ValueError("Git commit identity differs")


def prepare(repo: Path, revision: str, release: Path, release_sha256: str, output: Path,
            *, base_revision: str | None = None) -> dict:
    repo, release, output = map(plain_path, (repo, release, output))
    if not re.fullmatch(r"[0-9a-f]{64}", release_sha256):
        raise ValueError("release SHA-256 required")
    if output.exists() or not output.parent.is_dir() or output.is_relative_to(repo):
        raise ValueError("new output outside the repository required")
    verify_commit(repo, revision)
    bound_revision = base_revision or revision
    if base_revision:
        verify_commit(repo, base_revision)
        if base_revision == revision:
            raise ValueError("overlay must differ from base")
        git(repo, "merge-base", "--is-ancestor", base_revision, revision)
    if release.stat().st_size > 4 * 1024**2:
        raise ValueError("release manifest exceeds bound")
    raw = release.read_bytes()
    if sha(raw) != release_sha256:
        raise ValueError("release manifest digest differs")
    manifest = json.loads(raw, object_pairs_hook=unique_object)
    if manifest.get("source_revision") != bound_revision or type(manifest.get("source")) is not dict:
        raise ValueError("release source revision differs")
    base_blobs = {name: source_blob(repo, bound_revision, name) for name in SOURCE_FILES}
    check_source_contract(base_blobs["app/profile_linux_exec.py"])
    coverage = {}
    for name, body in base_blobs.items():
        record = manifest["source"].get(name)
        if record is None and name == LEDGER:
            coverage[name] = "git_only"
        elif (type(record) is dict and record.get("sha256") == sha(body)
              and record.get("bytes") == len(body)):
            coverage[name] = "release_and_git"
        else:
            raise ValueError("release source binding differs: " + name)
    blobs = ({name: source_blob(repo, revision, name) for name in SOURCE_FILES}
             if base_revision else base_blobs)
    check_source_contract(blobs["app/profile_linux_exec.py"])
    proposal = {
        "schema": "geophysics.profile-candidate-source-proposal/v1",
        "source_revision": revision, "release_sha256": release_sha256,
        "source_hashes": {name: sha(body) for name, body in blobs.items()},
        "coverage": coverage, "installation_authorized": False,
        "protected_host_qualified": False, "production_activated": False,
    }
    if base_revision:
        proposal.update(schema="geophysics.profile-candidate-overlay/v1", base_revision=base_revision,
                        qualification_only=True,
                        overlay_files=sorted(name for name in SOURCE_FILES if blobs[name] != base_blobs[name]))
    output.mkdir()
    source = output / "source"
    for name, body in blobs.items():
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(body)
        if sha(target.read_bytes()) != proposal["source_hashes"][name]:
            raise ValueError("written source differs: " + name)
    with (output / "candidate-binding.json").open("x", encoding="utf-8") as stream:
        json.dump(proposal, stream, sort_keys=True, indent=2)
        stream.write("\n")
    return proposal


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--release-manifest", type=Path, required=True)
    parser.add_argument("--release-sha256", required=True)
    parser.add_argument("--base-revision", help="qualify a Git-bound overlay on the pinned base release only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proposal = prepare(args.repository, args.revision, args.release_manifest, args.release_sha256, args.output,
                       base_revision=args.base_revision)
    print(json.dumps({"source_revision": proposal["source_revision"], "source_files": len(SOURCE_FILES),
                      "installation_authorized": False}, sort_keys=True))


if __name__ == "__main__":
    main()
