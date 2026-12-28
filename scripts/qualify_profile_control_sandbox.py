"""Verify the HA-05 DynamicUser sandbox against the sealed control source."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
import subprocess
import sys

BASE = Path('/opt/fasl-admission/geophysics/control-5029b2fc')
EVIDENCE = Path('/var/lib/geophysics-deploy')
MANIFEST_SHA = 'bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0'
BINDING_SHA = 'cbb6337d13f283afb2e253da0fab8a3ce709e3f895e3ee31a023ca6bcd9eefb0'
CONFIG_SHA = '51743035ff63a6ff02c8c67676f8cb9009dd38016a9ffe762de63f8d9c502c71'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok):
    if not ok:
        raise ValueError('sandbox_refused')


def main(overlay):
    require(os.geteuid() == 0 and sys.flags.isolated and sys.dont_write_bytecode and sha(Path(__file__).read_bytes()) == overlay)
    old = BASE.parent/'ha05-b0f6cf91-r3'
    manifest = Path('/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json').read_bytes()
    require(sha(manifest) == MANIFEST_SHA)
    runner = old/'source/scripts/profile_host_admission.py'
    require(sha(runner.read_bytes()) == json.loads(manifest)['files']['scripts/profile_host_admission.py'])
    spec = importlib.util.spec_from_file_location('bound_runner', runner)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.bind(old.name)
    binding = mod.sealed(EVIDENCE/'control-5029b2fc-binding.json', 2*1024**2)
    require(sha(binding) == BINDING_SHA)
    mod.verify_source(BASE/'source', json.loads(binding)['files'])
    require(sha(mod.sealed(Path('/etc/fasl/geophysics-profile-host-control-v1.json'), 65536)) == CONFIG_SHA)
    cmd = mod.command(BASE, BASE.name, Path('/proc/1/ns/net').stat().st_ino)
    process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        require(select.select([process.stdout], [], [], 30)[0])
        require(process.stdout.readline(128) == mod.REQUEST)
        response = dict(mode='binding-only', binding_sha256=BINDING_SHA, configuration_sha256=CONFIG_SHA,
                        host_admission=False, production_activated=False)
        out, err = process.communicate(json.dumps(response, sort_keys=True).encode()+b'\n', timeout=30)
        require(process.returncode == 0 and len(out) <= 65536 and len(err) <= 8192)
        result = json.loads(out)
        require(result['controller'] == response)
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=30)
    raw = json.dumps(dict(schema='geophysics.profile-control-sandbox/v1', overlay_sha256=overlay,
                          **result), sort_keys=True, separators=(',', ':')).encode()
    path = EVIDENCE/('control-5029b2fc-sandbox-'+overlay[:12]+'.json')
    fd = os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW, 0o400)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    print(json.dumps(dict(receipt=str(path), sha256=sha(raw))), flush=True)


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 2 and len(sys.argv[1]) == 64)
        main(sys.argv[1])
    except Exception:
        print('profile_control_sandbox_refused', file=sys.stderr, flush=True)
        raise SystemExit(2) from None
