"""Verify the independent authenticated API receipt before service activation."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat

from prepare_service_release import no_links, strict_json

EVIDENCE = Path('/var/lib/geophysics-deploy')
SHA = re.compile(r'[0-9a-f]{64}')


def private_receipt(path: Path, expected: str, filename: str) -> dict:
    if (path.parent.parent != EVIDENCE or path.name != filename
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', path.parent.name)
            or not isinstance(expected, str) or not SHA.fullmatch(expected)):
        raise ValueError('private qualification receipt path or digest differs')
    no_links(path)
    parent = path.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != 0 or parent.st_mode & 0o022:
        raise ValueError('private qualification receipt directory differs')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as handle:
        info = os.fstat(handle.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_size > 1024**2):
            raise ValueError('private qualification receipt permissions or size differ')
        raw = handle.read(1024**2 + 1)
    if len(raw) > 1024**2 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('private qualification receipt hash differs')
    return strict_json(raw, max_bytes=1024**2)


def validate_receipts(api: dict, runtime: dict, manifest: dict, bundle_sha: str,
                      environment_hashes: dict, runtime_sha: str) -> None:
    qualifier_sha = manifest['source']['scripts/qualify_isolated_api.py']['sha256']
    if (runtime.get('schema') != 'geophysics.service-runtime/v2'
            or runtime.get('source_revision') != manifest['source_revision']
            or runtime.get('bundle_sha256') != bundle_sha
            or runtime.get('runtime_installed') is not True or runtime.get('gravity_runtime_installed') is not True):
        raise ValueError('candidate runtime receipt differs')
    if (api.get('schema') != 'geophysics.isolated-api/v1'
            or api.get('source_revision') != manifest['source_revision']
            or api.get('bundle_sha256') != bundle_sha or api.get('runtime_receipt_sha256') != runtime_sha
            or api.get('qualifier_sha256') != qualifier_sha
            or api.get('service_environment_hashes') != environment_hashes
            or api.get('transport_passed') is not True or api.get('stopped') is not True
            or api.get('authenticated_workflows_passed') is not True
            or api.get('qualification_projects_deleted') is not True or api.get('workflow_stage') != 'passed'
            or api.get('activated') is not False or api.get('host_admitted') is not False
            or api.get('full_release_accepted') is not False or 'failure' in api):
        raise ValueError('authenticated API qualification differs')


def verify_binding(binding: dict, manifest: dict, bundle_sha: str, environment_hashes: dict) -> None:
    if not isinstance(binding, dict) or set(binding) != {'path', 'sha256', 'runtime_path', 'runtime_sha256'}:
        raise ValueError('authenticated API qualification binding required')
    api = private_receipt(Path(binding['path']), binding['sha256'], 'qualification.json')
    runtime = private_receipt(Path(binding['runtime_path']), binding['runtime_sha256'], 'runtime.json')
    validate_receipts(api, runtime, manifest, bundle_sha, environment_hashes, binding['runtime_sha256'])
