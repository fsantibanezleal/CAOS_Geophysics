"""Linux x86-64 local scientific launcher. Never grants host admission.

Run only through the bound supervisor with -I -B. The fixed child runs in
this process after limits and a no-new-process seccomp filter are installed.
"""

import ctypes as c
import errno
import os
from pathlib import Path
import platform
import resource
import runpy
import sys


class Filter(c.Structure):
    _fields_ = [('code', c.c_ushort), ('jt', c.c_ubyte), ('jf', c.c_ubyte), ('k', c.c_uint32)]


class Program(c.Structure):
    _fields_ = [('length', c.c_ushort), ('filters', c.POINTER(Filter))]


def contain():
    if sys.platform != 'linux' or platform.machine() != 'x86_64':
        raise ValueError('physical_local_platform')
    # seccomp_data.arch and syscall number. Reject x32 and all process/thread
    # creation and execution after the fixed interpreter has started.
    instructions = [
        (0x20, 0, 0, 4), (0x15, 1, 0, 0xc000003e), (0x06, 0, 0, 0x80000000),
        (0x20, 0, 0, 0), (0x45, 0, 1, 0x40000000), (0x06, 0, 0, 0x80000000),
    ]
    for number in (56, 57, 58, 59, 322, 435):
        instructions.extend(((0x15, 0, 1, number), (0x06, 0, 0, 0x00050000 | errno.EPERM)))
    instructions.append((0x06, 0, 0, 0x7fff0000))
    filters = (Filter * len(instructions))(*(Filter(*i) for i in instructions))
    program = Program(len(filters), filters)
    libc = c.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, c.byref(program), 0, 0):
        raise OSError(c.get_errno(), 'physical_local_seccomp')


def main():
    if not (sys.flags.isolated and sys.flags.dont_write_bytecode and len(sys.argv) == 5):
        raise ValueError('physical_local_arguments')
    stage = Path(sys.argv[1])
    memory, cpu_ms, scratch = map(int, sys.argv[2:])
    if (not stage.is_absolute() or not stage.is_dir() or stage.is_symlink()
            or not 0 < memory <= 1536*1048576 or not 0 < cpu_ms <= 240000
            or not 0 < scratch <= 512*1048576):
        raise ValueError('physical_local_arguments')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    seconds = (cpu_ms + 999)//1000
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
    resource.setrlimit(resource.RLIMIT_FSIZE, (scratch, scratch))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    contain()
    child = Path(__file__).resolve().with_name('process_physical_job.py')
    sys.argv = [str(child), str(stage)]
    runpy.run_path(str(child), run_name='__main__')


if __name__ == '__main__':
    main()
