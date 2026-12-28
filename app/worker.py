"""Single-worker, bounded child-process executor for private processing jobs."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import subprocess
import stat
import sys
import time
import uuid
from pathlib import Path

import psutil
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.bundle import build_bundle
from app.config import Settings, WorkerSettings
from app.database import make_engine, reconcile_private_files, require_migration_head
from app.errors import ApiError
from app.models import ObservationDataset, ProcessingJob, RawAsset, SourceRecord, utcnow
from app.mt_contract import M05_ID, M06_ID
from app.gravity_l2_contract import METHOD_ID as GRAVITY_L2_ID
from app.magnetic_contract import METHOD_ID as MAGNETIC_ID
from app.profile_contract import PROFILE_METHODS, profile_child_hash, profile_code_hashes
from app.profile_compute import profile_command
from app.projects import _verified_file
from app.processing_contract import (
    METHOD_ID, canonical_bytes, checked_derived_path, dataset_key, result_key,
    sha256, validate_dataset_identity, validate_result_identity, verified_json,
)


@contextlib.contextmanager
def _worker_lock(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    lock_path = root / ".processing-worker.lock"
    if lock_path.is_symlink():
        raise RuntimeError("worker lock path is a symlink")
    with lock_path.open("a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("another processing worker owns the lock") from exc
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError("another processing worker owns the lock") from exc
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


async def _recover_interrupted(sessions: async_sessionmaker) -> None:
    async with sessions() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        rows = (await session.execute(select(ProcessingJob).where(ProcessingJob.state == "running"))).scalars().all()
        for job in rows:
            job.state = "failed"
            job.error_code = "worker_interrupted"
            job.error_message = "Worker stopped before recording a result; inspect private staging before retry"
            job.finished_at = utcnow()
        await session.commit()


async def _claim(sessions: async_sessionmaker, worker_id: str, *,
                 exclude_method_id: str | None = None,
                 exclude_method_ids: tuple[str, ...] = ()) -> ProcessingJob | None:
    async with sessions() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        from app.physical_contract import CORRECTION, TRANSFORM
        query = select(ProcessingJob).where(ProcessingJob.state == "queued",
            ProcessingJob.method_id.not_in((CORRECTION, TRANSFORM)))
        if exclude_method_id is not None:
            query = query.where(ProcessingJob.method_id != exclude_method_id)
        if exclude_method_ids:
            query = query.where(ProcessingJob.method_id.not_in(exclude_method_ids))
        row = (await session.execute(query.order_by(
            ProcessingJob.created_at, ProcessingJob.id).limit(1))).scalar_one_or_none()
        if row is None:
            await session.rollback()
            return None
        row.state = "running"
        row.started_at = utcnow()
        row.worker_id = worker_id
        await session.commit()
        return row


async def _cancel_requested(sessions: async_sessionmaker, job_id: str) -> bool:
    async with sessions() as session:
        return bool((await session.execute(select(ProcessingJob.cancel_requested).where(
            ProcessingJob.id == job_id,
        ))).scalar_one())


def _command(job: ProcessingJob, input_path: Path, output_path: Path) -> list[str]:
    return [
        sys.executable, "-m", "app.compute", "--input", str(input_path), "--output", str(output_path),
        "--job-id", job.id, "--dataset-sha256", job.dataset_sha256,
        "--request-sha256", job.request_sha256,
        "--threshold", str(job.request_json["parameters"]["threshold"]),
        "--memory-limit", str(job.preflight["memory_limit_bytes"]),
        "--scratch-limit", str(job.preflight["scratch_limit_bytes"]),
    ]


def _mt_command(job: ProcessingJob, input_path: Path, raw_path: Path, output_path: Path,
                raw_bytes: int) -> list[str]:
    return [
        sys.executable, "-m", "app.mt_compute", "--input", str(input_path),
        "--raw", str(raw_path), "--output", str(output_path), "--job-id", job.id,
        "--dataset-sha256", job.dataset_sha256, "--request-sha256", job.request_sha256,
        "--raw-sha256", job.request_json["raw_sha256"], "--raw-bytes", str(raw_bytes),
        "--method-id", job.method_id,
        "--parameters", json.dumps(job.request_json["parameters"], sort_keys=True, separators=(",", ":")),
        "--qc-screen-sha256", job.request_json.get("qc_screen_sha256", ""),
        "--memory-limit", str(job.preflight["memory_limit_bytes"]),
        "--scratch-limit", str(job.preflight["scratch_limit_bytes"]),
    ]


def _gravity_l2_command(job: ProcessingJob, input_path: Path, raw_path: Path, output_path: Path,
                        asset: RawAsset, python: Path | None) -> list[str]:
    if python is None or not python.is_absolute() or not python.is_file():
        raise ApiError(503, "gravity_runtime_unavailable", "Pinned gravity L2 child runtime is unavailable")
    return [
        str(python), "-m", "app.gravity_l2_compute", "--input", str(input_path),
        "--raw", str(raw_path), "--output", str(output_path), "--job-id", job.id,
        "--dataset-sha256", job.dataset_sha256, "--request-sha256", job.request_sha256,
        "--raw-sha256", job.request_json["raw_sha256"], "--raw-bytes", str(asset.byte_count),
        "--method-id", job.method_id,
        "--raw-asset-id", asset.id, "--source-id", job.request_json["source_id"],
        "--parameters", json.dumps(job.request_json["parameters"], sort_keys=True, separators=(",", ":")),
        "--implementation-sha256", json.dumps(job.request_json["implementation_sha256"], sort_keys=True, separators=(",", ":")),
        "--memory-limit", str(job.preflight["memory_limit_bytes"]),
        "--scratch-limit", str(job.preflight["scratch_limit_bytes"]),
    ]


def _magnetic_command(job: ProcessingJob, input_path: Path, raw_path: Path, output_path: Path,
                      asset: RawAsset) -> list[str]:
    return [
        sys.executable, "-m", "app.magnetic_compute", "--input", str(input_path),
        "--raw", str(raw_path), "--output", str(output_path), "--job-id", job.id,
        "--dataset-sha256", job.dataset_sha256, "--request-sha256", job.request_sha256,
        "--raw-sha256", job.request_json["raw_sha256"], "--raw-bytes", str(asset.byte_count),
        "--raw-asset-id", asset.id, "--source-id", job.request_json["source_id"],
        "--parameters", json.dumps(job.request_json["parameters"], sort_keys=True, separators=(",", ":")),
        "--memory-limit", str(job.preflight["memory_limit_bytes"]),
        "--scratch-limit", str(job.preflight["scratch_limit_bytes"]),
    ]


def _terminate_tree(pid: int) -> None:
    try:
        root = psutil.Process(pid)
        processes = root.children(recursive=True) + [root]
    except psutil.NoSuchProcess:
        return
    for process in processes:
        with contextlib.suppress(psutil.NoSuchProcess, psutil.AccessDenied):
            process.terminate()
    _gone, alive = psutil.wait_procs(processes, timeout=2)
    for process in alive:
        with contextlib.suppress(psutil.NoSuchProcess, psutil.AccessDenied):
            process.kill()
    psutil.wait_procs(alive, timeout=2)


def _rss_tree(pid: int) -> int:
    try:
        process = psutil.Process(pid)
        members = [process, *process.children(recursive=True)]
        return sum(item.memory_info().rss for item in members if item.is_running())
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return 0


def _profile_config_entries(stage: Path) -> tuple[list[Path], list[Path]]:
    """Admit only the pinned library's config file and empty nested directory."""
    root = stage / ".pygimli-config"
    if not root.exists() and not root.is_symlink():
        return [], []
    dirs = [root, root / "pygimli", root / "pygimli" / "pygimli"]
    files = [root / "pygimli" / "config.json"]
    for directory in dirs:
        if directory.is_symlink() or (hasattr(directory, "is_junction") and directory.is_junction()):
            raise RuntimeError("linked native config requires operator recovery")
        if directory.exists() and (not directory.is_dir() or any(item not in dirs + files for item in directory.iterdir())):
            raise RuntimeError("unknown native config requires operator recovery")
    existing = []
    for item in files:
        if item.is_symlink() or (item.exists() and not item.is_file()):
            raise RuntimeError("unknown native config requires operator recovery")
        if item.exists():
            existing.append(item)
    return existing, [directory for directory in reversed(dirs) if directory.exists()]


def _stage_bytes(stage: Path) -> int:
    entries = set(stage.iterdir())
    cache = stage / ".matplotlib"
    native_files, _ = _profile_config_entries(stage)
    allowed_dirs = {cache, stage / ".pygimli-config"}
    for item in entries:
        try:
            mode = item.lstat().st_mode
        except FileNotFoundError:
            # A child can atomically remove a short-lived cache lock between
            # directory enumeration and accounting; it no longer consumes disk.
            continue
        if stat.S_ISLNK(mode) or (not stat.S_ISREG(mode) and not (stat.S_ISDIR(mode) and item in allowed_dirs)):
            raise RuntimeError("unknown worker staging entry requires operator recovery")
    try:
        cache_mode = cache.lstat().st_mode
    except FileNotFoundError:
        cache_mode = None
    if cache_mode is not None and (stat.S_ISLNK(cache_mode) or not stat.S_ISDIR(cache_mode)):
        raise RuntimeError("unknown worker cache entry requires operator recovery")
    cached = set(cache.iterdir()) if cache_mode is not None else set()
    for item in cached:
        try:
            mode = item.lstat().st_mode
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(mode):
            raise RuntimeError("unknown worker cache entry requires operator recovery")
    total = 0
    for item in entries | cached | set(native_files):
        try:
            current = item.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(current.st_mode):
            if stat.S_ISDIR(current.st_mode) and item in allowed_dirs:
                continue
            raise RuntimeError("unknown worker staging file requires operator recovery")
        total += current.st_size
    return total


def _clear_known_stage(stage: Path) -> None:
    expected = {stage / "result.json", stage / "stderr.txt"}
    snapshot = stage / "source.edi"
    cache = stage / ".matplotlib"
    native_files, native_dirs = _profile_config_entries(stage)
    entries = set(stage.iterdir())
    if (not expected <= entries or not entries <= expected | {cache, snapshot, stage / ".pygimli-config"}
            or any(item.is_symlink() or not item.is_file() for item in expected | (entries & {snapshot}))):
        raise RuntimeError("unknown worker staging entry requires operator recovery")
    if cache in entries:
        if cache.is_symlink() or not cache.is_dir() or any(
            item.is_symlink() or not item.is_file() for item in cache.iterdir()
        ):
            raise RuntimeError("unknown worker cache entry requires operator recovery")
        for item in cache.iterdir():
            item.unlink()
        cache.rmdir()
    for item in native_files:
        item.unlink()
    for directory in native_dirs:
        directory.rmdir()
    for item in expected:
        item.unlink()
    if snapshot in entries:
        snapshot.unlink()
    stage.rmdir()


async def _finish_failure(
    sessions: async_sessionmaker, job_id: str, code: str, message: str,
    *, wall_ms: int, peak_rss: int | None, scratch_bytes: int | None,
) -> None:
    async with sessions() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        job = (await session.execute(select(ProcessingJob).where(ProcessingJob.id == job_id))).scalar_one()
        if job.state != "running":
            raise RuntimeError("job state changed while worker was executing")
        job.state = "cancelled" if code == "user_cancelled" else "failed"
        job.error_code = code
        job.error_message = message[:500]
        job.wall_ms = wall_ms
        job.peak_rss_bytes = peak_rss
        job.scratch_bytes = scratch_bytes
        job.finished_at = utcnow()
        await session.commit()


async def _execute(settings: Settings | WorkerSettings, sessions: async_sessionmaker, job: ProcessingJob, poll_interval: float) -> None:
    if job.method_id in PROFILE_METHODS and os.name == "posix" and settings.profile_linux_supervisor is not None:
        from app.profile_linux_worker import execute
        await execute(settings,sessions,job,poll_interval)
        return
    if job.method_id == 'seismic.waveform-qc-classical/v1':
        from app.waveform_worker import execute
        await execute(settings,sessions,job,poll_interval)
        return
    stage_root = settings.data_dir / ".job-staging"
    if stage_root.is_symlink():
        raise RuntimeError("worker staging root requires operator recovery")
    stage_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    stage = stage_root / job.id
    stage.mkdir(mode=0o700)
    output = stage / "result.json"
    error_path = stage / "stderr.txt"
    input_key = dataset_key(str(job.owner_id), job.project_id, job.dataset_id)
    input_path = checked_derived_path(settings, input_key)
    started = time.monotonic()
    peak = 0
    scratch_peak = 0
    code: str | None = None
    message = ""
    process: subprocess.Popen | None = None
    try:
        if job.method_id in (M05_ID, M06_ID) and not settings.mt_online_enabled:
            raise ApiError(409, "host_admission_pending", "MT worker admission is closed")
        if job.method_id == GRAVITY_L2_ID and not settings.gravity_l2_online_enabled:
            raise ApiError(409, "host_admission_pending", "M02 ordinary-L2 worker admission is closed")
        if job.method_id == MAGNETIC_ID and not settings.magnetic_online_enabled:
            raise ApiError(409, "host_admission_pending", "M03 worker admission is closed pending measured ML VPS resource evidence")
        if job.method_id in PROFILE_METHODS and not settings.profile_online_enabled:
            raise ApiError(409, "host_admission_pending", "Profile worker admission is closed")
        async with sessions() as session:
            dataset = (await session.execute(select(ObservationDataset).where(
                ObservationDataset.id == job.dataset_id, ObservationDataset.owner_id == job.owner_id,
                ObservationDataset.project_id == job.project_id,
            ))).scalar_one()
            asset = None
            if job.method_id in (M05_ID, M06_ID, GRAVITY_L2_ID, MAGNETIC_ID, *PROFILE_METHODS):
                asset = (await session.execute(select(RawAsset).where(
                    RawAsset.id == dataset.raw_asset_id, RawAsset.owner_id == job.owner_id,
                    RawAsset.project_id == job.project_id,
                ))).scalar_one_or_none()
            source = None
            if job.method_id in (GRAVITY_L2_ID, MAGNETIC_ID) and asset is not None:
                source = (await session.execute(select(SourceRecord).where(
                    SourceRecord.id == asset.source_id, SourceRecord.owner_id == job.owner_id,
                    SourceRecord.project_id == job.project_id,
                ))).scalar_one_or_none()
        if dataset.sha256 != job.dataset_sha256 or dataset.storage_key != input_key:
            raise ApiError(409, "dataset_changed", "Admitted dataset identity changed")
        payload = verified_json(settings, input_key, dataset.sha256, dataset.byte_count)
        validate_dataset_identity(payload, dataset)
        if job.method_id in (GRAVITY_L2_ID, MAGNETIC_ID) and (
                asset is None or source is None or payload.get("physical_metadata") != asset.physical_metadata
                or payload.get("source", {}).get("source_id") != source.id
                or payload.get("source", {}).get("citation") != source.citation
                or payload.get("source", {}).get("rights_decision") != source.rights_decision
                or payload.get("source", {}).get("rights_statement") != source.rights_statement
                or payload.get("source", {}).get("attribution") != source.attribution
                or source.declared_format != ("magnetic_csv" if job.method_id == MAGNETIC_ID else "gravity_csv")):
            raise ApiError(409, "source_integrity_failed", "Scientific dataset metadata differs from its current owner/source record")
        if sha256(canonical_bytes(job.request_json)) != job.request_sha256 or job.method_id not in (METHOD_ID, M05_ID, M06_ID, GRAVITY_L2_ID, MAGNETIC_ID, *PROFILE_METHODS):
            raise ApiError(409, "request_changed", "Admitted request identity changed")
        raw_path = None
        if job.method_id in PROFILE_METHODS and (
                job.request_json.get("profile_child_sha256") != profile_child_hash()
                or job.request_json.get("profile_code_hashes") != profile_code_hashes(job.method_id)):
            raise ApiError(409, "engine_changed", "Admitted profile producer code differs from the worker release")
        if job.method_id in (M05_ID, M06_ID, GRAVITY_L2_ID, MAGNETIC_ID, *PROFILE_METHODS):
            if (asset is None or asset.id != job.request_json.get("raw_asset_id")
                    or asset.sha256 != job.request_json.get("raw_sha256")
                    or asset.sha256 != dataset.raw_sha256):
                raise ApiError(409, "raw_integrity_failed", "Admitted scientific original identity changed")
            raw_path = _verified_file(settings, asset)
        if job.method_id in (GRAVITY_L2_ID, MAGNETIC_ID) and (
                source is None or source.id != job.request_json.get("source_id")
                or source.sha256 != asset.sha256 or source.private_storage_permission != "attested"
                or source.rights_decision == "forbidden"):
            raise ApiError(409, "source_integrity_failed", "Scientific source rights/hash receipt changed after admission")
        limits = job.preflight
        repo_root = Path(__file__).resolve().parents[1]
        environment = {
            "PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(repo_root),
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8",
            "TMP": str(stage), "TEMP": str(stage), "TMPDIR": str(stage),
        }
        if os.name == "nt":
            for name in ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "PROGRAMDATA", "ALLUSERSPROFILE"):
                if name in os.environ:
                    environment[name] = os.environ[name]
        if raw_path is not None:
            # Scientific readers use Path.home(); keep their config/cache lookup
            # inside the per-job private staging boundary.
            environment["HOME"] = str(stage)
            environment["USERPROFILE"] = str(stage)
            environment["MPLCONFIGDIR"] = str(stage / ".matplotlib")
            # pyGIMLi reads its platform config directory during import, before
            # noCache can be applied. Never inherit the operator's config path.
            environment["APPDATA"] = str(stage / ".pygimli-config")
            environment["LOCALAPPDATA"] = str(stage / ".pygimli-config")
            environment["XDG_CONFIG_HOME"] = str(stage / ".pygimli-config")
            environment["NUMBER_OF_PROCESSORS"] = "1"
            for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                             "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
                environment[variable] = "1"
        with error_path.open("xb") as errors:
            command = (profile_command(job, input_path, raw_path, output, settings.profile_python)
                       if job.method_id in PROFILE_METHODS else
                       _command(job, input_path, output) if raw_path is None else
                       _gravity_l2_command(job, input_path, raw_path, output, asset,
                                           getattr(settings, "gravity_l2_python", None))
                       if job.method_id == GRAVITY_L2_ID else
                       _magnetic_command(job, input_path, raw_path, output, asset)
                       if job.method_id == MAGNETIC_ID else
                       _mt_command(job, input_path, raw_path, output, asset.byte_count))
            process = subprocess.Popen(
                command,
                cwd=stage, env=environment,
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors,
                shell=False, start_new_session=(os.name == "posix"),
            )
            while process.poll() is None:
                peak = max(peak, _rss_tree(process.pid))
                scratch_peak = max(scratch_peak, _stage_bytes(stage))
                elapsed = time.monotonic() - started
                if await _cancel_requested(sessions, job.id):
                    code, message = "user_cancelled", "Owner cancelled processing"
                elif elapsed > limits["wall_limit_seconds"]:
                    code, message = "job_timeout", "Processing exceeded wall-time limit"
                elif peak > limits["memory_limit_bytes"]:
                    code, message = "job_memory_limit", "Processing exceeded RSS limit"
                elif scratch_peak > limits["scratch_limit_bytes"]:
                    code, message = "job_scratch_limit", "Processing exceeded scratch limit"
                if code:
                    _terminate_tree(process.pid)
                    break
                await asyncio.sleep(poll_interval)
            process.wait(timeout=5)
            if process.stdin is not None:
                process.stdin.close()
        peak = max(peak, _rss_tree(process.pid))
        scratch_peak = max(scratch_peak, _stage_bytes(stage))
        if code is None and scratch_peak > limits["scratch_limit_bytes"]:
            code, message = "job_scratch_limit", "Processing exceeded scratch limit"
        if code is None and time.monotonic() - started > limits["wall_limit_seconds"]:
            code, message = "job_timeout", "Processing exceeded wall-time limit"
        if code is None and await _cancel_requested(sessions, job.id):
            code, message = "user_cancelled", "Owner cancelled processing"
        if code is None and process.returncode != 0:
            detail = error_path.read_text(encoding="utf-8", errors="replace")[:300]
            code = "degenerate_mad_scale" if "degenerate_mad_scale" in detail else "processing_failed"
            message = ("Profile processing failed; original and job identities remain available"
                       if job.method_id in PROFILE_METHODS else detail or "Processing child exited without a result")
        if code is None and (not output.is_file() or output.is_symlink()):
            code, message = "result_missing", "Processing child produced no result"
        if code is None:
            result_bytes = output.read_bytes()
            if len(result_bytes) > limits["scratch_limit_bytes"]:
                code, message = "job_scratch_limit", "Result exceeds scratch limit"
            else:
                result = verified_json_from_bytes(result_bytes)
                validate_result_identity(result, job)
                if job.method_id in PROFILE_METHODS:
                    # The fixed path-invoked profile child carries its own code
                    # and numerical-module hashes, checked by its contract.
                    compute = None
                elif job.method_id == METHOD_ID:
                    import app.compute as compute
                elif job.method_id == GRAVITY_L2_ID:
                    import app.gravity_l2_compute as compute
                elif job.method_id == MAGNETIC_ID:
                    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
                    import magnetic_processing as compute
                else:
                    import app.mt_compute as compute
                if compute is not None and result.get("engine_sha256") != hashlib.sha256(Path(compute.__file__).read_bytes()).hexdigest():
                    raise ApiError(409, "engine_changed", "Processing engine digest differs from executed code")
                try:
                    build_bundle(payload, result, dataset.sha256, sha256(result_bytes))
                except ValueError as exc:
                    raise ApiError(409, "result_invalid", "Child result failed the typed bundle contract") from exc
                key = result_key(str(job.owner_id), job.project_id, job.id)
                target = checked_derived_path(settings, key)
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() or target.is_symlink():
                    raise ApiError(409, "derived_state_unresolved", "Result target already exists")
                try:
                    os.link(output, target)
                except FileExistsError as exc:
                    raise ApiError(409, "derived_state_unresolved", "Result target appeared during installation") from exc
                async with sessions() as session:
                    await session.execute(text("BEGIN IMMEDIATE"))
                    current = (await session.execute(select(ProcessingJob).where(ProcessingJob.id == job.id))).scalar_one()
                    if current.cancel_requested or current.state != "running":
                        raise RuntimeError("job changed during result commit; preserve result for recovery")
                    current.state = "succeeded"
                    current.result_key = key
                    current.result_sha256 = sha256(result_bytes)
                    current.result_bytes = len(result_bytes)
                    current.wall_ms = int((time.monotonic() - started) * 1000)
                    current.peak_rss_bytes = peak
                    current.scratch_bytes = scratch_peak
                    current.finished_at = utcnow()
                    await session.commit()
        if code is not None:
            await _finish_failure(
                sessions, job.id, code, message,
                wall_ms=int((time.monotonic() - started) * 1000), peak_rss=peak,
                scratch_bytes=scratch_peak,
            )
        if not output.exists():
            output.touch(exist_ok=True)
        _clear_known_stage(stage)
    except Exception as exc:
        if process is not None and process.poll() is None:
            _terminate_tree(process.pid)
            process.wait(timeout=5)
        if isinstance(exc, ApiError):
            await _finish_failure(
                sessions, job.id, exc.code, exc.message,
                wall_ms=int((time.monotonic() - started) * 1000), peak_rss=peak,
                scratch_bytes=scratch_peak,
            )
            if not output.exists():
                output.touch(exist_ok=True)
            if not error_path.exists():
                error_path.touch(exist_ok=True)
            _clear_known_stage(stage)
        else:
            raise


def verified_json_from_bytes(raw: bytes) -> dict:
    import json
    try:
        value = json.loads(raw)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ApiError(409, "result_invalid", "Child result is not valid JSON") from exc
    if not isinstance(value, dict):
        raise ApiError(409, "result_invalid", "Child result is not a JSON object")
    try:
        canonical = canonical_bytes(value)
    except (TypeError, ValueError) as exc:
        raise ApiError(409, "result_invalid", "Child result contains invalid values") from exc
    if canonical != raw:
        raise ApiError(409, "result_invalid", "Child result is not canonical JSON")
    return value


async def run_one(settings: Settings | WorkerSettings, *, poll_interval: float = 0.05) -> str | None:
    """Process at most one job. Intended for the separate worker process and local gates."""
    with _worker_lock(settings.data_dir):
        engine = make_engine(settings)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        try:
            await require_migration_head(engine)
            await _recover_interrupted(sessions)
            await reconcile_private_files(settings, sessions)
            worker_id = f"{os.getpid()}-{uuid.uuid4()}"
            job = await _claim(sessions, worker_id)
            if job is None:
                return None
            await _execute(settings, sessions, job, poll_interval)
            return job.id
        finally:
            await engine.dispose()


async def run_forever(settings: Settings | WorkerSettings, *, poll_interval: float = 0.5, physical=None) -> None:
    """Hold the singleton lock and audit once, then claim work without rescanning bytes."""
    if physical is not None:
        from app.physical_assembly import run_forever_participating
        return await run_forever_participating(settings, physical, poll_interval=poll_interval)
    with _worker_lock(settings.data_dir):
        engine = make_engine(settings)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        try:
            await require_migration_head(engine)
            await _recover_interrupted(sessions)
            await reconcile_private_files(settings, sessions)
            worker_id = f"{os.getpid()}-{uuid.uuid4()}"
            while True:
                job = await _claim(sessions, worker_id)
                if job is None:
                    await asyncio.sleep(poll_interval)
                else:
                    await _execute(settings, sessions, job, min(poll_interval, 0.1))
        finally:
            await engine.dispose()


def main() -> None:
    settings = WorkerSettings.from_env()
    from app.operator_runtime import configured_physical_assembly
    physical = configured_physical_assembly(settings)
    try:
        asyncio.run(run_forever(settings, physical=physical))
    finally:
        if physical is not None:
            physical.close()


if __name__ == "__main__":
    main()
