"""Source proposal tests. No installed authority or privileged process is exercised."""

import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from scripts import prepare_profile_candidate_binding as binding


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def candidate(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                              check=True).stdout

    git("init", "-q")
    bodies = {name: (f"# {name}\n").encode() for name in binding.SOURCE_FILES}
    bodies["app/profile_linux_exec.py"] = f"SOURCE_FILES = {binding.SOURCE_FILES!r}\n".encode()
    for name, body in bodies.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    git("-c", "core.autocrlf=false", "add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.org",
        "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
    revision = git("rev-parse", "HEAD").decode().strip()
    manifest = {"source_revision": revision, "source": {
        name: {"sha256": digest(body), "bytes": len(body)}
        for name, body in bodies.items() if name != binding.LEDGER}}
    release = tmp_path / "release.json"
    release.write_text(json.dumps(manifest), encoding="utf-8")
    return repo, revision, release, bodies, tmp_path / "proposal"


def test_proposal_binds_git_and_release_without_installing(candidate):
    repo, rev, release, bodies, out = candidate
    # Dirty checkout content must not replace the committed bytes.
    (repo / "data-pipeline/ert.py").write_bytes(b"uncommitted")
    result = binding.prepare(repo, rev, release, digest(release.read_bytes()), out)
    assert result["coverage"][binding.LEDGER] == "git_only"
    assert result["installation_authorized"] is False
    assert result["protected_host_qualified"] is False
    assert result["production_activated"] is False
    for name, body in bodies.items():
        assert (out / "source" / name).read_bytes() == body
        assert result["source_hashes"][name] == digest(body)
    assert json.loads((out / "candidate-binding.json").read_text()) == result
    with pytest.raises(ValueError, match="new output"):
        binding.prepare(repo, rev, release, digest(release.read_bytes()), out)


@pytest.mark.parametrize("damage", ["digest", "revision", "missing", "changed", "duplicate", "inside"])
def test_rejects_unbound_proposal_before_writing(candidate, damage):
    repo, rev, release, _, out = candidate
    manifest = json.loads(release.read_bytes())
    if damage == "revision":
        manifest["source_revision"] = "0" * 40
    elif damage == "missing":
        del manifest["source"]["data-pipeline/ert.py"]
    elif damage == "changed":
        manifest["source"]["data-pipeline/ert.py"]["sha256"] = "0" * 64
    elif damage == "inside":
        out = repo / "proposal"
    release.write_text(json.dumps(manifest), encoding="utf-8")
    if damage == "duplicate":
        release.write_bytes(b'{"source_revision":"x","source_revision":"y"}')
    expected = "0" * 64 if damage == "digest" else digest(release.read_bytes())
    with pytest.raises(ValueError):
        binding.prepare(repo, rev, release, expected, out)
    assert not out.exists()


def test_rejects_unreviewed_source_contract():
    with pytest.raises(ValueError, match="unsupported profile source contract"):
        binding.check_source_contract(b"SOURCE_FILES = ('other.py',)")


def test_git_replace_cannot_change_the_unbundled_ledger(candidate):
    repo, rev, release, bodies, out = candidate
    (repo / binding.LEDGER).write_bytes(b"replacement ledger")

    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)

    git("add", binding.LEDGER)
    git("-c", "user.name=Test", "-c", "user.email=test@example.org",
        "-c", "commit.gpgsign=false", "commit", "-qm", "replacement")
    replacement = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"]).decode().strip()
    git("replace", rev, replacement)
    binding.prepare(repo, rev, release, digest(release.read_bytes()), out)
    assert (out / "source" / binding.LEDGER).read_bytes() == bodies[binding.LEDGER]


def test_overlay_is_bound_to_both_base_release_and_new_commit(candidate):
    repo, base, release, bodies, out = candidate
    (repo / "data-pipeline/ert.py").write_bytes(b"candidate source\n")
    def git(*args):
        return subprocess.run(["git","-C",str(repo),*args],capture_output=True,check=True).stdout
    git("add","data-pipeline/ert.py")
    git("-c","user.name=Test","-c","user.email=test@example.org","-c","commit.gpgsign=false","commit","-qm","overlay")
    revision = git("rev-parse","HEAD").decode().strip()
    result = binding.prepare(repo,revision,release,digest(release.read_bytes()),out,base_revision=base)
    assert result["qualification_only"] is True and result["production_activated"] is False
    assert result["base_revision"] == base and result["source_revision"] == revision
    assert result["overlay_files"] == ["data-pipeline/ert.py"]
    assert (out/"source/data-pipeline/ert.py").read_bytes() == b"candidate source\n"
    with pytest.raises(ValueError,match="overlay must differ"):
        binding.prepare(repo,base,release,digest(release.read_bytes()),out.with_name("other"),base_revision=base)
