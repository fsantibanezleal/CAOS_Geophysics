"""Explicit Linux local execution backend. No service or host is activated.

This is a single-process, kernel-limited local runner, not the cgroup-based
production host qualification protocol. A separately trusted authority must
bind every invocation to a reviewed runtime and admission receipt.
"""

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import selectors
import signal
import stat
import subprocess
import sys
import threading
import time

from app.physical_contract import CORRECTION, TRANSFORM, canonical, digest, fields, require, sha, uuid
from app.physical_dispatcher import (
    PhysicalScientificSupervisor, ScientificBinding, ScientificExecution, ScientificStopped,
)

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT/'scripts/physical_local_child.py'
CHILD = ROOT/'scripts/process_physical_job.py'
LOG_LIMIT = 65536


@dataclass(frozen=True)
class LinuxRuntimeBinding:
    scientific: ScientificBinding
    python: Path
    python_sha256: str
    launcher_sha256: str
    child_sha256: str


class LinuxScientificAuthority(ABC):
    """Operator-owned verifier of current release, runtime and host admission.

    Implementations must verify independently trusted evidence and immutable
    runtime/source identities. An HTTP value or unverified hash is insufficient.
    """
    @abstractmethod
    def authorize(self, method_id, approved_manifests) -> LinuxRuntimeBinding | None:
        raise NotImplementedError


class PinnedLocalScientificAuthority(LinuxScientificAuthority):
    """Explicit local-only descriptor, pinned independently by its caller.

    The descriptor is not a production host qualification. No environment
    variable, HTTP field or default file selects this authority.
    """
    def __init__(self, path, descriptor_sha256):
        self.path, self.pin = Path(path), sha(descriptor_sha256)
        require(self.path.is_absolute(), 'physical_local_descriptor')

    def authorize(self, method_id, approved_manifests):
        if not _platform() or method_id not in (CORRECTION, TRANSFORM):
            return None
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 65536
                    and info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o077,
                    'physical_local_descriptor')
            body = stream.read(65537)
        require(len(body) <= 65536 and hashlib.sha256(body).hexdigest() == self.pin,
                'physical_local_descriptor_pin')
        data = json.loads(body)
        fields(data, 'schema purpose python python_sha256 launcher_sha256 child_sha256 methods')
        require(canonical(data) == body and data['schema'] == 'geophysics.local-scientific-runtime/v1'
                and data['purpose'] == 'local_scientific_only' and type(data['methods']) is dict
                and set(data['methods']) <= {CORRECTION, TRANSFORM}, 'physical_local_descriptor')
        manifest_hash = data['methods'].get(method_id)
        if manifest_hash is None:
            return None
        manifest = approved_manifests.get(sha(manifest_hash))
        if manifest is None:
            return None
        return LinuxRuntimeBinding(ScientificBinding(manifest, self.pin), Path(data['python']),
            sha(data['python_sha256']), sha(data['launcher_sha256']), sha(data['child_sha256']))


def _file_hash(path):
    require(path.is_absolute() and path.is_file(), 'physical_local_file')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _platform():
    return sys.platform == 'linux' and platform.machine() == 'x86_64'


def _run(binding, prepared, files, stop, extinct):
    """Own and reap the only child before returning, including on failure."""
    extinct.set()  # Preflight has not started a child.
    require(_platform(), 'physical_local_platform')
    request = prepared['request']
    job_id = uuid(request['job_id'])
    require(prepared['stage'] == '.job-staging/'+job_id, 'physical_local_stage')
    stage = files.root_path/prepared['stage']
    files.verify_directory(prepared['stage'], expected_files=['input.json', 'request.json'])
    require(binding.python.is_absolute() and not (binding.python.stat().st_mode & (stat.S_IWGRP | stat.S_IWOTH)),
            'physical_local_runtime')
    for path, pin in ((binding.python, binding.python_sha256), (LAUNCHER, binding.launcher_sha256),
                      (CHILD, binding.child_sha256)):
        require(_file_hash(path) == sha(pin), 'physical_local_source_pin')
    limits = request['limits']
    env = dict(PATH='/usr/bin:/bin', HOME=str(stage), TMPDIR=str(stage),
               OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1',
               NUMEXPR_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1')
    command = [str(binding.python), '-I', '-B', str(LAUNCHER), str(stage),
               str(limits['rss_bytes']), str(limits['cpu_ms']), str(limits['scratch_bytes'])]
    require(not stop.is_set(), 'physical_local_cancelled')
    started = time.monotonic_ns()
    selector = selectors.DefaultSelector()
    extinct.clear()
    try:
        process = subprocess.Popen(command, cwd=stage, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                                   close_fds=True)
    except BaseException:
        selector.close()
        raise  # No positive termination proof from an uncertain launch.
    buffers = [bytearray(), bytearray()]
    usage = status = None
    try:
        for index, stream in enumerate((process.stdout, process.stderr)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, index)
        while status is None or selector.get_map():
            require(not stop.is_set(), 'physical_local_cancelled')
            require(time.monotonic_ns()-started <= limits['wall_seconds']*1_000_000_000,
                    'physical_local_wall_limit')
            for key, _ in selector.select(0.05):
                chunk = os.read(key.fileobj.fileno(), 8192)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                output = buffers[key.data]
                require(len(output)+len(chunk) <= LOG_LIMIT, 'physical_local_log_limit')
                output.extend(chunk)
            if status is None:
                pid, observed, measured = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    status, usage = observed, measured
                    process.returncode = os.waitstatus_to_exitcode(status)
        require(process.returncode == 0, 'physical_local_child_failed')
    finally:
        if status is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            _, status, usage = os.wait4(process.pid, 0)
            process.returncode = os.waitstatus_to_exitcode(status)
        extinct.set()
        selector.close()
        process.stdout.close()
        process.stderr.close()
    files.verify_directory(prepared['stage'],
                           expected_files=['input.json', 'request.json', 'scientific.json', 'complete.json'])
    scratch = 0
    for entry in stage.iterdir():
        info = entry.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'physical_local_file')
        scratch += info.st_size
    metrics = dict(wall_ms=math.ceil((time.monotonic_ns()-started)/1_000_000),
                   cpu_ms=math.ceil((usage.ru_utime+usage.ru_stime)*1000),
                   peak_rss_bytes=usage.ru_maxrss*1024, scratch_peak_bytes=scratch)
    for key, cap in (('wall_ms', limits['wall_seconds']*1000), ('cpu_ms', limits['cpu_ms']),
                     ('peak_rss_bytes', limits['rss_bytes']), ('scratch_peak_bytes', limits['scratch_bytes'])):
        require(0 <= metrics[key] <= cap, 'physical_local_resource_limit')
    require(metrics['peak_rss_bytes'] > 0, 'physical_local_resource_limit')
    return ScientificExecution(digest(request), binding.scientific.admission_receipt_sha256,
                               metrics, bytes(buffers[0]), bytes(buffers[1]))


class LinuxLocalScientificSupervisor(PhysicalScientificSupervisor):
    """Opt-in local backend with fixed child, limits and measured wait4 usage."""
    local_only = True

    def __init__(self, authority):
        require(isinstance(authority, LinuxScientificAuthority), 'physical_local_authority')
        self.authority = authority

    def authorize(self, method_id, approved_manifests):
        if not _platform():
            return None
        binding = self.authority.authorize(method_id, approved_manifests)
        require(binding is None or type(binding) is LinuxRuntimeBinding, 'physical_local_authority')
        return None if binding is None else binding.scientific

    async def execute(self, prepared, files, cancelled):
        request = prepared['request']
        manifest = request['module_manifest']
        try:
            binding = self.authority.authorize(request['method_id'], {digest(manifest): manifest})
            require(type(binding) is LinuxRuntimeBinding and binding.scientific.manifest == manifest and
                    binding.scientific.admission_receipt_sha256 == request['admission_receipt_sha256'],
                    'physical_local_admission_changed')
        except Exception as error:
            # No launch has been attempted at this boundary.
            raise ScientificStopped(digest(request), request['admission_receipt_sha256'],
                                    'physical_execution_failed') from error
        stop = threading.Event()
        extinct = threading.Event()
        finished = threading.Event()

        def run_owned():
            try:
                return _run(binding, prepared, files, stop, extinct)
            finally:
                finished.set()

        # Schedule immediately. The executor future is not an independently
        # cancellable task, and the thread's completion is checked separately.
        pending = asyncio.get_running_loop().run_in_executor(None, run_owned)
        try:
            while not pending.done():
                if await cancelled():
                    stop.set()
                await asyncio.wait((pending,), timeout=0.05)
            return pending.result()
        except BaseException as error:
            task_cancelled = isinstance(error, asyncio.CancelledError)
            stop.set()
            # Do not release worker custody while the native child remains live.
            while not finished.is_set():
                try:
                    await asyncio.shield(pending)
                except asyncio.CancelledError:
                    try:
                        await asyncio.sleep(0.01)
                    except asyncio.CancelledError:
                        pass
                    continue
                except BaseException:
                    break
            if pending.done() and not pending.cancelled():
                pending.exception()
            if extinct.is_set() and isinstance(error, (Exception, asyncio.CancelledError)):
                code = ('physical_child_interrupted' if task_cancelled else
                        'physical_cancelled' if str(error) == 'physical_local_cancelled' else
                        'physical_wall_limit' if str(error) == 'physical_local_wall_limit' else
                        'physical_execution_failed')
                raise ScientificStopped(digest(request), binding.scientific.admission_receipt_sha256,
                                        code, task_cancelled=task_cancelled) from error
            raise
