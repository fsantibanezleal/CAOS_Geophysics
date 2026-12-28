"""Portable release evidence controls. No host or scientific child is activated."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from app.m01_release_evidence import (M01_SOURCES, ReleaseCheckedLocalAuthority,
    check_local_release_binding, m01_release_evidence)
from app.physical_contract import CORRECTION, canonical
from app.physical_dispatcher import ScientificBinding
from app.physical_linux_local import LinuxRuntimeBinding, PinnedLocalScientificAuthority, ROOT


def _release():
    source = {}
    for name in M01_SOURCES:
        raw = (ROOT / name).read_bytes()
        source[name] = dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
    return dict(schema='geophysics.service-release/v1', source_revision='a'*40,
                qualification_only=True, full_release_accepted=False, source=source, web={})


def _evidence(release):
    raw = canonical(release)
    return m01_release_evidence(raw, sha256(raw).hexdigest())


def _binding(release):
    sources = release['source']
    return LinuxRuntimeBinding(ScientificBinding({'method': CORRECTION}, 'b'*64),
        Path(__file__).resolve(), 'c'*64, sources['scripts/physical_local_child.py']['sha256'],
        sources['scripts/process_physical_job.py']['sha256'])


def test_release_checked_local_binding_is_bound_to_release_and_local_receipt(monkeypatch):
    release = _release()
    binding = _binding(release)
    monkeypatch.setattr(PinnedLocalScientificAuthority, 'authorize', lambda *args: binding)
    local = PinnedLocalScientificAuthority(Path(__file__).resolve(), 'd'*64)
    first = ReleaseCheckedLocalAuthority(_evidence(release), local).authorize(CORRECTION, {})
    release['source_revision'] = 'e'*40
    second = ReleaseCheckedLocalAuthority(_evidence(release), local).authorize(CORRECTION, {})
    assert first.scientific.manifest == binding.scientific.manifest
    assert first.scientific.admission_receipt_sha256 != second.scientific.admission_receipt_sha256
    assert first.scientific.admission_receipt_sha256 != binding.scientific.admission_receipt_sha256


def test_release_evidence_rejects_missing_changed_or_unpinned_sources():
    release = _release()
    raw = canonical(release)
    with pytest.raises(ValueError, match='m01_release_digest'):
        m01_release_evidence(raw, '0'*64)
    binding = _binding(release)
    with pytest.raises(ValueError, match='m01_release_local_source_mismatch'):
        check_local_release_binding(_evidence(release), replace(binding, child_sha256='0'*64))
    del release['source']['app/physical_compute.py']
    with pytest.raises(ValueError, match='m01_release_sources_missing'):
        check_local_release_binding(_evidence(release), binding)


def test_release_inventory_cannot_activate_or_replace_local_authority(monkeypatch):
    release = _release()
    local = PinnedLocalScientificAuthority(Path(__file__).resolve(), 'd'*64)
    monkeypatch.setattr(PinnedLocalScientificAuthority, 'authorize', lambda *args: None)
    assert ReleaseCheckedLocalAuthority(_evidence(release), local).authorize(CORRECTION, {}) is None
    with pytest.raises(ValueError, match='m01_release_binding_type'):
        ReleaseCheckedLocalAuthority(_evidence(release), object())


def test_installed_source_mismatch_fails_closed(monkeypatch):
    release = _release()
    binding = _binding(release)
    release['source']['app/physical_compute.py']['sha256'] = '0'*64
    monkeypatch.setattr(PinnedLocalScientificAuthority, 'authorize', lambda *args: binding)
    local = PinnedLocalScientificAuthority(Path(__file__).resolve(), 'd'*64)
    with pytest.raises(ValueError, match='m01_release_installed_source_mismatch'):
        ReleaseCheckedLocalAuthority(_evidence(release), local).authorize(CORRECTION, {})
