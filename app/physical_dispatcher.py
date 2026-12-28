"""Participating M01 admission and scientific dispatch. No host is enabled here.

An operator must explicitly supply a qualified supervisor. Its authority is
independent of the module registry and never comes from an HTTP request.
"""

from abc import ABC, abstractmethod
import asyncio
from dataclasses import dataclass
import time
from uuid import uuid4

from sqlalchemy import select, text

from app.errors import ApiError
from app.models import ProcessingJob, utcnow
from app.physical_async_sql import run_native_transaction
from app.physical_contract import CORRECTION, TRANSFORM, M, canonical, digest, require, sha

METHODS = (CORRECTION, TRANSFORM)


@dataclass(frozen=True)
class ScientificBinding:
    manifest: dict
    admission_receipt_sha256: str


@dataclass(frozen=True)
class ScientificExecution:
    request_sha256: str
    admission_receipt_sha256: str
    metrics: dict
    stdout: bytes
    stderr: bytes


class ScientificStopped(Exception):
    """Supervisor proved the bound child extinct without a publishable result."""
    def __init__(self, request_sha256, admission_receipt_sha256, error_code, *, task_cancelled=False):
        super().__init__(error_code)
        self.request_sha256 = request_sha256
        self.admission_receipt_sha256 = admission_receipt_sha256
        self.error_code = error_code
        self.task_cancelled = task_cancelled


class PhysicalScientificSupervisor(ABC):
    """Trusted host boundary, deliberately without a default implementation.

    authorize must verify the current host/release/runtime admission for the
    exact registered manifest and method. execute must enforce the request's
    limits, cancellation, bounded logs and private scratch, and return only
    after independently proving all descendants extinct and staging the
    child's original outputs. It must drain on exceptions and cancellation too.
    Neither a module hash nor a user assertion constitutes host admission.
    """
    local_only = False

    @abstractmethod
    def authorize(self, method_id, approved_manifests) -> ScientificBinding | None:
        raise NotImplementedError

    @abstractmethod
    async def execute(self, prepared, files, cancelled) -> ScientificExecution:
        raise NotImplementedError


def binding_for(physical, method):
    supervisor = getattr(physical, 'scientific_supervisor', None)
    if method not in METHODS or not isinstance(supervisor, PhysicalScientificSupervisor):
        return None
    approved = physical.participant.arguments()['approved_manifests']
    binding = supervisor.authorize(method, approved)
    if binding is None:
        return None
    require(type(binding) is ScientificBinding and
            approved.get(digest(binding.manifest)) == binding.manifest,
            'physical_dispatch_manifest')
    sha(binding.admission_receipt_sha256)
    require((method == CORRECTION and binding.manifest['transform_sha256'] is None
             and binding.manifest['adapter_sha256'] is not None) or
            (method == TRANSFORM and binding.manifest['transform_sha256'] is not None
             and binding.manifest['adapter_sha256'] is None), 'physical_dispatch_method')
    return binding


async def submit_physical_job(settings, session, physical, *, owner_id, project_id,
                              dataset_id, method_id, parameters):
    from app.physical_assembly import PhysicalAssembly
    from app.profile_archive_custody import archive_inventory
    from app.profile_archive_delete import archive_relations, excluded_read
    from sqlalchemy import func

    if not isinstance(physical, PhysicalAssembly) or session.info.get('physical_assembly') is not physical:
        raise ApiError(409, 'physical_admission_closed', 'Physical scientific runtime is not installed')
    physical.leases.require_held()
    binding = binding_for(physical, method_id)
    if binding is None:
        raise ApiError(409, 'physical_admission_closed', 'Physical scientific runtime is not admitted')
    if type(parameters) is not dict:
        raise ApiError(422, 'method_ineligible', 'Physical parameters must be an object')
    try:
        require(len(canonical(parameters)) <= 16*M, 'physical_request_size')
        active = (await session.execute(select(func.count()).select_from(ProcessingJob).where(
            ProcessingJob.owner_id == owner_id, ProcessingJob.state.in_(('queued', 'running'))))).scalar_one()
        if active:
            raise ApiError(409, 'active_job_limit', 'Only one active processing job per account is allowed')
        queued = (await session.execute(select(func.count()).select_from(ProcessingJob).where(
            ProcessingJob.state == 'queued'))).scalar_one()
        if queued >= settings.max_queued_jobs:
            raise ApiError(429, 'job_queue_full', 'Processing queue is full')
        registry = physical.participant.arguments()
        relations, receipts = await archive_relations(session)
        archives = await excluded_read(archive_inventory, physical.leases.files, relations, receipts,
            approved_installations=registry['approved_installations'])
        job_id, batch_id = str(uuid4()), str(uuid4())
        result = await run_native_transaction(session, 'reserve_physical_job_transaction',
            files=physical.leases.files, owner_id=owner_id, project_id=project_id,
            dataset_id=dataset_id, job_id=job_id, batch_id=batch_id, method_id=method_id,
            parameters=parameters, approved_manifest=binding.manifest,
            approved_manifests=registry['approved_manifests'],
            admission_receipt_sha256=binding.admission_receipt_sha256,
            quota_bytes=min(settings.account_quota_bytes, 1024*M),
            created_us=time.time_ns()//1000, created_at=utcnow().isoformat(sep=' '),
            profile_records=archives, approved_installations=registry['approved_installations'])
        await session.commit()
        physical.leases.require_held()
        return (await session.execute(select(ProcessingJob).where(
            ProcessingJob.id == result['job_id'], ProcessingJob.owner_id == owner_id))).scalar_one()
    except ValueError as error:
        await session.rollback()
        if str(error) == 'physical_account_quota':
            raise ApiError(507, 'account_quota_exceeded', 'Account private-byte quota exceeded') from error
        raise ApiError(422, 'physical_request_ineligible', 'Physical request or custody is ineligible') from error


async def dispatch_m01_once(settings, sessions, physical, worker_id):
    """Claim one admitted M01 job under the same guards as M11 and legacy work."""
    from app.worker import _cancel_requested
    from app.physical_job_stage import complete_physical_stage
    from app.profile_archive_delete import excluded_read

    physical.leases.require_held()
    physical.worker.require_processing_held()
    bindings = {method: binding_for(physical, method) for method in METHODS}
    admitted = tuple(method for method, binding in bindings.items() if binding is not None)
    if not admitted:
        return None
    async with sessions() as session:
        await session.execute(text('BEGIN IMMEDIATE'))
        row = (await session.execute(text(
            "SELECT j.id, b.batch_id FROM processing_jobs j "
            "JOIN physical_job_controls c ON c.job_id=j.id "
            "JOIN physical_custody_batches b ON b.origin_id=j.id AND b.origin_kind='job_stage' "
            "WHERE j.state='queued' AND j.method_id IN :methods "
            "ORDER BY j.created_at,j.id LIMIT 1"
        ).bindparams(__import__('sqlalchemy').bindparam('methods', expanding=True)), {'methods': admitted})).first()
        if row is None:
            await session.rollback()
            return None
        job = (await session.execute(select(ProcessingJob).where(ProcessingJob.id == row[0]))).scalar_one()
        binding = bindings[job.method_id]
        request = job.request_json
        require(type(request) is dict and request.get('module_manifest') == binding.manifest and
                request.get('admission_receipt_sha256') == binding.admission_receipt_sha256 and
                digest(request) == job.request_sha256, 'physical_dispatch_binding_changed')
        job.state, job.started_at, job.worker_id = 'running', utcnow(), worker_id
        owner, project, job_id, method = str(job.owner_id), job.project_id, job.id, job.method_id
        batch = row[1]
        await session.commit()

        async def native(operation, **kwargs):
            physical.leases.require_held()
            physical.worker.require_processing_held()
            try:
                await session.execute(text('BEGIN IMMEDIATE'))
                value = await run_native_transaction(session, operation, files=physical.leases.files, **kwargs)
                await session.commit()
                return value
            except BaseException:
                await session.rollback()
                raise

        safe_to_retire = True  # No scientific child has been launched yet.
        try:
            prepared = await native('prepare_physical_stage', owner_id=owner, project_id=project,
                                    job_id=job_id, batch_id=batch)
            safe_to_retire = False
            execution = await physical.scientific_supervisor.execute(
                prepared, physical.leases.files, lambda: _cancel_requested(sessions, job_id))
            require(type(execution) is ScientificExecution and
                    execution.request_sha256 == digest(prepared['request']) and
                    execution.admission_receipt_sha256 == binding.admission_receipt_sha256,
                    'physical_dispatch_execution_binding')
            safe_to_retire = True
            physical.leases.require_held()
            physical.worker.require_processing_held()
            metrics = execution.metrics
            await excluded_read(complete_physical_stage, physical.leases.files, prepared,
                version=prepared['proposed_version'], metrics=metrics,
                stdout=execution.stdout, stderr=execution.stderr)
            await native('seal_physical_job_transaction', owner_id=owner, project_id=project,
                         job_id=job_id, batch_id=batch, sealed_us=time.time_ns()//1000)
        except (Exception, asyncio.CancelledError) as error:
            code = 'physical_child_interrupted' if isinstance(error, asyncio.CancelledError) else 'physical_execution_failed'
            task_cancelled = isinstance(error, asyncio.CancelledError)
            if isinstance(error, ScientificStopped):
                require(error.request_sha256 == digest(prepared['request']) and
                        error.admission_receipt_sha256 == binding.admission_receipt_sha256 and
                        error.error_code in ('physical_cancelled', 'physical_child_interrupted',
                                             'physical_execution_failed', 'physical_wall_limit',
                                             'physical_cpu_limit', 'physical_memory_limit', 'physical_scratch_limit'),
                        'physical_dispatch_stop_binding')
                safe_to_retire = True
                code, task_cancelled = error.error_code, error.task_cancelled
            if not safe_to_retire:
                raise  # An unproven child or mismatched receipt retains the reservation.
            if code == 'physical_cancelled' and not await _cancel_requested(sessions, job_id):
                code = 'physical_child_interrupted'
            try:
                await native('retire_incomplete_physical_transaction', owner_id=owner, project_id=project,
                    job_id=job_id, batch_id=batch, error_code=code, finished_at=utcnow().isoformat(sep=' '),
                    finished_us=time.time_ns()//1000)
            except Exception as recovery_error:
                error.add_note('Physical custody retained: '+type(recovery_error).__name__)
                raise error from recovery_error
            if task_cancelled:
                raise asyncio.CancelledError() from error
            await session.refresh(job)
            return job
        if await _cancel_requested(sessions, job_id):
            terminal_metrics = {k: metrics[k] for k in ('wall_ms', 'cpu_ms', 'peak_rss_bytes')}
            terminal_metrics['scratch_bytes'] = metrics['scratch_peak_bytes']
            await native('retire_failed_job_transaction', owner_id=owner, project_id=project,
                job_id=job_id, state='cancelled', error_code='physical_cancelled',
                metrics=terminal_metrics, finished_at=utcnow().isoformat(sep=' '),
                finished_us=time.time_ns()//1000, installed_targets=[])
            return job
        intent = str(uuid4())
        await native('reserve_stage_publication_transaction', owner_id=owner, project_id=project,
                     job_id=job_id, intent_id=intent, created_us=time.time_ns()//1000)
        await native('install_stage_publication', owner_id=owner, project_id=project,
                     job_id=job_id, intent_id=intent)
        terminal_metrics = {k: metrics[k] for k in ('wall_ms', 'cpu_ms', 'peak_rss_bytes')}
        terminal_metrics['scratch_bytes'] = metrics['scratch_peak_bytes']
        operation = 'publish_correction_transaction' if method == CORRECTION else 'publish_transform_transaction'
        await native(operation, owner_id=owner, project_id=project, intent_id=intent,
            approved_manifests=physical.participant.arguments()['approved_manifests'],
            metrics=terminal_metrics, finished_at=utcnow().isoformat(sep=' '))
        await session.refresh(job)
        return job
