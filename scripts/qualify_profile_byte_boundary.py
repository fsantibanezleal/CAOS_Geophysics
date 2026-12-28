"""Run one exact-byte upper-bound case per profile method on the isolated lane."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

BASE = Path('/opt/fasl-admission/geophysics/control-5029b2fc')
EVIDENCE = Path('/var/lib/geophysics-deploy')
CUSTODY = Path('/srv/fasl-data/geophysics-profile-control-custody-control-5029b2fc')
CONFIG = Path('/etc/fasl/geophysics-profile-host-control-v1.json')
CONFIG_SHA = '51743035ff63a6ff02c8c67676f8cb9009dd38016a9ffe762de63f8d9c502c71'
BINDING_SHA = 'cbb6337d13f283afb2e253da0fab8a3ce709e3f895e3ee31a023ca6bcd9eefb0'
LIMIT = 1_000_000


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok):
    if not ok:
        raise ValueError('byte_boundary_refused')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def worker(overlay):
    require(os.geteuid() != 0 and sha(Path(__file__).read_bytes()) == overlay)
    sys.path[:0] = [str(BASE/'source'), str(BASE/'source/tests/api'), str(BASE/'source/data-pipeline')]
    driver = load('control_driver', BASE/'source/scripts/profile_host_controls_driver.py')
    driver.BASE, driver.EXPECTED = BASE, CONFIG_SHA
    config = driver.bind()
    os.environ['GEOPHYSICS_DB_PATH'] = str(Path(config['data_root'])/'api.sqlite3')
    from fastapi.testclient import TestClient
    from app.server import create_app
    from app.bundle import verify_bundle
    from app.processing_contract import canonical_bytes
    from tests.api.conftest import ApiHarness
    from tests.api.test_local_auth import login
    from test_profile_jobs import owned_dataset
    from test_profile_uploads import upload_fixture
    import ert, traveltime
    async def capture(*_):
        raise ValueError('unexpected_message')
    settings = driver.settings_for(config)
    app = create_app(settings, capture)
    rows = []
    with TestClient(app) as client:
        harness = ApiHarness(client, app, settings, [])
        require(login(harness, username='profile-control-owner@example.org').status_code == 204)
        for method, name, sensors, count, parse in (
                ('ert_ohm','slagdump.ohm',38,222,ert.parse_ohm_bytes),
                ('traveltime_sgt','koenigsee.sgt',63,714,traveltime.parse_sgt_bytes)):
            original = (driver.INPUT_BASE/name).read_bytes()
            manifest = json.loads(driver.INPUT_MANIFEST.read_bytes())
            require(sha(driver.INPUT_MANIFEST.read_bytes()) == 'bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0' and
                    sha(original) == manifest['inputs'][name] and len(original) < LIMIT)
            # Whitespace changes byte identity while preserving the scientific rows.
            raw = original + b' '*(LIMIT-len(original))
            parse(raw)
            for invalid in (raw+b' ', raw[:-1]+b'\xff'):
                try:
                    parse(invalid)
                except ValueError:
                    pass
                else:
                    raise ValueError('invalid_boundary_accepted')
            project, asset, dataset, meta = owned_dataset(harness, raw, method, sensors, count)
            path = '/api/projects/'+project['id']+'/jobs'
            response = harness.request('POST', path, json=dict(dataset_id=dataset['dataset_id'], method_id=meta['method'], parameters={}))
            require(response.status_code == 202)
            job = response.json()['job_id']
            require(str(uuid.UUID(job)) == job)
            child = subprocess.Popen([sys.executable,'-I','-B',str(BASE/'source/scripts/profile_host_controls_driver.py'),
                                      'worker',str(BASE),CONFIG_SHA],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            require(driver.finish(child) == job)
            state = client.get(path+'/'+job).json()
            require(state['state'] == 'succeeded')
            result = client.get(state['result_url']).json()
            require(result['numerical_verdict'] == 'passed' and verify_bundle(client.get(path+'/'+job+'/export').content)[2] == result)
            require(client.get(asset['download_url']).content == raw)
            _, metadata = upload_fixture(method)
            metadata['source'].update(expected_bytes=LIMIT+1, expected_sha256=sha(raw+b' '))
            rejected = harness.upload(project['id'], raw+b' ', metadata)
            require(rejected.status_code in (413,415,422))
            rows.append(dict(method=method,job_id=job,original_sha256=sha(original),fixture_sha256=sha(raw),
                             fixture_bytes=LIMIT,oversize_status=rejected.status_code,malformed_parser_rejected=True,
                             result_sha256=sha(canonical_bytes(result))))
    print(json.dumps(dict(rows=rows),sort_keys=True),flush=True)


def root(overlay):
    require(os.geteuid() == 0 and sys.flags.isolated and sys.dont_write_bytecode and sha(Path(__file__).read_bytes()) == overlay)
    old = BASE.parent/'ha05-b0f6cf91-r3'
    manifest = Path('/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json').read_bytes()
    require(sha(manifest) == 'bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0')
    runner = old/'source/scripts/profile_host_admission.py'
    require(sha(runner.read_bytes()) == json.loads(manifest)['files']['scripts/profile_host_admission.py'])
    mod = load('bound_runner', runner)
    _, _, _, _, python = mod.bind(old.name)
    binding = mod.sealed(EVIDENCE/'control-5029b2fc-binding.json', 2*1024**2)
    require(sha(binding) == BINDING_SHA)
    mod.verify_source(BASE/'source', json.loads(binding)['files'])
    require(sha(mod.sealed(CONFIG,65536)) == CONFIG_SHA)
    import pwd
    account = pwd.getpwnam('geophysics-control-v1')
    config = json.loads(CONFIG.read_bytes())
    cmd = mod.worker_command(BASE,BASE.name,config,account,python,Path('/proc/1/ns/net').stat().st_ino)
    cmd[1] = '--unit=geophysics-profile-byte-boundary-'+overlay[:12]
    cmd = ['--property=RuntimeMaxSec=1500' if x == '--property=RuntimeMaxSec=40000' else x for x in cmd]
    cmd[-2:] = [str(Path(__file__).resolve()),'worker',overlay]
    p = subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=1550)
    require(p.returncode == 0 and len(p.stdout) < 65536 and len(p.stderr) < 8192)
    rows = json.loads(p.stdout)['rows']
    require([r['method'] for r in rows] == ['ert_ohm','traveltime_sgt'])
    for row in rows:
        job = row['job_id']
        require(str(uuid.UUID(job)) == job)
        raw = mod.sealed(CUSTODY/(job+'.receipt.json'),65536)
        receipt = json.loads(raw)
        require(receipt['job_id'] == job and receipt['configuration_sha256'] == CONFIG_SHA and
                receipt['extinction'] == 'proved' and receipt['guardian_status'] == 'complete')
        row['receipt_sha256'] = sha(raw)
        row['resources'] = receipt['resources']
    raw = json.dumps(dict(schema='geophysics.profile-byte-boundary/v1',overlay_sha256=overlay,binding_sha256=BINDING_SHA,
                          rows=rows,host_admission=False,production_activated=False),sort_keys=True,separators=(',',':')).encode()
    path = EVIDENCE/('control-5029b2fc-byte-boundary-'+overlay[:12]+'.json')
    fd = os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o400)
    with os.fdopen(fd,'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    print(json.dumps(dict(receipt=str(path),sha256=sha(raw))),flush=True)


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 3 and sys.argv[1] in ('root','worker') and re.fullmatch('[0-9a-f]{64}',sys.argv[2]))
        root(sys.argv[2]) if sys.argv[1] == 'root' else worker(sys.argv[2])
    except Exception:
        print('profile_byte_boundary_refused',file=sys.stderr,flush=True)
        raise SystemExit(2) from None
