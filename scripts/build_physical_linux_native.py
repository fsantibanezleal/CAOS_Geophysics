"""Build pinned private Linux primitives and check their ABI. Never launch science."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

NATIVE = Path(__file__).resolve().parent / "native"
SOURCE_HASHES = {
    "physical_accounting_linux.c": "b6701c68ab8b24689add09ae03e9839fba729157b6954fc422628f7fee0b6226",
    "physical_accounting_linux.h": "223ed06e845ba71571baac567f59f7cc01c0e8dceb9a4ca4de2392b7cbe261b5",
    "physical_controller_linux_abi.c": "0f7dfaf15ceeeaff3aaa695a830650ee4734de5ed23c635f081b40af82ab1f84",
    "physical_drain_linux.c": "4bd61668a201d0807eddfcbf844a5391806380a8c314ac6ea8073b95b0d3fa29",
    "physical_drain_linux.h": "4fc20e6180fb514562a3dc2b488689d6598d4d0463b7390b7043ec781a4650ef",
    "physical_launch_linux.c": "4df15866f98b3fd7114e93b0fbafeb3c6da9a6315f587c0b086a52a2e252db1e",
    "physical_launch_linux.h": "34aa5484709729ceb608cfa717c0969f43531ab9035a3b6aad1ce537c32e870c",
}
SOURCE_PIN = "cb363f011140ce9b4dd446ca05a92950482716cd91c15c95edbd03e5f13898c4"
RECIPE = "physical-linux-native-build-1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def verify_sources(directory):
    if digest(canonical(SOURCE_HASHES)) != SOURCE_PIN:
        raise ValueError("source manifest pin mismatch")
    result = {}
    for name, expected in SOURCE_HASHES.items():
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing or indirect source: " + name)
        with path.open("rb") as f:
            data = f.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ValueError("oversized source: " + name)
        data = data.replace(b"\r\n", b"\n")
        if digest(data) != expected:
            raise ValueError("source pin mismatch: " + name)
        result[name] = data
    return result


def expected_abi():
    values = {"sizeof.pointer": 8, "sizeof.size_t": 8, "sizeof.int": 4}
    layouts = {
        "pa_linux_counter": (32, {"usage_usec": 0, "user_usec": 8, "system_usec": 16, "cpu_ns": 24}),
        "pl_linux_spec": (72, {"device": 0, "inode": 8, "mount_id": 16, "controller_uid": 24,
            "controller_gid": 28, "compute_uid": 32, "compute_gid": 36, "executable": 40,
            "argv": 48, "argc": 56, "stdin_fd": 60, "stdout_fd": 64, "stderr_fd": 68}),
        "pl_linux_child": (40, {"pid": 0, "pidfd": 4, "channel_fd": 8, "go_sent": 12,
            "device": 16, "inode": 24, "mount_id": 32}),
        "clone_args": (88, dict(zip(("flags", "pidfd", "child_tid", "parent_tid", "exit_signal",
            "stack", "stack_size", "tls", "set_tid", "set_tid_size", "cgroup"), range(0, 88, 8)))),
        "statx": (256, {"stx_mask": 0, "stx_ino": 32, "stx_mnt_id": 144}),
        "__user_cap_header_struct": (8, {"version": 0, "pid": 4}),
        "__user_cap_data_struct": (12, {"effective": 0, "permitted": 4, "inheritable": 8}),
    }
    for name, (size, fields) in layouts.items():
        values["sizeof." + name] = size
        for field, offset in fields.items():
            values["offsetof." + name + "." + field] = offset
    for name, value in {"CLONE_INTO_CGROUP": 1 << 33, "CLONE_PIDFD": 0x1000,
        "STATX_MNT_ID": 0x1000, "P_PIDFD": 3, "SYS_clone3": 435, "SYS_statx": 332,
        "SYS_pidfd_send_signal": 424, "SYS_close_range": 436, "SYS_capget": 125,
        "SYS_capset": 126, "_LINUX_CAPABILITY_VERSION_3": 0x20080522}.items():
        values["value." + name] = value
    return values


def parse_probe(raw):
    values = {}
    for line in raw.decode("ascii").splitlines():
        key, sep, value = line.partition("=")
        if not sep or key in values or not value.isdecimal():
            raise ValueError("invalid ABI probe output")
        values[key] = int(value)
    if values != expected_abi():
        raise ValueError("Linux x64 ABI mismatch")
    return values


def build(output):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("native Linux x86_64 required")
    output = output.resolve()
    repo = NATIVE.parent.parent
    if output == repo or repo in output.parents:
        raise ValueError("output must be outside the repository")
    sources = verify_sources(NATIVE)
    # Exclusive destination. Never overwrite an earlier artifact.
    output.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix="native-build-", dir=output) as temporary:
            work = Path(temporary)
            for name, data in sources.items():
                (work / name).write_bytes(data)
            env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "SOURCE_DATE_EPOCH": "0", "TMPDIR": temporary}
            cc = "/usr/bin/cc"
            def run(args):
                return subprocess.run(args, cwd=work, env=env, check=True, capture_output=True,
                                      timeout=60).stdout
            flags = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-fPIC"]
            run([cc, *flags, "physical_controller_linux_abi.c", "-o", "abi-probe"])
            abi = parse_probe(run([str(work / "abi-probe")]))
            run([cc, *flags, "-shared", "-Wl,-z,defs,-z,relro,-z,now", "-Wl,--build-id=none",
                 "physical_accounting_linux.c", "physical_launch_linux.c", "physical_drain_linux.c",
                 "-o", "libphysical_linux.so"])
            library = (work / "libphysical_linux.so").read_bytes()
            report = {"recipe": RECIPE, "source_pin": SOURCE_PIN, "source_hashes": SOURCE_HASHES,
                      "recipe_sha256": digest(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
                      "compiler_sha256": digest(Path(cc).resolve().read_bytes()),
                      "compiler_version": run([cc, "--version"]).decode("ascii").splitlines()[0],
                      "library_sha256": digest(library), "abi": abi, "runtime_admission": "CLOSED"}
        with (output / "libphysical_linux.so").open("xb") as f:
            f.write(library)
        with (output / "build.json").open("xb") as f:
            f.write(canonical(report) + b"\n")
    except BaseException:
        # Only remove files created inside our newly created exclusive directory.
        for name in ("libphysical_linux.so", "build.json"):
            (output / name).unlink(missing_ok=True)
        output.rmdir()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new directory outside the repository")
    args = parser.parse_args()
    try:
        build(args.output)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, "native build failed: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
