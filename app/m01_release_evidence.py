"""Read-only M01 release identity evidence. This is never host admission.

The caller must supply the bytes already verified by the operator binding.
The release inventory does not attest an installed interpreter or a host.
"""

from dataclasses import dataclass
import hashlib
import re

from app.physical_contract import digest, require, sha


M01_SOURCES = (
    'app/physical_compute.py',
    'app/physical_contract.py',
    'app/physical_linux_local.py',
    'scripts/physical_local_child.py',
    'scripts/process_physical_job.py',
)


@dataclass(frozen=True)
class M01ReleaseEvidence:
    release_sha256: str
    source_revision: str
    source_hashes: tuple[tuple[str, str], ...]


def m01_release_evidence(release_raw: bytes, expected_sha256: str) -> M01ReleaseEvidence:
    """Extract bounded source identities from an operator-pinned release.

    Missing members remain missing and cannot satisfy local binding checks.
    """
    from app.operator_runtime import _strict_json, RELEASE_CAP

    require(hashlib.sha256(release_raw).hexdigest() == sha(expected_sha256),
            'm01_release_digest')
    release = _strict_json(release_raw, cap=RELEASE_CAP, code='m01_release')
    require(set(release) == {'schema', 'source_revision', 'qualification_only',
                             'full_release_accepted', 'source', 'web'}
            and release['schema'] == 'geophysics.service-release/v1'
            and release['qualification_only'] is True and release['full_release_accepted'] is False
            and type(release['source_revision']) is str
            and re.fullmatch('[0-9a-f]{40}', release['source_revision'])
            and type(release['source']) is dict, 'm01_release_schema')
    hashes = []
    for name in M01_SOURCES:
        if name not in release['source']:
            continue
        record = release['source'][name]
        require(type(record) is dict and set(record) == {'bytes', 'sha256'}
                and type(record['bytes']) is int and 0 < record['bytes'] <= 64 * 1024 * 1024,
                'm01_release_member')
        hashes.append((name, sha(record['sha256'])))
    return M01ReleaseEvidence(expected_sha256, release['source_revision'], tuple(hashes))


def check_local_release_binding(evidence: M01ReleaseEvidence, binding) -> None:
    """Check local child/launcher pins against the release, without authorizing it.

    Runtime interpreter and actual on-disk source checks remain the runner's
    responsibility. This check confers no production execution capability.
    """
    from app.physical_linux_local import LinuxRuntimeBinding

    require(type(evidence) is M01ReleaseEvidence and type(binding) is LinuxRuntimeBinding,
            'm01_release_binding_type')
    hashes = dict(evidence.source_hashes)
    require(set(hashes) == set(M01_SOURCES), 'm01_release_sources_missing')
    require(hashes['scripts/physical_local_child.py'] == sha(binding.launcher_sha256)
            and hashes['scripts/process_physical_job.py'] == sha(binding.child_sha256),
            'm01_release_local_source_mismatch')


from app.physical_linux_local import (  # noqa: E402
    LinuxRuntimeBinding, LinuxScientificAuthority, PinnedLocalScientificAuthority, ROOT, _file_hash,
)
from app.physical_dispatcher import ScientificBinding  # noqa: E402


class ReleaseCheckedLocalAuthority(LinuxScientificAuthority):
    """Explicit local-only wrapper. Never installed by the production loader."""

    def __init__(self, evidence, local_authority):
        require(type(evidence) is M01ReleaseEvidence
                and type(local_authority) is PinnedLocalScientificAuthority,
                'm01_release_binding_type')
        self.evidence, self.local_authority = evidence, local_authority

    def authorize(self, method_id, approved_manifests):
        binding = self.local_authority.authorize(method_id, approved_manifests)
        if binding is None:
            return None
        check_local_release_binding(self.evidence, binding)
        for name, expected in self.evidence.source_hashes:
            require(_file_hash(ROOT / name) == expected, 'm01_release_installed_source_mismatch')
        receipt = digest(dict(schema='geophysics.m01-local-release-binding/v1',
                              release_sha256=self.evidence.release_sha256,
                              source_revision=self.evidence.source_revision,
                              local_receipt_sha256=binding.scientific.admission_receipt_sha256,
                              manifest_sha256=digest(binding.scientific.manifest)))
        return LinuxRuntimeBinding(ScientificBinding(binding.scientific.manifest, receipt),
                                   binding.python, binding.python_sha256,
                                   binding.launcher_sha256, binding.child_sha256)
