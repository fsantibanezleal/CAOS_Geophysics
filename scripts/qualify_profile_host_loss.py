"""Root-controlled, exact-process loss probes for the existing isolated control lane."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time
import uuid

BASE = Path('/opt/fasl-admission/geophysics/control-5029b2fc')
CONFIG = Path('/etc/fasl/geophysics-profile-host-control-v1.json')
CONFIG_SHA = '51743035ff63a6ff02c8c67676f8cb9009dd38016a9ffe762de63f8d9c502c71'
BINDING_SHA = 'cbb6337d13f283afb2e253da0fab8a3ce709e3f895e3ee31a023ca6bcd9eefb0'
CUSTODY = Path('/srv/fasl-data/geophysics-profile-control-custody-control-5029b2fc')
EVIDENCE = Path('/var/lib/geophysics-deploy')
LOSS_RECEIPT = EVIDENCE/'control-5029b2fc-loss-6fcb77f609f9.json'
LOSS_SHA = '722ef80af2488b706795419eaaab805363c80dda476d799eec16c49d02a74e50'
LOST_JOB = 'c65ba95a-0b90-4f2a-9178-47731d9a09d7'
INTERRUPTED_JOB = '2f18b7ce-8108-447a-8689-961013d59061'
PHASE = 'startup'


def require(value):
    if not value:
        raise ValueError('loss_probe_refused')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def valid_id(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def module_at(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def show(unit):
    p = subprocess.run(['/usr/bin/systemctl', 'show', unit, '--no-pager',
                        '-p', 'LoadState', '-p', 'MainPID', '-p', 'ActiveState', '-p', 'ControlGroup'],
                       capture_output=True, timeout=4)
    require(len(p.stdout) < 4096)
    state = dict(line.split('=', 1) for line in p.stdout.decode('ascii').splitlines())
    require(p.returncode == 0 or state.get('LoadState') == 'not-found')
    return state


def process_identity(pid, job):
    """Validate the root supervisor argv before signaling its held pidfd."""
    require(type(pid) is int and pid > 1 and valid_id(job))
    fd = os.pidfd_open(pid)
    try:
        status = Path(f'/proc/{pid}/status').read_text()
        args = Path(f'/proc/{pid}/cmdline').read_bytes().rstrip(b'\0').split(b'\0')
        expected = [str(BASE/'science-source/scripts/profile_linux_supervisor.py').encode(),
                    b'--host-control-v1', job.encode()]
        require(re.search(r'^Uid:\s+0\s+0\s+0\s+0$', status, re.M) and args[-3:] == expected)
        require(not select.select([fd], [], [], 0)[0])
        parent = int(re.search(r'^PPid:\s+(\d+)$', status, re.M).group(1))
        return fd, parent
    except BaseException:
        os.close(fd)
        raise


def intervene(job, mode, worker_unit=None, overlay=None):
    global PHASE
    require(valid_id(job) and mode in ('guardian', 'launcher', 'child', 'caller'))
    service = 'geophysics-profile-' + job + '.service'
    scope = 'geophysics-profile-guardian-' + job + '.scope'
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        PHASE = 'manager_observation'
        science, guardian = show(service), show(scope)
        group = '/system.slice/' + scope
        if science.get('MainPID', '0') != '0' and guardian.get('ActiveState') == 'active' and guardian.get('ControlGroup') == group:
            try:
                PHASE = 'science_cwd'
                pid = int(science['MainPID'])
                if os.readlink(f'/proc/{pid}/cwd') != str(CUSTODY/job/'scratch'):
                    time.sleep(.1)
                    continue
                if mode in ('child', 'caller'):
                    PHASE = 'child_identity'
                    fd = os.pidfd_open(pid)
                    try:
                        args = Path(f'/proc/{pid}/cmdline').read_bytes().rstrip(b'\0').split(b'\0')
                        status = Path(f'/proc/{pid}/status').read_text()
                        config = json.loads(CONFIG.read_bytes())
                        uid = config['uid']
                        launch = CUSTODY/job/'inputs/launch.json'
                        launch_fd = os.open(launch, os.O_RDONLY|os.O_NOFOLLOW)
                        with os.fdopen(launch_fd, 'rb') as stream:
                            info = os.fstat(stream.fileno())
                            require(info.st_uid == 0 and not info.st_mode & 0o022 and 0 < info.st_size <= 65536)
                            spec = json.loads(stream.read(65537))
                        command = spec['command']
                        require(command[0] == config['python'] and
                                command[3] == str(BASE/'science-source/scripts/process_profile_job.py') and
                                command[command.index('--job-id')+1] == job and args == [s.encode() for s in command] and
                                re.search(rf'^Uid:\s+{uid}\s+{uid}\s+{uid}\s+{uid}$', status, re.M) and
                                re.search(r'^NoNewPrivs:\s+1$', status, re.M) and
                                not select.select([fd], [], [], 0)[0] and show(service)['MainPID'] == str(pid))
                        if mode == 'caller':
                            require(worker_unit == 'geophysics-profile-loss-'+overlay[:12]+'-caller.service')
                            worker_pid = int(show(worker_unit)['MainPID'])
                            worker_fd = os.pidfd_open(worker_pid)
                            try:
                                worker_args = Path(f'/proc/{worker_pid}/cmdline').read_bytes().rstrip(b'\0').split(b'\0')
                                require(worker_args[-3:] == [str(Path(__file__).resolve()).encode(), b'worker', overlay.encode()] and
                                        not select.select([worker_fd], [], [], 0)[0] and
                                        show(worker_unit)['MainPID'] == str(worker_pid))
                                PHASE = 'caller_stop'
                                subprocess.run(['/usr/bin/systemctl','stop',worker_unit], check=True, timeout=30)
                            finally:
                                os.close(worker_fd)
                        else:
                            PHASE = 'child_signal'
                            signal.pidfd_send_signal(fd, signal.SIGKILL)
                    finally:
                        os.close(fd)
                    return
                members = (Path('/sys/fs/cgroup'+group)/'cgroup.procs').read_text().split()
                require(len(members) == 1 and members[0].isdigit())
                guardian_fd, parent = process_identity(int(members[0]), job)
                try:
                    launcher_fd, _ = process_identity(parent, job)
                    try:
                        require(show(service)['MainPID'] == str(pid) and show(scope)['ControlGroup'] == group)
                        signal.pidfd_send_signal(guardian_fd if mode == 'guardian' else launcher_fd, signal.SIGKILL)
                    finally:
                        os.close(launcher_fd)
                finally:
                    os.close(guardian_fd)
                return
            except FileNotFoundError:
                pass
        time.sleep(.2)
    raise ValueError('science_not_observed')


def worker(overlay):
    require(sha(Path(__file__).read_bytes()) == overlay and os.geteuid() != 0)
    sys.path[:0] = [str(BASE/'source'), str(BASE/'source/tests/api')]
    driver = module_at('control_driver', BASE/'source/scripts/profile_host_controls_driver.py')
    driver.BASE, driver.EXPECTED = BASE, CONFIG_SHA
    config = driver.bind()
    os.environ['GEOPHYSICS_DB_PATH'] = str(Path(config['data_root'])/'api.sqlite3')
    import asyncio
    from fastapi.testclient import TestClient
    from app.server import create_app
    from tests.api.conftest import ApiHarness
    from tests.api.test_local_auth import login
    from app.worker import run_one
    from app.database import make_engine
    from app.models import ProcessingJob
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker
    settings = driver.settings_for(config)

    async def snapshot():
        engine = make_engine(settings)
        try:
            async with async_sessionmaker(engine, expire_on_commit=False)() as session:
                busy = (await session.execute(select(ProcessingJob.id).where(ProcessingJob.state.in_(['queued','running'])))).scalars().all()
                original = await session.get(ProcessingJob, '2bb77db2-0665-4940-9971-4b97e4622583')
                return busy, original.project_id, original.dataset_id, original.method_id
        finally:
            await engine.dispose()

    busy, project, dataset, method = asyncio.run(snapshot())
    require(not busy)
    async def capture(*_):
        raise ValueError('unexpected_message')
    app = create_app(settings, capture)
    with TestClient(app) as client:
        harness = ApiHarness(client, app, settings, [])
        require(login(harness, username='profile-control-owner@example.org').status_code == 204)
        path = '/api/projects/' + project + '/jobs'
        response = harness.request('POST', path, json=dict(dataset_id=dataset, method_id=method, parameters={}))
        require(response.status_code == 202)
        job = response.json()['job_id']
        require(valid_id(job))
        print(json.dumps(dict(event='job', job_id=job)), flush=True)
        require(asyncio.run(run_one(settings)) == job)
        state = client.get(path+'/'+job).json()
        require(state['state'] == 'failed' and client.get(path+'/'+job+'/result').status_code == 409)
        stage = Path(config['data_root'])/'.job-staging'/job
        recovered = False
        if (stage/'linux-execution.json').exists():
            driver.recover(settings, config, job)
            recovered = True
        print(json.dumps(dict(event='done', job_id=job, error_code=state['error']['code'], recovered=recovered)), flush=True)


def recover_worker(overlay, interrupted=False, dynamic_job=None):
    require(sha(Path(__file__).read_bytes()) == overlay and os.geteuid() != 0)
    sys.path[:0] = [str(BASE/'source'), str(BASE/'source/tests/api')]
    driver = module_at('control_driver', BASE/'source/scripts/profile_host_controls_driver.py')
    driver.BASE, driver.EXPECTED = BASE, CONFIG_SHA
    config = driver.bind()
    os.environ['GEOPHYSICS_DB_PATH'] = str(Path(config['data_root'])/'api.sqlite3')
    import asyncio
    from app.worker import _worker_lock
    from app.profile_incomplete_recovery import recover_incomplete_job
    settings = driver.settings_for(config)
    job = dynamic_job or (INTERRUPTED_JOB if interrupted else LOST_JOB)
    require(valid_id(job))
    with _worker_lock(settings.data_dir):
        if interrupted or dynamic_job:
            from sqlalchemy import select
            from sqlalchemy.ext.asyncio import async_sessionmaker
            from app.database import make_engine
            from app.models import ProcessingJob
            async def running():
                engine = make_engine(settings)
                try:
                    async with async_sessionmaker(engine)() as session:
                        return (await session.execute(select(ProcessingJob.id).where(ProcessingJob.state=='running'))).scalars().all()
                finally:
                    await engine.dispose()
            require(asyncio.run(running()) == [job])
            asyncio.run(driver.mark_interrupted(settings))
        stage = settings.data_dir/'.job-staging'/job
        if dynamic_job and (stage/'linux-execution.json').exists():
            driver.recover(settings, config, job)
        else:
            manifest = asyncio.run(recover_incomplete_job(settings, job))
            require(manifest['job_id'] == job)
    print(json.dumps(dict(job_id=job, archived=True, science_admitted=False)), flush=True)


def root(overlay, recovery_only=False, child_only=False, interrupted=False, caller_only=False):
    require(os.geteuid() == 0 and sys.flags.isolated and sys.dont_write_bytecode)
    require(sha(Path(__file__).read_bytes()) == overlay)
    old = BASE.parent/'ha05-b0f6cf91-r3'
    manifest = Path('/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json').read_bytes()
    require(sha(manifest) == 'bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0')
    runner = old/'source/scripts/profile_host_admission.py'
    require(sha(runner.read_bytes()) == json.loads(manifest)['files']['scripts/profile_host_admission.py'])
    mod = module_at('bound_runner', runner)
    _, _, _, _, python = mod.bind(old.name)
    binding = mod.sealed(EVIDENCE/'control-5029b2fc-binding.json', 2*1024**2)
    require(sha(binding) == BINDING_SHA)
    mod.verify_source(BASE/'source', json.loads(binding)['files'])
    require(sha(mod.sealed(CONFIG, 65536)) == CONFIG_SHA)
    import pwd
    account = pwd.getpwnam('geophysics-control-v1')
    config = json.loads(CONFIG.read_bytes())
    for name, digest in config['source_hashes'].items():
        require(json.loads(binding)['files'].get(name) == digest and
                sha(mod.sealed(BASE/'science-source'/name, 8*1024**2)) == digest)
    records = []
    if interrupted:
        require(not (CUSTODY/(INTERRUPTED_JOB+'.receipt.json')).exists())
        for unit in ('geophysics-profile-'+INTERRUPTED_JOB+'.service',
                     'geophysics-profile-guardian-'+INTERRUPTED_JOB+'.scope'):
            require(show(unit).get('ActiveState') in ('inactive', 'failed'))
    if recovery_only and not interrupted:
        prior = mod.sealed(LOSS_RECEIPT, 65536)
        require(sha(prior) == LOSS_SHA)
        require(any(r['mode'] == 'launcher' and r['job_id'] == LOST_JOB and not r['recovered']
                    for r in json.loads(prior)['controls']))
        require(not (CUSTODY/(LOST_JOB+'.receipt.json')).exists())
    for mode in (('recover',) if recovery_only else ('caller',) if caller_only else ('child',) if child_only else ('guardian', 'launcher')):
        cmd = mod.worker_command(BASE, BASE.name, config, account, python, Path('/proc/1/ns/net').stat().st_ino)
        cmd[1] = '--unit=geophysics-profile-loss-' + overlay[:12] + '-' + mode
        cmd = ['--property=RuntimeMaxSec=300' if x == '--property=RuntimeMaxSec=40000' else x for x in cmd]
        cmd[-2:] = [str(Path(__file__).resolve()), ('interrupted-worker' if interrupted else 'recover-worker') if recovery_only else 'worker', overlay]
        child = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            if recovery_only:
                out, err = child.communicate(timeout=90)
                require(child.returncode == 0 and len(out) < 4096 and len(err) < 8192)
                done = json.loads(out)
                job = INTERRUPTED_JOB if interrupted else LOST_JOB
                require(done == dict(job_id=job, archived=True, science_admitted=False))
                receipt = mod.sealed(CUSTODY/(job+'.incomplete-recovery.json'), 65536)
                records.append(dict(mode='interrupted_incomplete_recovery' if interrupted else 'launcher_incomplete_recovery', job_id=job, recovered=True,
                                    receipt_sha256=sha(receipt)))
                continue
            global PHASE
            PHASE = 'worker_event'
            require(select.select([child.stdout], [], [], 60)[0])
            first = json.loads(child.stdout.readline())
            require(first['event'] == 'job' and valid_id(first['job_id']))
            job = first['job_id']
            intervene(job, mode, cmd[1].split('=',1)[1]+'.service', overlay)
            PHASE = 'worker_completion'
            out, err = child.communicate(timeout=90)
            if mode == 'caller':
                # systemd may report a clean exit for an explicitly stopped service.
                require(show(cmd[1].split('=',1)[1]+'.service').get('ActiveState') in ('inactive','failed'))
                deadline = time.monotonic()+45
                units = ('geophysics-profile-'+job+'.service', 'geophysics-profile-guardian-'+job+'.scope')
                while time.monotonic() < deadline and any(show(u).get('ActiveState') not in ('inactive','failed') for u in units):
                    time.sleep(.2)
                require(all(show(u).get('ActiveState') in ('inactive','failed') for u in units))
                recovery_cmd = mod.worker_command(BASE, BASE.name, config, account, python, Path('/proc/1/ns/net').stat().st_ino)
                recovery_cmd[1] = '--unit=geophysics-profile-loss-recovery-'+overlay[:12]
                recovery_cmd = ['--property=RuntimeMaxSec=300' if x == '--property=RuntimeMaxSec=40000' else x for x in recovery_cmd]
                recovery_cmd[-2:] = [str(Path(__file__).resolve()), 'caller-recover-worker', overlay, job]
                recovered = subprocess.run(recovery_cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=90)
                require(recovered.returncode == 0 and json.loads(recovered.stdout) == dict(job_id=job, archived=True, science_admitted=False))
                receipts = [CUSTODY/(job+suffix) for suffix in ('.recovery.json','.incomplete-recovery.json')]
                present = [p for p in receipts if p.exists()]
                require(len(present) == 1)
                records.append(dict(mode='caller_service_stop', job_id=job, recovered=True,
                                    receipt_sha256=sha(mod.sealed(present[0],65536))))
                continue
            require(child.returncode == 0 and len(out) < 4096 and len(err) < 8192)
            done = json.loads(out)
            require(done['event'] == 'done' and done['job_id'] == job)
            state = mod.sealed(CUSTODY/(job+'.receipt.json'), 65536) if (CUSTODY/(job+'.receipt.json')).exists() else None
            records.append(dict(mode=mode, job_id=job, error_code=done['error_code'], recovered=done['recovered'],
                                receipt_sha256=sha(state) if state else None))
            if not done['recovered']:
                break  # Preserve unknown custody; do not start a second job.
        finally:
            if child.poll() is None:
                subprocess.run(['/usr/bin/systemctl','stop',cmd[1].split('=',1)[1]+'.service'], timeout=30, check=False)
                child.wait(timeout=30)
    raw = json.dumps(dict(schema='geophysics.profile-loss/v1', overlay_sha256=overlay, binding_sha256=BINDING_SHA,
                          controls=records, host_admission=False, production_activated=False), sort_keys=True, separators=(',', ':')).encode()
    path = EVIDENCE/('control-5029b2fc-loss-'+overlay[:12]+('-caller' if caller_only else '-child' if child_only else '')+'.json')
    fd = os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW, 0o400)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    print(json.dumps(dict(receipt=str(path), sha256=sha(raw))), flush=True)


if __name__ == '__main__':
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument('mode', choices=('root','worker','recover-root','recover-worker','child-root','interrupted-root','interrupted-worker','caller-root','caller-recover-worker'))
        parser.add_argument('overlay')
        parser.add_argument('job', nargs='?')
        args = parser.parse_args()
        require(re.fullmatch('[0-9a-f]{64}', args.overlay))
        require((args.job is not None) == (args.mode == 'caller-recover-worker'))
        if args.mode in ('root','recover-root','child-root','interrupted-root','caller-root'):
            root(args.overlay, recovery_only=args.mode in ('recover-root','interrupted-root'),
                 child_only=args.mode == 'child-root', interrupted=args.mode == 'interrupted-root', caller_only=args.mode == 'caller-root')
        elif args.mode == 'caller-recover-worker':
            recover_worker(args.overlay, dynamic_job=args.job)
        elif args.mode == 'recover-worker':
            recover_worker(args.overlay)
        elif args.mode == 'interrupted-worker':
            recover_worker(args.overlay, interrupted=True)
        else:
            worker(args.overlay)
    except Exception:
        print('profile_loss_probe_refused:'+PHASE, file=sys.stderr, flush=True)
        raise SystemExit(2) from None
