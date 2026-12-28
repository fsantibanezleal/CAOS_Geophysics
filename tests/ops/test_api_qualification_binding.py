"""Activation must bind independent authenticated API evidence to the candidate."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import verify_api_qualification as binding  # noqa: E402


def receipts():
    manifest = {'source_revision': 'a' * 40, 'source': {
        'scripts/qualify_isolated_api.py': {'sha256': 'b' * 64}}}
    env = {'api.env': 'c' * 64, 'worker.env': 'd' * 64}
    runtime = {'schema': 'geophysics.service-runtime/v2', 'source_revision': 'a' * 40,
               'bundle_sha256': 'e' * 64, 'runtime_installed': True, 'gravity_runtime_installed': True}
    api = {'schema': 'geophysics.isolated-api/v1', 'source_revision': 'a' * 40,
           'bundle_sha256': 'e' * 64, 'runtime_receipt_sha256': 'f' * 64,
           'qualifier_sha256': 'b' * 64, 'service_environment_hashes': env,
           'transport_passed': True, 'stopped': True, 'authenticated_workflows_passed': True,
           'qualification_projects_deleted': True, 'workflow_stage': 'passed',
           'activated': False, 'host_admitted': False, 'full_release_accepted': False}
    return api, runtime, manifest, env


def test_bound_authenticated_receipts_pass():
    api, runtime, manifest, env = receipts()
    binding.validate_receipts(api, runtime, manifest, 'e' * 64, env, 'f' * 64)


@pytest.mark.parametrize(('field', 'value'), [
    ('source_revision', '0' * 40), ('bundle_sha256', '0' * 64),
    ('runtime_receipt_sha256', '0' * 64), ('qualifier_sha256', '0' * 64),
    ('service_environment_hashes', {}), ('transport_passed', False), ('stopped', False),
    ('authenticated_workflows_passed', False), ('qualification_projects_deleted', False),
    ('workflow_stage', 'pending'), ('activated', True), ('host_admitted', True),
    ('full_release_accepted', True), ('failure', 'retained'),
])
def test_rejects_unbound_or_incomplete_api(field, value):
    api, runtime, manifest, env = receipts()
    api[field] = value
    with pytest.raises(ValueError):
        binding.validate_receipts(api, runtime, manifest, 'e' * 64, env, 'f' * 64)


@pytest.mark.parametrize('field', ['runtime_installed', 'gravity_runtime_installed', 'source_revision'])
def test_rejects_wrong_runtime(field):
    api, runtime, manifest, env = receipts()
    runtime[field] = False
    with pytest.raises(ValueError):
        binding.validate_receipts(api, runtime, manifest, 'e' * 64, env, 'f' * 64)


def test_requires_exact_binding_fields():
    for value in (None, {}, {'path': '/tmp/qualification.json'}, {'extra': True}):
        with pytest.raises(ValueError):
            binding.verify_binding(value, {}, '', {})
