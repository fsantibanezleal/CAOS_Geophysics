"""Local x64 source checks only. No host provisioning or runtime qualification."""

import ctypes
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


class Counter(ctypes.Structure):
    _fields_ = [
        ("user_ticks", ctypes.c_int64), ("kernel_ticks", ctypes.c_int64),
        ("cpu_ns", ctypes.c_int64), ("active", ctypes.c_uint32),
        ("total", ctypes.c_uint32), ("limit_terminated", ctypes.c_uint32),
    ]


def compiler_command(source, output):
    """Use an existing MSVC x64 toolchain, without installing anything."""
    args = ["/nologo", "/std:c11", "/W4", "/WX", "/LD", str(source),
            "/Fo" + str(output.with_suffix(".obj")), "/Fe" + str(output),
            "/link", *("/EXPORT:" + name for name in (
                "pa_win_convert", "pa_win_order", "pa_win_create", "pa_win_prepare",
                "pa_win_resume", "pa_win_read", "pa_win_stop", "pa_win_root_exit",
                "pa_win_dispose"))]
    if shutil.which("cl"):
        return ["cl", *args]
    vswhere = Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft Visual Studio/Installer/vswhere.exe"
    if not vswhere.is_file():
        raise unittest.SkipTest("Existing MSVC x64 toolchain required")
    result = subprocess.run(
        [str(vswhere), "-latest", "-products", "*", "-requires",
         "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
         "-property", "installationPath"], check=True, capture_output=True, text=True)
    setup = Path(result.stdout.strip()) / "VC/Auxiliary/Build/vcvars64.bat"
    if not setup.is_file():
        raise unittest.SkipTest("Existing MSVC x64 toolchain required")
    # Paths are local source/temp paths, never submitted input.
    command = 'call "{}" >nul && cl {}'.format(setup, subprocess.list2cmdline(args))
    return 'cmd.exe /d /s /c "' + command + '"'


@unittest.skipUnless(sys.platform == "win32" and platform.machine().upper() in ("AMD64", "X86_64")
                     and ctypes.sizeof(ctypes.c_void_p) == 8, "Native Windows x64 required")
class WindowsNativeAccountingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[2]
        tmp_root = Path(os.environ.get("CAOS_NATIVE_TEST_TMPDIR", r"E:\_Temp"))
        if not tmp_root.is_dir():
            raise unittest.SkipTest("Existing E: temporary directory required")
        cls.tmp = tempfile.TemporaryDirectory(prefix="pa-windows-", dir=tmp_root)
        cls.addClassCleanup(cls.tmp.cleanup)
        output = Path(cls.tmp.name) / "accounting.dll"
        source = root / "scripts/native/physical_accounting_windows.c"
        env = dict(os.environ, TEMP=cls.tmp.name, TMP=cls.tmp.name)
        subprocess.run(compiler_command(source, output), cwd=cls.tmp.name, env=env,
                       check=True, capture_output=True)
        cls.lib = ctypes.CDLL(str(output))
        import _ctypes
        cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)
        ptr = ctypes.c_void_p
        cp = ctypes.POINTER(Counter)
        cls.lib.pa_win_convert.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        cls.lib.pa_win_order.argtypes = [cp, cp]
        cls.lib.pa_win_create.argtypes = [ctypes.POINTER(ptr)]
        cls.lib.pa_win_prepare.argtypes = [
            ptr, ctypes.c_wchar_p, ctypes.c_size_t, ctypes.c_wchar_p, ctypes.c_size_t,
            ctypes.c_wchar_p, ctypes.c_size_t, ctypes.c_wchar_p, ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_void_p)]
        cls.lib.pa_win_resume.argtypes = [ptr]
        cls.lib.pa_win_read.argtypes = [ptr, cp]
        cls.lib.pa_win_stop.argtypes = [ptr]
        cls.lib.pa_win_root_exit.argtypes = [ptr, ctypes.POINTER(ctypes.c_uint32)]
        cls.lib.pa_win_dispose.argtypes = [ptr]
        cls.lib.pa_win_dispose.restype = None

    def test_checked_conversion_and_component_regression(self):
        out = ctypes.c_int64(77)
        bound = (2**63 - 1) // 100
        self.assertEqual(self.lib.pa_win_convert(bound, 0, ctypes.byref(out)), 0)
        self.assertEqual(out.value, bound * 100)
        for user, kernel, status in ((-1, 0, 1), (0, -1, 1), (bound, 1, 4),
                                     (2**63 - 1, 1, 4)):
            out.value = 77
            self.assertEqual(self.lib.pa_win_convert(user, kernel, ctypes.byref(out)), status)
            self.assertEqual(out.value, 77)
        a, b = Counter(5, 4, 900, 1, 3, 0), Counter(4, 6, 1000, 0, 3, 0)
        self.assertEqual(self.lib.pa_win_order(ctypes.byref(a), ctypes.byref(b)), 5)
        b.user_ticks, b.cpu_ns = 6, 1200
        self.assertEqual(self.lib.pa_win_order(ctypes.byref(a), ctypes.byref(b)), 0)
        b.cpu_ns = 1
        self.assertEqual(self.lib.pa_win_order(ctypes.byref(a), ctypes.byref(b)), 1)

    def create_job(self):
        # An inherited job chain is intentionally unsupported by this primitive.
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.IsProcessInJob.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
        in_job = ctypes.c_int()
        if not kernel.IsProcessInJob(kernel.GetCurrentProcess(), None, ctypes.byref(in_job)):
            self.fail("IsProcessInJob failed")
        if in_job.value:
            self.skipTest("Controller is already in a job; ancestor policy is unqualified")
        job = ctypes.c_void_p()
        self.assertEqual(self.lib.pa_win_create(ctypes.byref(job)), 0)
        self.addCleanup(self.lib.pa_win_dispose, job)
        return job

    def test_invalid_prepare_is_sticky(self):
        job = self.create_job()
        self.assertEqual(self.lib.pa_win_prepare(job, None, 0, None, 0, None, 0,
                                                 None, 0, None), 1)
        self.assertEqual(self.lib.pa_win_resume(job), 6)

    def test_suspended_birth_and_retained_counter(self):
        import msvcrt

        job = self.create_job()
        pairs = [os.pipe() for _ in range(3)]
        for pair in pairs:
            for fd in pair:
                self.addCleanup(os.close, fd)
        child_fds = (pairs[0][0], pairs[1][1], pairs[2][1])
        handles = [msvcrt.get_osfhandle(fd) for fd in child_fds]
        for handle in handles:
            os.set_handle_inheritable(handle, True)
            self.addCleanup(os.set_handle_inheritable, handle, False)
        pipes = (ctypes.c_void_p * 3)(*handles)
        code = ("import subprocess,sys;"
                "subprocess.run([sys.executable,'-I','-S','-c',"
                "'import time; t=time.process_time()+0.05; "
                "exec(\"while time.process_time()<t: pass\")'],check=True);"
                "print('PA_MARKER',flush=True)")
        command = subprocess.list2cmdline([sys.executable, "-I", "-S", "-c", code])
        env = "SystemRoot=" + os.environ["SystemRoot"] + "\0\0"
        cwd = str(Path(self.tmp.name).resolve())
        app = str(Path(sys.executable).resolve())
        args = (app, len(app) + 1, command, len(command) + 1, env, len(env),
                cwd, len(cwd) + 1, pipes)
        self.assertEqual(self.lib.pa_win_prepare(job, *args), 0)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.PeekNamedPipe.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
                                         ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
        available = ctypes.c_uint32()
        read_handle = msvcrt.get_osfhandle(pairs[1][0])
        self.assertTrue(kernel.PeekNamedPipe(read_handle, None, 0, None, ctypes.byref(available), None))
        self.assertEqual(available.value, 0)
        before = Counter()
        self.assertEqual(self.lib.pa_win_read(job, ctypes.byref(before)), 0)
        self.assertEqual(before.active, 1)
        self.assertEqual(self.lib.pa_win_resume(job), 0)
        exit_code = ctypes.c_uint32()
        deadline = time.monotonic() + 10
        while True:
            status = self.lib.pa_win_root_exit(job, ctypes.byref(exit_code))
            if status != 8 or time.monotonic() >= deadline:
                break
            time.sleep(0.02)
        self.assertEqual(status, 0)
        self.assertEqual(exit_code.value, 0)
        after = Counter()
        self.assertEqual(self.lib.pa_win_read(job, ctypes.byref(after)), 0)
        self.assertEqual(after.active, 0)
        self.assertGreaterEqual(after.total, 2)
        self.assertGreater(after.cpu_ns, 0)
        self.assertEqual(self.lib.pa_win_order(ctypes.byref(before), ctypes.byref(after)), 0)
        self.assertEqual(os.read(pairs[1][0], 64), b"PA_MARKER\r\n")
        self.assertEqual(self.lib.pa_win_stop(job), 0)


if __name__ == "__main__":
    unittest.main()
