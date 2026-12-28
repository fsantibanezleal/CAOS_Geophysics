"""Read-only sampled tmpfs allocation for an existing profile qualification."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time
from uuid import UUID

CAPACITY = 64 * 1024**2


def valid_job(name):
    try:
        return str(UUID(name)) == name
    except (ValueError, TypeError, AttributeError):
        return False


def allocated(fs):
    capacity = fs.f_blocks * fs.f_frsize
    free = fs.f_bfree * fs.f_frsize
    if capacity != CAPACITY or not 0 <= free <= capacity:
        raise ValueError("scratch_mount")
    return capacity - free


def sample(pid, expected):
    cwd = f"/proc/{pid}/cwd"
    if os.readlink(cwd) != str(expected):
        return None
    value = allocated(os.statvfs(cwd))
    return value if os.readlink(cwd) == str(expected) else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--custody", type=Path, required=True)
    parser.add_argument("--configuration-sha256", required=True)
    parser.add_argument("--seconds", type=int, default=5400)
    args = parser.parse_args()
    root = args.custody
    if (not root.is_absolute() or not re.fullmatch(r"/srv/fasl-data/geophysics-profile-host-custody-[a-z0-9-]+", str(root))
            or not re.fullmatch("[0-9a-f]{64}", args.configuration_sha256)
            or not 1 <= args.seconds <= 10800):
        raise ValueError("arguments")
    for path in (root, *root.parents):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError("custody_owner")
    seen = set()
    deadline = time.monotonic() + args.seconds
    while time.monotonic() < deadline:
        for intent in root.glob("*.custody-intent.json"):
            job = intent.name.removesuffix(".custody-intent.json")
            if not valid_job(job) or job in seen or (root / (job + ".receipt.json")).exists():
                continue
            info = intent.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_size > 65536:
                continue
            try:
                body = json.loads(intent.read_bytes())
                if (body["job_id"] != job or body["installation"]["configuration_sha256"] != args.configuration_sha256
                        or body["schema"] != "geophysics.profile-custody-intent/v1"):
                    continue
                method = body["relation"]["method_id"]
                if method not in ("ert.topographic-profile/v1", "traveltime.first-arrival-profile/v1"):
                    continue
                result = subprocess.run(["/usr/bin/systemctl", "show", "geophysics-profile-" + job + ".service",
                                         "-p", "MainPID", "--value"], capture_output=True, text=True, timeout=3)
                pid = result.stdout.strip()
                if result.returncode or not pid.isdigit() or int(pid) <= 0:
                    continue
                expected = root / job / "scratch"
                peak, count = None, 0
                while time.monotonic() < deadline:
                    try:
                        value = sample(pid, expected)
                    except (OSError, ValueError):
                        break
                    if value is None:
                        break
                    peak = value if peak is None else max(peak, value)
                    count += 1
                    time.sleep(.1)
                if count:
                    print(json.dumps(dict(schema="geophysics.profile-sampled-scratch/v1", job_id=job,
                        method=method, configuration_sha256=args.configuration_sha256,
                        sampled_allocated_peak_bytes=peak, samples=count, hard_limit_bytes=CAPACITY,
                        complete_peak_proved=False)), flush=True)
                    seen.add(job)
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                continue
        if len(list(root.glob("*.receipt.json"))) >= 40:
            return
        time.sleep(1)


if __name__ == "__main__":
    main()
