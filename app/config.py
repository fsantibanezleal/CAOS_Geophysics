"""Runtime configuration. Secrets enter through environment only."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


MIB = 1024 * 1024


def external_storage_path(value: Path, label: str) -> Path:
    """Private data and runtime files must never be stored in a checkout."""
    if not value.is_absolute():
        raise ValueError(f"{label} must be absolute")
    resolved = value.resolve()
    product = Path(__file__).resolve().parents[1]
    if resolved.is_relative_to(product) or any((parent / ".git").exists() for parent in (resolved, *resolved.parents)):
        raise ValueError(f"{label} must be outside repository checkouts")
    return resolved


def configured_data_path() -> Path:
    value = os.environ.get("GEOPHYSICS_DATA_DIR")
    if not value:
        raise ValueError("GEOPHYSICS_DATA_DIR must explicitly select external private storage")
    return external_storage_path(Path(value), "GEOPHYSICS_DATA_DIR")


def configured_profile_supervisor() -> Path | None:
    value = os.environ.get("GEOPHYSICS_PROFILE_LINUX_SUPERVISOR")
    if sys.platform == "linux" and os.environ.get("GEOPHYSICS_PROFILE_ONLINE_ENABLED") == "1" and not value:
        raise ValueError("Enabled Linux profiles require GEOPHYSICS_PROFILE_LINUX_SUPERVISOR")
    return Path(value) if value else None


def configured_profile_candidate() -> bool:
    value = os.environ.get("GEOPHYSICS_PROFILE_LANE", "installed")
    if value not in {"installed", "candidate-v1", "diagnostic-v1", "diagnostic-v2", "host-admission-v1"}:
        raise ValueError("unsupported GEOPHYSICS_PROFILE_LANE")
    return value == "candidate-v1"


def configured_profile_diagnostic() -> bool:
    configured_profile_candidate()  # Validate the same closed selector.
    return os.environ.get("GEOPHYSICS_PROFILE_LANE", "installed") == "diagnostic-v1"


def configured_profile_diagnostic_v2() -> bool:
    configured_profile_candidate()
    return os.environ.get("GEOPHYSICS_PROFILE_LANE", "installed") == "diagnostic-v2"


def configured_profile_host_admission() -> bool:
    configured_profile_candidate()
    return os.environ.get("GEOPHYSICS_PROFILE_LANE", "installed") == "host-admission-v1"


def configured_gravity_worker_python(enabled: bool) -> Path | None:
    value = os.environ.get("GEOPHYSICS_GRAVITY_L2_PYTHON")
    if not value:
        if enabled:
            raise ValueError("Enabled gravity L2 workers require GEOPHYSICS_GRAVITY_L2_PYTHON")
        return None
    path = Path(value)
    if not path.is_absolute() or not path.is_file():
        raise ValueError("GEOPHYSICS_GRAVITY_L2_PYTHON must identify an installed child interpreter")
    return path


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    auth_secret: str
    public_origin: str
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    db_path: Path | None = None
    cookie_secure: bool = True
    max_upload_bytes: int = 200 * MIB
    account_quota_bytes: int = 1024 * MIB
    max_dataset_bytes: int = 2 * MIB
    max_dataset_rows: int = 4096
    max_queued_jobs: int = 32
    worker_memory_bytes: int = 2 * 1024 * MIB
    worker_scratch_bytes: int = 1024 * MIB
    worker_wall_seconds: int = 600
    mt_online_enabled: bool = False  # Set only after the actual ML VPS admission receipt.
    gravity_l2_online_enabled: bool = False  # Set only after an M02-specific actual-host receipt.
    gravity_l2_python: Path | None = None
    magnetic_online_enabled: bool = False  # Set only after M03 numerical/resource admission on the ML VPS.
    profile_online_enabled: bool = False
    profile_python: Path | None = None
    profile_linux_supervisor: Path | None = None
    profile_linux_candidate: bool = False
    profile_linux_diagnostic: bool = False
    profile_linux_diagnostic_v2: bool = False
    profile_linux_host_admission: bool = False
    profile_linux_host_control: bool = False  # Isolated operator qualification only.
    auth_mode: str = "local"

    def __post_init__(self) -> None:
        if self.profile_linux_supervisor is not None and (not self.profile_linux_supervisor.is_absolute()
                or not self.profile_linux_supervisor.is_file()):
            raise ValueError("Linux profiles require an explicit installed supervisor")
        if self.profile_online_enabled and (self.profile_python is None
                or not self.profile_python.is_absolute() or not self.profile_python.is_file()):
            raise ValueError("Enabled profiles require an explicit pinned profile interpreter")
        if self.auth_mode not in {"local", "email"}:
            raise ValueError("GEOPHYSICS_AUTH_MODE must be local or email")
        if len(self.auth_secret) < 32:
            raise ValueError("GEOPHYSICS_AUTH_SECRET must be at least 32 characters")
        parsed = urlsplit(self.public_origin)
        if (
            parsed.scheme not in ("http", "https") or not parsed.netloc
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or parsed.username or parsed.password
        ):
            raise ValueError("public_origin must be an origin without a path")
        if self.cookie_secure and parsed.scheme != "https":
            raise ValueError("secure cookie requires an HTTPS public origin")
        if self.max_upload_bytes <= 0 or self.account_quota_bytes < self.max_upload_bytes:
            raise ValueError("invalid upload or account quota")
        if (self.max_dataset_bytes <= 0 or self.max_dataset_rows < 4 or self.max_queued_jobs < 1
                or self.worker_memory_bytes <= 0 or self.worker_scratch_bytes <= 0
                or self.worker_wall_seconds <= 0):
            raise ValueError("invalid processing limits")
        if not self.data_dir.is_absolute():
            raise ValueError("data_dir must be absolute")
        if self.db_path is not None and not self.db_path.is_absolute():
            raise ValueError("db_path must be absolute")
        external_storage_path(self.data_dir, "data_dir")
        if self.db_path is not None:
            external_storage_path(self.db_path, "db_path")

    @property
    def database_path(self) -> Path:
        return self.db_path or self.data_dir / "api.sqlite3"

    @property
    def database_url(self) -> str:
        return "sqlite+aiosqlite:///" + self.database_path.as_posix()

    @property
    def release_manifest_path(self) -> Path:
        # Resolve through the immutable release checkout, not the mutable
        # current symlink used by systemd during a cutover.
        return Path(__file__).resolve().parents[2] / "release.json"

    @classmethod
    def from_env(cls) -> "Settings":
        data = configured_data_path()
        db = os.environ.get("GEOPHYSICS_DB_PATH")
        return cls(
            data_dir=data,
            db_path=Path(db) if db else None,
            auth_secret=os.environ["GEOPHYSICS_AUTH_SECRET"],
            public_origin=os.environ["GEOPHYSICS_PUBLIC_ORIGIN"].rstrip("/"),
            smtp_host=os.environ.get("GEOPHYSICS_SMTP_HOST", ""),
            smtp_port=int(os.environ.get("GEOPHYSICS_SMTP_PORT", "587")),
            smtp_username=os.environ.get("GEOPHYSICS_SMTP_USERNAME", ""),
            smtp_password=os.environ.get("GEOPHYSICS_SMTP_PASSWORD", ""),
            smtp_from=os.environ.get("GEOPHYSICS_SMTP_FROM", ""),
            mt_online_enabled=os.environ.get("GEOPHYSICS_MT_ONLINE_ENABLED") == "1",
            gravity_l2_online_enabled=os.environ.get("GEOPHYSICS_GRAVITY_L2_ONLINE_ENABLED") == "1",
            gravity_l2_python=configured_gravity_worker_python(
                os.environ.get("GEOPHYSICS_GRAVITY_L2_ONLINE_ENABLED") == "1"),
            magnetic_online_enabled=os.environ.get("GEOPHYSICS_MAGNETIC_ONLINE_ENABLED") == "1",
            profile_online_enabled=os.environ.get("GEOPHYSICS_PROFILE_ONLINE_ENABLED") == "1",
            profile_python=Path(os.environ["GEOPHYSICS_PROFILE_PYTHON"]) if os.environ.get("GEOPHYSICS_PROFILE_PYTHON") else None,
            profile_linux_supervisor=configured_profile_supervisor(),
            profile_linux_candidate=configured_profile_candidate(),
            profile_linux_diagnostic=configured_profile_diagnostic(),
            profile_linux_diagnostic_v2=configured_profile_diagnostic_v2(),
            profile_linux_host_admission=configured_profile_host_admission(),
            auth_mode=os.environ.get("GEOPHYSICS_AUTH_MODE", "local"),
        )


@dataclass(frozen=True)
class WorkerSettings:
    """Storage-only worker configuration; no auth or SMTP secret is required."""

    data_dir: Path
    db_path: Path | None = None
    mt_online_enabled: bool = False
    gravity_l2_online_enabled: bool = False
    magnetic_online_enabled: bool = False
    gravity_l2_python: Path | None = None
    profile_online_enabled: bool = False
    profile_python: Path | None = None
    profile_linux_supervisor: Path | None = None
    profile_linux_candidate: bool = False
    profile_linux_diagnostic: bool = False
    profile_linux_diagnostic_v2: bool = False
    profile_linux_host_admission: bool = False
    profile_linux_host_control: bool = False

    def __post_init__(self) -> None:
        if self.profile_linux_supervisor is not None and (not self.profile_linux_supervisor.is_absolute()
                or not self.profile_linux_supervisor.is_file()):
            raise ValueError("Linux profiles require an explicit installed supervisor")
        if self.profile_online_enabled and (self.profile_python is None
                or not self.profile_python.is_absolute() or not self.profile_python.is_file()):
            raise ValueError("Enabled profiles require an explicit pinned profile interpreter")
        if self.gravity_l2_online_enabled and (self.gravity_l2_python is None
                or not self.gravity_l2_python.is_absolute() or not self.gravity_l2_python.is_file()):
            raise ValueError("Enabled gravity L2 workers require an explicit pinned child interpreter")
        if not self.data_dir.is_absolute() or (self.db_path is not None and not self.db_path.is_absolute()):
            raise ValueError("worker data and database paths must be absolute")
        external_storage_path(self.data_dir, "worker data_dir")
        if self.db_path is not None:
            external_storage_path(self.db_path, "worker db_path")

    @property
    def database_path(self) -> Path:
        return self.db_path or self.data_dir / "api.sqlite3"

    @property
    def database_url(self) -> str:
        return "sqlite+aiosqlite:///" + self.database_path.as_posix()

    @property
    def release_manifest_path(self) -> Path:
        return Path(__file__).resolve().parents[2] / "release.json"

    @classmethod
    def from_env(cls) -> "WorkerSettings":
        data = configured_data_path()
        db = os.environ.get("GEOPHYSICS_DB_PATH")
        return cls(data_dir=data, db_path=Path(db) if db else None,
                   mt_online_enabled=os.environ.get("GEOPHYSICS_MT_ONLINE_ENABLED") == "1",
                   gravity_l2_online_enabled=os.environ.get("GEOPHYSICS_GRAVITY_L2_ONLINE_ENABLED") == "1",
                   magnetic_online_enabled=os.environ.get("GEOPHYSICS_MAGNETIC_ONLINE_ENABLED") == "1",
                   gravity_l2_python=configured_gravity_worker_python(
                       os.environ.get("GEOPHYSICS_GRAVITY_L2_ONLINE_ENABLED") == "1"),
                   profile_online_enabled=os.environ.get("GEOPHYSICS_PROFILE_ONLINE_ENABLED") == "1",
                   profile_python=Path(os.environ["GEOPHYSICS_PROFILE_PYTHON"]) if os.environ.get("GEOPHYSICS_PROFILE_PYTHON") else None,
                   profile_linux_supervisor=configured_profile_supervisor(),
                   profile_linux_candidate=configured_profile_candidate(),
                   profile_linux_diagnostic=configured_profile_diagnostic(),
                   profile_linux_diagnostic_v2=configured_profile_diagnostic_v2(),
                   profile_linux_host_admission=configured_profile_host_admission())
