"""Probe the installed guardian dependency with a delayed isolated manager request."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time
import uuid

BASE = Path('/opt/fasl-admission/geophysics/control-5029b2fc')
EVIDENCE = Path('/var/lib/geophysics-deploy')
CONFIG = Path('/etc/fasl/geophysics-profile-host-control-v1.json')
BINDING_SHA = 'cbb6337d13f283afb2e253da0fab8a3ce709e3f895e3ee31a023ca6bcd9eefb0'
CONFIG_SHA = '51743035ff63a6ff02c8c67676f8cb9009dd38016a9ffe762de63f8d9c502c71'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value):
    if not value:
        raise ValueError('delayed_probe_refused')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def state(unit):
    p = subprocess.run(['/usr/bin/systemctl','show',unit,'--no-pager','-p','LoadState',
                        '-p','ActiveState','-p','ExecMainStartTimestampMonotonic','-p','MainPID'],
                       capture_output=True, timeout=4)
    require(len(p.stdout) < 4096)
    result = dict(line.split('=',1) for line in p.stdout.decode('ascii').splitlines())
    require(p.returncode == 0 or result.get('LoadState') == 'not-found')
    return result


def main(overlay):
    require(os.geteuid() == 0 and sys.flags.isolated and sys.dont_write_bytecode and sha(Path(__file__).read_bytes()) == overlay)
    old = BASE.parent/'ha05-b0f6cf91-r3'
    manifest = Path('/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json').read_bytes()
    require(sha(manifest) == 'bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0')
    runner = old/'source/scripts/profile_host_admission.py'
    require(sha(runner.read_bytes()) == json.loads(manifest)['files']['scripts/profile_host_admission.py'])
    binder = load('bound_runner', runner)
    binder.bind(old.name)
    binding = binder.sealed(EVIDENCE/'control-5029b2fc-binding.json', 2*1024**2)
    require(sha(binding) == BINDING_SHA)
    binder.verify_source(BASE/'source', json.loads(binding)['files'])
    config_raw = binder.sealed(CONFIG, 65536)
    require(sha(config_raw) == CONFIG_SHA)
    config = json.loads(config_raw)
    supervisor = load('bound_supervisor', BASE/'source/scripts/profile_linux_supervisor.py')
    job = str(uuid.uuid4())
    unit = 'geophysics-profile-'+job+'.service'
    scope = 'geophysics-profile-guardian-'+job+'.scope'
    require(state(unit).get('LoadState') == state(scope).get('LoadState') == 'not-found')
    reader, writer = os.pipe()
    launcher = os.fork()
    if launcher == 0:
        os.close(reader)
        try:
            supervisor.start_guardian(unit,scope,30,config)
            os.write(writer,b'READY\n')
            while True:
                signal.pause()
        finally:
            os._exit(2)
    os.close(writer)
    launcher_fd = os.pidfd_open(launcher)
    try:
        require(select.select([reader],[],[],15)[0] and os.read(reader,6) == b'READY\n')
        require(state(scope).get('ActiveState') == 'active')
        signal.pidfd_send_signal(launcher_fd,signal.SIGKILL)
        _, status = os.waitpid(launcher,0)
        require(os.waitstatus_to_exitcode(status) == -signal.SIGKILL)
        deadline = time.monotonic()+30
        while state(scope).get('ActiveState') not in ('inactive','failed') and time.monotonic() < deadline:
            time.sleep(.2)
        require(state(scope).get('ActiveState') in ('inactive','failed'))
        # Submit after launcher death, with the same dependency properties as
        # the scientific unit. The payload is a bounded non-scientific sleep.
        cmd = ['/usr/bin/systemd-run','--unit='+unit,'--wait','--pipe',
               '--property=Type=exec','--property=DynamicUser=yes','--property=PrivateNetwork=yes',
               '--property=NoNewPrivileges=yes','--property=CapabilityBoundingSet=',
               '--property=MemoryMax=128M','--property=TasksMax=16','--property=RuntimeMaxSec=30',
               '--property=BindsTo='+scope,'--property=After='+scope,'/usr/bin/sleep','20']
        result = subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=40)
        observed = state(unit)
        require(result.returncode != 0 and observed.get('ActiveState') in ('inactive','failed') and
                observed.get('ExecMainStartTimestampMonotonic','0') in ('','0') and observed.get('MainPID','0') in ('','0'))
        raw = json.dumps(dict(schema='geophysics.profile-delayed-submission/v1',overlay_sha256=overlay,
            binding_sha256=BINDING_SHA,job_id=job,launcher_killed=True,guardian_inactive=True,
            delayed_unit_executed=False,manager_exit=result.returncode,host_admission=False,
            production_activated=False),sort_keys=True,separators=(',',':')).encode()
        path = EVIDENCE/('control-5029b2fc-delayed-'+overlay[:12]+'.json')
        fd = os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o400)
        with os.fdopen(fd,'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        print(json.dumps(dict(receipt=str(path),sha256=sha(raw))),flush=True)
    finally:
        if not select.select([launcher_fd],[],[],0)[0]:
            signal.pidfd_send_signal(launcher_fd,signal.SIGKILL)
            os.waitpid(launcher,0)
        os.close(launcher_fd); os.close(reader)
        # Stop only this freshly generated, initially absent probe unit.
        if state(unit).get('ActiveState') == 'active':
            subprocess.run(['/usr/bin/systemctl','stop',unit],timeout=10,check=False)


if __name__ == '__main__':
    try:
        require(len(sys.argv)==2 and len(sys.argv[1])==64)
        main(sys.argv[1])
    except Exception:
        print('profile_delayed_submission_refused',file=sys.stderr,flush=True)
        raise SystemExit(2) from None
