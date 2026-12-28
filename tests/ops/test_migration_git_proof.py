"""Git object authentication and migration compatibility controls."""

import base64
import hashlib
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import migration_git_proof as proof  # noqa: E402
import qualify_isolated_api as qualifier  # noqa: E402


@pytest.fixture
def historical(tmp_path):
    repo = tmp_path / 'repo'
    repo.mkdir()

    def git(*args, data=None):
        return subprocess.run(['git', '-C', str(repo), *args], input=data,
                              capture_output=True, check=True).stdout

    git('init', '-q')
    git('config', 'core.autocrlf', 'false')
    versions = repo / 'app/migrations/versions'
    versions.mkdir(parents=True)
    for name in ('0001_api_foundation.py', '0002_private_storage_permission.py',
                 '0003_processing_jobs.py', 'nested/helper.py'):
        path = versions / name
        path.parent.mkdir(exist_ok=True)
        path.write_text('# ' + name + '\n', encoding='ascii')
    git('add', '.')
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.org',
        '-c', 'core.hooksPath=disabled-hooks', 'commit', '-qm', 'historical')
    revision = git('rev-parse', 'HEAD').decode().strip()
    packet = proof.create(repo, revision)
    inventory = proof.verify(packet, revision)
    bootstrap = {'schema': 'geophysics.service-bootstrap/v1', 'bootstrapped': True,
                 'source_revision': revision, 'database': {'schema_revision': qualifier.LEGACY_HEAD}}
    candidate = {'source_revision': 'b' * 40, 'source': dict(inventory)}
    candidate['source'][qualifier.FORWARD_MIGRATION] = {
        'bytes': 36, 'sha256': qualifier.FORWARD_MIGRATION_SHA256}
    return repo, git, revision, packet, inventory, bootstrap, candidate


def test_complete_tree_bound_to_bootstrap(historical):
    repo, _, revision, packet, inventory, bootstrap, candidate = historical
    for name, item in inventory.items():
        raw = (repo / name).read_bytes()
        assert item == {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    assert 'app/migrations/versions/nested/helper.py' in inventory
    result = qualifier.state_compatibility(bootstrap, candidate, migration_proof=packet)
    assert result['initial_source_revision'] == revision
    assert result['migration_compatibility']['migration'] == qualifier.FORWARD_MIGRATION
    assert len(result['migration_git_proof_sha256']) == 64
    with pytest.raises(ValueError, match='choose'):
        qualifier.state_compatibility(bootstrap, candidate, repo, 'a' * 64, packet)


@pytest.mark.parametrize('fault', ['revision', 'blob', 'tree', 'missing', 'extra', 'encoding'])
def test_rejects_forged_or_incomplete_objects(historical, fault):
    _, _, revision, packet, _, bootstrap, candidate = historical
    packet = {**packet, 'objects': dict(packet['objects'])}
    objects = packet['objects']
    if fault == 'revision':
        bootstrap['source_revision'] = 'c' * 40
    elif fault == 'blob':
        oid = next(k for k, v in objects.items() if base64.b64decode(v).startswith(b'# 0001_api_foundation.py'))
        objects[oid] = base64.b64encode(b'tampered').decode()
    elif fault == 'tree':
        tree = base64.b64decode(objects[revision]).split(b'\n', 1)[0][5:].decode()
        objects[tree] = base64.b64encode(b'tampered').decode()
    elif fault == 'missing':
        del objects[revision]
    elif fault == 'extra':
        objects['f' * 40] = ''
    elif fault == 'encoding':
        objects[revision] += '!'
    with pytest.raises(ValueError):
        qualifier.state_compatibility(bootstrap, candidate, migration_proof=packet)


@pytest.mark.parametrize('fault', ['changed', 'missing', 'extra', 'head', 'forward'])
def test_existing_migration_policy_still_applies(historical, fault):
    _, _, _, packet, inventory, bootstrap, candidate = historical
    name = 'app/migrations/versions/0003_processing_jobs.py'
    if fault == 'changed':
        candidate['source'][name] = {'bytes': 1, 'sha256': 'e' * 64}
    elif fault == 'missing':
        del candidate['source'][name]
    elif fault == 'extra':
        candidate['source']['app/migrations/versions/0005_extra.py'] = {'bytes': 1, 'sha256': 'e' * 64}
    elif fault == 'head':
        bootstrap['database']['schema_revision'] = 'unknown'
    else:
        candidate['source'][qualifier.FORWARD_MIGRATION] = {'bytes': 1, 'sha256': 'e' * 64}
    with pytest.raises(ValueError):
        qualifier.state_compatibility(bootstrap, candidate, migration_proof=packet)


def test_rejects_symlink_in_committed_migration_tree(historical):
    repo, git, _, _, _, _, _ = historical
    oid = git('hash-object', '-w', '--stdin', data=b'elsewhere').decode().strip()
    git('update-index', '--add', '--cacheinfo', f'120000,{oid},app/migrations/versions/link.py')
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.org',
        '-c', 'core.hooksPath=disabled-hooks', 'commit', '-qm', 'symlink')
    with pytest.raises(ValueError, match='regular'):
        proof.create(repo, git('rev-parse', 'HEAD').decode().strip())
