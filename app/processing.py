"""Authenticated typed datasets, eligibility, bounded processing jobs and results."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, StreamingResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.bundle import build_bundle
from app.config import Settings
from app.errors import ApiError
from app.magnetic_contract import (
    METHOD_ID as MAGNETIC_ID, PARSER_VERSION as MAGNETIC_PARSER_VERSION,
    SOURCE_LIMIT as MAGNETIC_SOURCE_LIMIT, MEMORY_BYTES as MAGNETIC_MEMORY,
    SCRATCH_BYTES as MAGNETIC_SCRATCH, WALL_SECONDS as MAGNETIC_WALL,
    MagneticDatasetOptions, MagneticParameters,
    create_dataset_envelope as create_magnetic_envelope,
)
from app.gravity_l2_contract import (
    METHOD_ID as GRAVITY_L2_ID, METHOD_MEMORY_BYTES as GRAVITY_L2_MEMORY,
    METHOD_SCRATCH_BYTES as GRAVITY_L2_SCRATCH, METHOD_WALL_SECONDS as GRAVITY_L2_WALL,
    GravityL2Parameters, eligible_upload, implementation_hashes,
)
from app.models import AccountUsage, ObservationDataset, ProcessingJob, User, utcnow
from app.mt_contract import (
    EDI_PARSER_VERSION, EDI_SOURCE_LIMIT, M05_ID, M06_ID, M05_MEMORY_BYTES,
    M06_MEMORY_BYTES, M05_SCRATCH_BYTES, M06_SCRATCH_BYTES,
    M05_WALL_SECONDS, M06_WALL_SECONDS, M05Parameters, M06Parameters,
    parse_edi_envelope,
)
from app.processing_contract import (
    METHOD_ID, METHOD_MEMORY_BYTES, METHOD_SCRATCH_BYTES, METHOD_WALL_SECONDS,
    PARSER_VERSION, canonical_bytes, checked_derived_path, dataset_key,
    parse_gravity_dataset, result_key, sha256, validate_dataset_identity,
    validate_result_identity, verified_json,
)
from app.processing_storage import account_derived_usage
from app.profile_contract import (
    PARSER_VERSION as PROFILE_PARSER_VERSION, PROFILE_FORMATS, PROFILE_METHODS,
    PROFILE_SOURCE_LIMIT, PROFILE_MEMORY_BYTES, PROFILE_SCRATCH_BYTES, PROFILE_WALL_SECONDS,
    ProfileParameters, parse_profile_envelope, profile_child_hash, profile_code_hashes,
)
from app.projects import _owned_asset, _owned_project, _verified_file
from app.views import stored_utc
from app.waveform_contract import (
    METHOD_ID as WAVEFORM_ID, MODALITY as WAVEFORM_MODALITY,
    WaveformParameters, SCRATCH as WAVEFORM_SCRATCH, MEMORY as WAVEFORM_MEMORY,
    WALL as WAVEFORM_WALL, context_available,
)


M04_LOCAL_RECIPE = {
    "schema": "m04-local-recipe/v1",
    "status": "candidate_only",
    "required_inputs": [
        "unchanged original observation bytes",
        "a complete closed M04 request with explicit coordinates, units, field, mesh, bounds, prior and noise",
    ],
    "path_contract": (
        "Set GEOPHYSICS_LOCAL_DATA_ROOT to an absolute writable directory outside this repository. "
        "Every input and output path in the commands must be replaced with an absolute path; "
        "all output paths must remain below that data root."
    ),
    "commands": [
        "python data-pipeline/run_magnetic_survey.py prepare --template /absolute/path/closed-request-template.json --original /absolute/path/original.csv --output /absolute/path/geophysics-data/candidate/request.json",
        "python data-pipeline/run_magnetic_survey.py validate --request /absolute/path/geophysics-data/candidate/request.json --original /absolute/path/original.csv --output /absolute/path/geophysics-data/candidate/geometry.json",
        "python data-pipeline/run_magnetic_survey.py calibrate --request /absolute/path/geophysics-data/candidate/request.json --original /absolute/path/original.csv --output-dir /absolute/path/geophysics-data/candidate/output",
        "python data-pipeline/run_magnetic_survey.py evaluate --request /absolute/path/geophysics-data/candidate/request.json --original /absolute/path/original.csv --matrix-dir /absolute/path/geophysics-data/candidate/output --freeze /absolute/path/geophysics-data/candidate/output/freeze.json",
        "python data-pipeline/run_magnetic_survey.py verify --request /absolute/path/geophysics-data/candidate/request.json --original /absolute/path/original.csv --matrix-dir /absolute/path/geophysics-data/candidate/output --freeze /absolute/path/geophysics-data/candidate/output/freeze.json",
    ],
    "acceptance": {
        "method_accepted": False,
        "field_validated": False,
        "online_admitted": False,
    },
}


def _m04_unavailable(source_eligible: bool) -> dict:
    return {
        "method_id": "M04",
        "eligible": False,
        "lane": "offline_only",
        "source_eligible": source_eligible,
        "reason": (
            "The M03 flight-line upload is not a complete M04 3-D survey request. "
            "M04 runs locally as a candidate workflow only; online inversion is closed."
        ),
        "reason_fields": ["dataset.m04_request", "method.online_lane", "method.acceptance"],
        "local_recipe": {
            **M04_LOCAL_RECIPE,
            "required_inputs": list(M04_LOCAL_RECIPE["required_inputs"]),
            "commands": list(M04_LOCAL_RECIPE["commands"]),
            "acceptance": dict(M04_LOCAL_RECIPE["acceptance"]),
        },
    }


class DatasetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset_id: uuid.UUID
    waveform_request: dict | None = None
    profile_metadata: dict | None = None
    magnetic_request: MagneticDatasetOptions | None = None


class JobParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    threshold: float = Field(ge=1, le=10, allow_inf_nan=False)


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: uuid.UUID
    method_id: str = Field(min_length=1, max_length=80)
    parameters: JobParameters | M05Parameters | M06Parameters | ProfileParameters | WaveformParameters | GravityL2Parameters | MagneticParameters | dict


def _date(value: datetime | None) -> str | None:
    return stored_utc(value).isoformat().replace("+00:00", "Z") if value else None


def _dataset_view(item: ObservationDataset) -> dict:
    return {
        "dataset_id": item.id, "project_id": item.project_id, "raw_asset_id": item.raw_asset_id,
        "version": item.version, "schema": "geophysics.observation-dataset/v1",
        "modality": item.modality, "row_count": item.row_count, "parser_version": item.parser_version,
        "raw_sha256": item.raw_sha256, "sha256": item.sha256, "created_at": _date(item.created_at),
        "qc_verdict": "structural_only_not_scientifically_admitted" if item.parser_version == 'gravity-stations-json/v1'
                      else "structural_index_not_physical_qc" if item.modality == WAVEFORM_MODALITY
                      else "awaiting_full_tensor_qc" if item.modality == "edi_transfer_function"
                      else "source_bound_not_numerically_processed" if item.modality == "magnetic_flightline"
                      else "parsed_not_numerically_inverted" if item.modality in {"ert_profile", "traveltime_profile"}
                      else "parsed_for_flag_qc_only",
    }


def _job_view(item: ProcessingJob) -> dict:
    return {
        "job_id": item.id, "project_id": item.project_id, "dataset_id": item.dataset_id,
        "dataset_sha256": item.dataset_sha256, "method_id": item.method_id,
        "request": item.request_json, "request_sha256": item.request_sha256,
        "preflight": item.preflight, "state": item.state, "cancel_requested": item.cancel_requested,
        "created_at": _date(item.created_at), "started_at": _date(item.started_at),
        "finished_at": _date(item.finished_at), "wall_ms": item.wall_ms,
        "peak_rss_bytes": item.peak_rss_bytes, "scratch_bytes": item.scratch_bytes,
        "result_sha256": item.result_sha256,
        "error": {"code": item.error_code, "message": item.error_message} if item.error_code else None,
        "result_url": f"/api/projects/{item.project_id}/jobs/{item.id}/result" if item.state == "succeeded" else None,
    }


async def _owned_dataset(session: AsyncSession, project_id: str, dataset_id: str, user: User) -> ObservationDataset:
    await _owned_project(session, project_id, user)
    row = (await session.execute(select(ObservationDataset).where(
        ObservationDataset.id == dataset_id, ObservationDataset.project_id == project_id,
        ObservationDataset.owner_id == user.id,
    ))).scalar_one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "Dataset not found")
    return row


async def _owned_job(session: AsyncSession, project_id: str, job_id: str, user: User) -> ProcessingJob:
    await _owned_project(session, project_id, user)
    row = (await session.execute(select(ProcessingJob).where(
        ProcessingJob.id == job_id, ProcessingJob.project_id == project_id,
        ProcessingJob.owner_id == user.id,
    ))).scalar_one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "Processing job not found")
    return row


def _dataset_payload(settings: Settings, dataset: ObservationDataset) -> dict:
    expected_key = dataset_key(str(dataset.owner_id), dataset.project_id, dataset.id)
    if dataset.storage_key != expected_key:
        raise ApiError(409, "derived_integrity_failed", "Dataset storage identity differs from its receipt")
    payload = verified_json(settings, expected_key, dataset.sha256, dataset.byte_count)
    validate_dataset_identity(payload, dataset)
    return payload


def _result_payload(settings: Settings, job: ProcessingJob) -> dict:
    if job.state != "succeeded" or not job.result_key or not job.result_sha256 or job.result_bytes is None:
        raise ApiError(409, "result_not_ready", "Processing result is not available")
    expected_key = result_key(str(job.owner_id), job.project_id, job.id)
    if job.result_key != expected_key:
        raise ApiError(409, "derived_integrity_failed", "Result storage identity differs from its receipt")
    payload = verified_json(settings, expected_key, job.result_sha256, job.result_bytes)
    validate_result_identity(payload, job)
    return payload


def _gravity_l2_reason_fields(reasons: list[str]) -> list[str]:
    """Translate M02 source-admission failures to the submitted fields they name."""
    fields: set[str] = set()
    for reason in reasons:
        if "ordinary_l2 processing" in reason:
            fields.add("physical_metadata.geometry.ordinary_l2")
        elif "Only the source-bound gravity station CSV parser" in reason:
            fields.update(("dataset.modality", "dataset.parser_version"))
        elif "Original asset identity" in reason:
            fields.update(("raw_asset.sha256", "dataset.parent_raw_sha256"))
        elif "Original gravity CSV or source-record hash" in reason:
            fields.update(("raw_asset.detected_format", "source.sha256"))
        elif "Private processing rights/storage permission" in reason:
            fields.update(("source.private_storage_permission", "source.rights_decision"))
        elif "Citation, attribution and rights statement" in reason:
            fields.update(("source.citation", "source.attribution", "source.rights_statement"))
        elif "local east/north/up coordinates" in reason:
            fields.update((f"physical_metadata.{key}" for key in (
                "coordinate_reference", "axis_order", "horizontal_unit", "vertical_unit",
                "vertical_positive", "measurement_unit", "component_frame")))
        elif "Explicit eligible gravity declaration required:" in reason:
            key = reason.rsplit(":", 1)[-1].strip()
            fields.add(f"physical_metadata.geometry.ordinary_l2.{key}")
        elif "Explicit non-unknown " in reason:
            key = reason.split("Explicit non-unknown ", 1)[1].split(" ", 1)[0]
            fields.add(f"physical_metadata.geometry.ordinary_l2.{key}")
        elif "acquisition group column" in reason:
            fields.update(("physical_metadata.geometry.ordinary_l2.partition_group_column", "raw_columns"))
        else:
            fields.add("physical_metadata.geometry.ordinary_l2")
    return sorted(fields)


async def _eligible_mt_qc(session: AsyncSession, settings: Settings, dataset: ObservationDataset,
                          qc_job_id: str | None = None) -> tuple[ProcessingJob, dict] | None:
    query = select(ProcessingJob).where(
        ProcessingJob.owner_id == dataset.owner_id, ProcessingJob.project_id == dataset.project_id,
        ProcessingJob.dataset_id == dataset.id, ProcessingJob.dataset_sha256 == dataset.sha256,
        ProcessingJob.method_id == M05_ID, ProcessingJob.state == "succeeded",
    )
    if qc_job_id is not None:
        query = query.where(ProcessingJob.id == qc_job_id)
    rows = (await session.execute(query.order_by(ProcessingJob.created_at.desc()))).scalars().all()
    for job in rows:
        result = _result_payload(settings, job)
        if (result.get("raw_sha256") == dataset.raw_sha256
                and result["screen"].get("one_d_inversion_eligible") is True):
            return job, result
    return None


def install_processing_routes(app, settings: Settings, current_user, get_session) -> None:
    router = APIRouter(prefix="/api/projects/{project_id}", tags=["processing"])
    gravity_inspection_lock = asyncio.Lock()

    @router.post("/datasets", status_code=201)
    async def create_dataset(
        project_id: str, request: DatasetCreate,
        user: User = Depends(current_user), session: AsyncSession = Depends(get_session),
    ):
        await _owned_project(session, project_id, user)
        await session.rollback()
        await session.execute(text("BEGIN IMMEDIATE"))
        await session.refresh(user)
        asset, source = await _owned_asset(session, project_id, str(request.asset_id), user)
        if asset.detected_format == 'gravity_stations_json':
            from app.physical_assembly import PhysicalAssembly
            from app.physical_root_route import create_physical_root
            physical = getattr(app.state, 'physical_assembly', None)
            if not isinstance(physical, PhysicalAssembly):
                raise ApiError(409, 'physical_admission_closed', 'Physical dataset assembly is not installed')
            if request.waveform_request is not None or request.profile_metadata is not None:
                raise ApiError(422, 'method_ineligible', 'Physical originals do not accept waveform or profile metadata')
            return _dataset_view(await create_physical_root(settings, session, physical,
                owner_id=str(user.id), project_id=project_id, raw_asset_id=asset.id))
        if asset.detected_format == "miniseed":
            from app.waveform_processing import create_waveform_dataset
            return _dataset_view(await create_waveform_dataset(settings, session, user, project_id,
                asset, source, request.waveform_request))
        # A raw upload receipt is not a parsed scientific dataset. Keep
        # companion and not-yet-adapted formats out of the gravity CSV parser;
        # otherwise callers get a misleading parse failure (or, worse, a
        # dataset created under the wrong modality).
        dataset_adapters = {
            "gravity_csv", "gravity_stations_json", "magnetic_csv", "edi",
            *PROFILE_FORMATS,
        }
        if asset.detected_format not in dataset_adapters:
            if asset.detected_format == "stationxml":
                message = ("StationXML is instrument metadata, not an observation dataset. "
                           "Select the matching owned MiniSEED asset to create a waveform dataset.")
            else:
                message = (f"No scientific dataset adapter is currently available for "
                           f"{asset.detected_format}. The original remains stored and downloadable; "
                           "no dataset or processing result was created.")
            raise ApiError(422, "dataset_adapter_unavailable", message,
                           ["asset.detected_format", "dataset.adapter"])
        if request.waveform_request is not None:
            raise ApiError(422, "method_ineligible", "Waveform request is only valid for MiniSEED")
        is_magnetic = asset.detected_format == "magnetic_csv"
        if request.magnetic_request is not None and not is_magnetic:
            raise ApiError(422, "method_ineligible", "M03 processing declarations are only valid for magnetic CSV")
        if is_magnetic and (request.profile_metadata is not None or request.magnetic_request is None):
            raise ApiError(422, "magnetic_metadata_required", "M03 requires explicit mapping, processing state, quantity and height reference")
        is_edi = asset.detected_format == "edi"
        is_profile = asset.detected_format in PROFILE_FORMATS
        if asset.byte_count > (MAGNETIC_SOURCE_LIMIT if is_magnetic else PROFILE_SOURCE_LIMIT if is_profile else EDI_SOURCE_LIMIT if is_edi else settings.max_dataset_bytes):
            raise ApiError(413, "dataset_too_large", "M03 CSV exceeds its 50 MiB processing bound" if is_magnetic
                           else "EDI exceeds the processing byte cap" if is_edi
                           else "Gravity dataset exceeds the processing byte cap")
        parser_version = MAGNETIC_PARSER_VERSION if is_magnetic else PROFILE_PARSER_VERSION if is_profile else EDI_PARSER_VERSION if is_edi else PARSER_VERSION
        existing = (await session.execute(select(ObservationDataset).where(
            ObservationDataset.raw_asset_id == asset.id, ObservationDataset.parser_version == parser_version,
        ))).scalar_one_or_none()
        if existing is not None:
            raise ApiError(409, "dataset_exists", "This raw asset already has an immutable processed dataset")
        raw_path = await asyncio.to_thread(_verified_file, settings, asset)
        raw = b"" if is_magnetic else await asyncio.to_thread(raw_path.read_bytes)
        dataset_id = str(uuid.uuid4())
        if is_magnetic:
            payload = await asyncio.to_thread(create_magnetic_envelope, raw_path=raw_path,
                dataset_id=dataset_id, owner_id=str(user.id), project_id=project_id,
                asset=asset, source=source, options=request.magnetic_request)
        elif is_profile:
            payload = parse_profile_envelope(raw, metadata=request.profile_metadata,
                dataset_id=dataset_id, owner_id=str(user.id), project_id=project_id, asset=asset, source=source)
            if payload["dimensions"]["measurement"] > settings.max_dataset_rows:
                raise ApiError(413, "dataset_too_large", "Profile row count exceeds the admitted online envelope")
        elif is_edi:
            payload = parse_edi_envelope(raw, dataset_id=dataset_id, owner_id=str(user.id),
                                         project_id=project_id, asset=asset, source=source)
        else:
            payload = parse_gravity_dataset(
                raw, dataset_id=dataset_id, owner_id=str(user.id), project_id=project_id,
                asset=asset, source=source, settings=settings,
            )
        encoded = canonical_bytes(payload)
        raw_usage = (await session.execute(select(AccountUsage.raw_bytes).where(
            AccountUsage.user_id == user.id,
        ))).scalar_one_or_none() or 0
        if raw_usage + await account_derived_usage(session, user.id) + len(encoded) > settings.account_quota_bytes:
            raise ApiError(507, "account_quota_exceeded", "Account private-byte quota exceeded")
        key = dataset_key(str(user.id), project_id, dataset_id)
        target = checked_derived_path(settings, key)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() or target.is_symlink():
            raise ApiError(409, "derived_state_unresolved", "Dataset storage target already exists")
        created = False
        commit_attempted = False
        try:
            with target.open("xb") as output:
                output.write(encoded)
                output.flush()
                os.fsync(output.fileno())
            created = True
            item = ObservationDataset(
                id=dataset_id, project_id=project_id, owner_id=user.id, raw_asset_id=asset.id,
                version=1, parser_version=parser_version,
                modality=payload["modality"],
                row_count=payload["dimensions"]["measurement"] if is_profile or is_magnetic else payload["dimensions"]["frequency"] if is_edi else len(payload["station_ids"]),
                raw_sha256=asset.sha256,
                sha256=sha256(encoded), byte_count=len(encoded), storage_key=key, created_at=utcnow(),
            )
            session.add(item)
            commit_attempted = True
            await session.commit()
            return _dataset_view(item)
        except Exception:
            await session.rollback()
            if created and not commit_attempted:
                target.unlink(missing_ok=True)
            raise

    @router.get("/datasets")
    async def list_datasets(
        project_id: str, user: User = Depends(current_user), session: AsyncSession = Depends(get_session),
    ):
        await _owned_project(session, project_id, user)
        rows = (await session.execute(select(ObservationDataset).where(
            ObservationDataset.project_id == project_id, ObservationDataset.owner_id == user.id,
        ).order_by(ObservationDataset.created_at))).scalars().all()
        return {"datasets": [_dataset_view(row) for row in rows]}

    @router.get("/datasets/{dataset_id}")
    async def get_dataset(
        project_id: str, dataset_id: str, user: User = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ):
        dataset = await _owned_dataset(session, project_id, dataset_id, user)
        if dataset.parser_version == 'gravity-stations-json/v1':
            from app.physical_read import owned_dataset_payload
            value = await owned_dataset_payload(session, getattr(app.state, 'physical_assembly', None), dataset)
            return JSONResponse(value, headers={'Cache-Control': 'no-store'})
        return JSONResponse(_dataset_payload(settings, dataset), headers={"Cache-Control": "no-store"})

    @router.get("/datasets/{dataset_id}/lineage")
    async def get_physical_lineage(
        project_id: str, dataset_id: str, user: User = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ):
        dataset = await _owned_dataset(session, project_id, dataset_id, user)
        if dataset.parser_version != 'gravity-stations-json/v1':
            raise ApiError(409, 'lineage_unavailable', 'Physical lineage requires a physical dataset')
        from app.physical_catalog import catalog_response, owned_catalog
        value = await owned_catalog(session, getattr(app.state, 'physical_assembly', None),
            operation='lineage_transaction', owner_id=str(user.id), project_id=project_id, dataset_id=dataset_id)
        return catalog_response(value)

    @router.get("/datasets/{dataset_id}/methods")
    async def methods(
        project_id: str, dataset_id: str, user: User = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ):
        dataset = await _owned_dataset(session, project_id, dataset_id, user)
        if dataset.parser_version == 'gravity-stations-json/v1':
            from app.physical_read import owned_dataset_payload
            from app.physical_persistence import CORRECTION, TRANSFORM
            physical = getattr(app.state, 'physical_assembly', None)
            value = await owned_dataset_payload(session, physical, dataset)
            from app.physical_dispatcher import binding_for
            methods, unavailable = [], []
            for method in (CORRECTION, TRANSFORM):
                binding = binding_for(physical, method)
                eligible_parent = (value['kind'] == 'root' or
                    value['payload_schema'] == 'gravity-station-adapter-result-1') if method == CORRECTION else (
                    value['kind'] == 'derived' and value['payload_schema'] == 'gravity-station-adapter-result-1')
                if binding is not None and eligible_parent:
                    methods.append(dict(method_id=method, eligible=True, lane='physical_scientific',
                        scope='Source-bound physical processing; submitted parameters require admission'))
                else:
                    unavailable.append(dict(method_id=method, eligible=False,
                        lane='native_context_pending' if binding is None else 'parent_ineligible',
                        reason='Physical scientific runtime is not admitted' if binding is None else
                               'An eligible physical parent is required',
                        reason_fields=['physical_metadata', 'worker.native_runtime'] if binding is None else ['dataset.kind']))
            return dict(dataset_id=dataset.id, methods=methods, unavailable=unavailable)
        data = _dataset_payload(settings, dataset)
        if dataset.modality == "magnetic_flightline":
            asset, source = await _owned_asset(session, project_id, dataset.raw_asset_id, user)
            source_matches = (
                asset.detected_format == "magnetic_csv" and source.declared_format == "magnetic_csv"
                and asset.sha256 == dataset.raw_sha256
                and data.get("parent_raw_sha256") == asset.sha256
                and data.get("physical_metadata") == asset.physical_metadata
                and data.get("source", {}).get("source_id") == source.id
                and data.get("source", {}).get("citation") == source.citation
                and data.get("source", {}).get("rights_decision") == source.rights_decision
                and data.get("source", {}).get("rights_statement") == source.rights_statement
                and source.private_storage_permission == "attested"
                and source.rights_decision != "forbidden"
            )
            source_reason_fields = []
            if asset.detected_format != "magnetic_csv" or source.declared_format != "magnetic_csv":
                source_reason_fields.extend(("raw_asset.detected_format", "source.declared_format"))
            if asset.sha256 != dataset.raw_sha256 or data.get("parent_raw_sha256") != asset.sha256:
                source_reason_fields.extend(("raw_asset.sha256", "dataset.parent_raw_sha256"))
            if data.get("physical_metadata") != asset.physical_metadata:
                source_reason_fields.extend(("dataset.physical_metadata", "raw_asset.physical_metadata"))
            if data.get("source", {}).get("source_id") != source.id or data.get("source", {}).get("citation") != source.citation:
                source_reason_fields.extend(("source.source_id", "source.citation"))
            if data.get("source", {}).get("rights_decision") != source.rights_decision or data.get("source", {}).get("rights_statement") != source.rights_statement:
                source_reason_fields.extend(("source.rights_decision", "source.rights_statement"))
            if source.private_storage_permission != "attested":
                source_reason_fields.append("source.private_storage_permission")
            if source.rights_decision == "forbidden":
                source_reason_fields.append("source.rights_decision")
            if not source_matches or not settings.magnetic_online_enabled:
                m03_unavailable = {
                    "method_id": MAGNETIC_ID,
                    "eligible": False,
                    "lane": "ineligible_source" if not source_matches else "pending_host_admission",
                    "source_eligible": source_matches,
                    "reason": (
                        "The source-bound M03 dataset is ready; online execution remains closed until its worker and actual ML VPS resource admission are validated"
                        if source_matches else
                        "The original hash, citation, rights or private-storage attestation changed after dataset admission"
                    ),
                    "reason_fields": (
                        sorted(set(source_reason_fields))
                        if not source_matches else ["host.magnetic_online_admission"]
                    ),
                }
                return {"dataset_id": dataset.id, "methods": [],
                        "unavailable": [m03_unavailable, _m04_unavailable(source_matches)]}
            return {"dataset_id": dataset.id, "methods": [{
                "method_id": MAGNETIC_ID, "eligible": True, "lane": "online_cpu",
                "scope": "Source-byte-verified flight-line/height/crossover QC, blocked-line interpolation holdout and supported-only grid",
            }], "unavailable": [_m04_unavailable(source_matches)]}
        if dataset.modality in {"ert_profile", "traveltime_profile"}:
            method = data["method_id"]
            if not settings.profile_online_enabled:
                return {"dataset_id": dataset.id, "methods": [], "unavailable": [{
                    "method_id": method, "eligible": False, "lane": "pending_host_admission",
                    "reason": "Use the complete local profile pipeline and result importer; actual host admission is not yet recorded",
                    "reason_fields": ["host.profile_online_admission"]}]}
            return {"dataset_id": dataset.id, "methods": [{"method_id": method, "eligible": True,
                    "lane": "online_processing", "scope": "Original profile inverse with independent physical and holdout gates"}],
                    "unavailable": []}
        if dataset.modality == WAVEFORM_MODALITY:
            available = context_available(settings)
            method = {"method_id": WAVEFORM_ID, "eligible": available,
                "lane": "online_processing" if available else "native_context_pending",
                **({"scope": "Conditional native response/QC/filter/PSD and unlabelled onset candidates"}
                   if available else {"reason": "Selected native context must be validated by the worker before execution",
                                     "reason_fields": ["waveform_context.native_runtime"]})}
            return {"dataset_id": dataset.id, "methods": [method] if available else [],
                    "unavailable": [] if available else [method]}
        if dataset.modality == "edi_transfer_function":
            if not settings.mt_online_enabled:
                return {"dataset_id": dataset.id, "methods": [], "unavailable": [
                    {"method_id": method, "eligible": False, "lane": "pending_host_admission",
                     "reason": "Actual ML VPS numerical and resource admission is not recorded",
                     "reason_fields": ["settings.mt_online_enabled", "host.actual_ml_vps_admission"]}
                    for method in (M05_ID, M06_ID)]}
            qualified = await _eligible_mt_qc(session, settings, dataset)
            return {
                "dataset_id": dataset.id,
                "methods": [{"method_id": M05_ID, "eligible": True, "lane": "online_processing",
                             "scope": "Full original EDI tensor QC; no inverse"}]
                + ([{"method_id": M06_ID, "eligible": True, "lane": "online_processing",
                     "qc_job_id": qualified[0].id, "scope": "conditional fixed-thickness 1D TRF"}]
                   if qualified and 12 <= dataset.row_count <= 64 else []),
                "unavailable": [] if qualified and 12 <= dataset.row_count <= 64 else [{
                    "method_id": M06_ID, "eligible": False, "lane": "ineligible",
                    "reason": "A passing M05 full-tensor screen and 12..64 frequencies are required",
                    "reason_fields": (["methods[M05].eligible"] if not qualified else [])
                        + (["dataset.row_count"] if not 12 <= dataset.row_count <= 64 else [])}],
            }
        methods = [{"method_id": METHOD_ID, "eligible": True, "lane": "online_processing",
                    "scope": "flag-only QC; no correction or inversion"}]
        modality_methods = {
            "M01": {"gravity_station", "magnetic_flightline"}, "M02": {"gravity_station"},
            "M03": {"magnetic_flightline"}, "M04": {"magnetic_flightline"},
            "M05": {"edi_transfer_function"}, "M06": {"edi_transfer_function"},
            "M07": {"ert_profile"}, "M08": {WAVEFORM_MODALITY},
            "M09": {"traveltime_profile"}, "M10": {WAVEFORM_MODALITY},
            "M11": {"joint_survey"}, "M12": {"traveltime_profile"}, "M13": {WAVEFORM_MODALITY},
        }
        unavailable = []
        for number in range(1, 14):
            method = f"M{number:02d}"
            if method == "M02" and dataset.modality == "gravity_station":
                continue
            compatible = dataset.modality in modality_methods[method]
            unavailable.append({"method_id": method, "eligible": False,
                "lane": "offline_only" if compatible else "incompatible_input",
                "reason": ("This method has no admitted online user-data adapter for the selected dataset"
                           if compatible else "This method's input modality does not match the selected dataset"),
                "reason_fields": (["method.input_contract", "method.online_lane"] if compatible
                                  else ["dataset.modality"])})
        if dataset.modality == "gravity_station":
            asset, source = await _owned_asset(session, project_id, dataset.raw_asset_id, user)
            source_eligible, reasons = eligible_upload(data, asset, source)
            unavailable = [entry for entry in unavailable if entry["method_id"] != "M02"]
            if not source_eligible:
                unavailable.append({"method_id": GRAVITY_L2_ID, "eligible": False, "lane": "ineligible",
                                   "source_eligible": False, "reason": "M02 source admission failed: " + "; ".join(reasons),
                                   "reason_fields": _gravity_l2_reason_fields(reasons), "reasons": reasons})
            elif not settings.gravity_l2_online_enabled:
                unavailable.append({"method_id": GRAVITY_L2_ID, "eligible": False,
                                   "lane": "pending_host_admission", "source_eligible": True,
                                   "reason": "M02 ordinary-L2 has no measured ML VPS admission receipt",
                                   "reason_fields": ["host.gravity_l2_online_admission"]})
            else:
                methods.append({"method_id": GRAVITY_L2_ID, "eligible": True, "lane": "online_cpu",
                                "scope": "Source-bound ordinary weighted L2; fixed-geometry conditional result; full M02/field acceptance remains false"})
        return {"dataset_id": dataset.id, "methods": methods, "unavailable": unavailable}

    @router.post("/jobs", status_code=202)
    async def submit_job(
        project_id: str, request: JobCreate,
        user: User = Depends(current_user), session: AsyncSession = Depends(get_session),
    ):
        await _owned_project(session, project_id, user)
        await session.rollback()
        await session.execute(text("BEGIN IMMEDIATE"))
        await session.refresh(user)
        dataset = await _owned_dataset(session, project_id, str(request.dataset_id), user)
        from app.physical_contract import CORRECTION, TRANSFORM
        if request.method_id in (CORRECTION, TRANSFORM):
            from app.physical_dispatcher import submit_physical_job
            if dataset.parser_version != 'gravity-stations-json/v1':
                raise ApiError(422, 'method_ineligible', 'Physical method requires a physical gravity dataset')
            item = await submit_physical_job(settings, session, getattr(app.state, 'physical_assembly', None),
                owner_id=str(user.id), project_id=project_id, dataset_id=dataset.id,
                method_id=request.method_id, parameters=request.parameters)
            return _job_view(item)
        payload = _dataset_payload(settings, dataset)
        mt = dataset.modality == "edi_transfer_function"
        magnetic = dataset.modality == "magnetic_flightline"
        profile = dataset.modality in {"ert_profile", "traveltime_profile"}
        waveform = dataset.modality == WAVEFORM_MODALITY
        gravity_l2 = dataset.modality == "gravity_station" and request.method_id == GRAVITY_L2_ID
        if magnetic:
            if request.method_id != MAGNETIC_ID or not isinstance(request.parameters, MagneticParameters):
                raise ApiError(422, "method_ineligible", "M03 method or interpolation settings do not match this magnetic dataset")
            if not settings.magnetic_online_enabled:
                raise ApiError(409, "host_admission_pending", "M03 online jobs require measured ML VPS numerical/resource admission")
            asset, source = await _owned_asset(session, project_id, dataset.raw_asset_id, user)
            source_matches = (
                asset.detected_format == "magnetic_csv" and source.declared_format == "magnetic_csv"
                and asset.sha256 == dataset.raw_sha256 == payload.get("parent_raw_sha256")
                and payload.get("physical_metadata") == asset.physical_metadata
                and payload.get("source", {}).get("source_id") == source.id
                and payload.get("source", {}).get("citation") == source.citation
                and payload.get("source", {}).get("rights_decision") == source.rights_decision
                and payload.get("source", {}).get("rights_statement") == source.rights_statement
                and source.private_storage_permission == "attested"
                and source.rights_decision != "forbidden")
            if not source_matches:
                raise ApiError(409, "source_integrity_failed", "M03 dataset/source lineage changed after admission")
            await asyncio.to_thread(_verified_file, settings, asset)
            method_memory, method_scratch, method_wall = MAGNETIC_MEMORY, MAGNETIC_SCRATCH, MAGNETIC_WALL
            estimated_memory = 512 * 1024 * 1024 + 4096 * dataset.row_count
            estimated_scratch = asset.byte_count + 128 * 250_000 + 1024 * 1024
            qc_screen_sha = None
        elif profile:
            if not settings.profile_online_enabled:
                raise ApiError(409, "host_admission_pending", "Profile online jobs require actual ML VPS admission")
            if request.method_id != payload["method_id"] or request.method_id not in PROFILE_METHODS:
                raise ApiError(422, "method_ineligible", "Method does not match this original profile")
            try:
                # The union may retain an empty JSON object as a dict. Normalize
                # it here before the shared request serialization below.
                request.parameters = ProfileParameters.model_validate(request.parameters)
            except ValueError:
                raise ApiError(422, "method_ineligible", "Profile solver settings must match the validated frozen contract")
            asset, _source = await _owned_asset(session, project_id, dataset.raw_asset_id, user)
            await asyncio.to_thread(_verified_file, settings, asset)
            method_memory, method_scratch, method_wall = PROFILE_MEMORY_BYTES, PROFILE_SCRATCH_BYTES, PROFILE_WALL_SECONDS
            estimated_memory = 256 * 1024 * 1024 + 64 * dataset.byte_count
            estimated_scratch = PROFILE_SOURCE_LIMIT + 8 * dataset.byte_count
            qc_screen_sha = None
        elif waveform:
            if not context_available(settings):
                raise ApiError(409, "waveform_context_unavailable", "Waveform execution requires its selected native context")
            if request.method_id != WAVEFORM_ID or not isinstance(request.parameters, WaveformParameters):
                raise ApiError(422,"method_ineligible","Method or parameters are not eligible for waveform data")
            if request.parameters.scientific_request_sha256 != payload["scientific_request_sha256"]:
                raise ApiError(409,"request_changed","Waveform request differs from the immutable dataset")
            from app.waveform_processing import validate_source_rows
            await validate_source_rows(session,settings,dataset,payload)
            method_memory,method_scratch,method_wall=WAVEFORM_MEMORY,WAVEFORM_SCRATCH,WAVEFORM_WALL
            estimated_memory,estimated_scratch=method_memory,method_scratch
            qc_screen_sha=None
        elif mt:
            if not settings.mt_online_enabled:
                raise ApiError(409, "host_admission_pending", "MT online jobs require an actual ML VPS admission receipt")
            asset, _source = await _owned_asset(session, project_id, dataset.raw_asset_id, user)
            await asyncio.to_thread(_verified_file, settings, asset)
            if request.method_id == M05_ID and isinstance(request.parameters, M05Parameters):
                method_memory, method_scratch, method_wall = M05_MEMORY_BYTES, M05_SCRATCH_BYTES, M05_WALL_SECONDS
                estimated_memory = 256 * 1024 * 1024 + 64 * payload["parent_raw_bytes"]
                estimated_scratch = payload["parent_raw_bytes"] + 2 * 1024 * 1024
                qc_screen_sha = None
            elif request.method_id == M06_ID and isinstance(request.parameters, M06Parameters):
                if not 12 <= dataset.row_count <= 64:
                    raise ApiError(422, "method_ineligible", "M06 needs 12..64 original frequencies")
                eligible = await _eligible_mt_qc(session, settings, dataset, str(request.parameters.qc_job_id))
                if eligible is None:
                    raise ApiError(422, "method_ineligible", "A passing M05 screen for this exact dataset is required")
                method_memory, method_scratch, method_wall = M06_MEMORY_BYTES, M06_SCRATCH_BYTES, M06_WALL_SECONDS
                estimated_memory = 384 * 1024 * 1024 + 2 * 1024 * 1024 * request.parameters.bootstrap_samples
                estimated_scratch = (payload["parent_raw_bytes"] + 8 * 1024 * 1024
                                     + 128 * 1024 * request.parameters.bootstrap_samples)
                qc_screen_sha = sha256(canonical_bytes(eligible[1]["screen"]))
            else:
                raise ApiError(422, "method_ineligible", "Method or parameters are not eligible for this EDI")
        elif gravity_l2:
            if not settings.gravity_l2_online_enabled:
                raise ApiError(409, "host_admission_pending", "M02 ordinary-L2 jobs require an actual ML VPS admission receipt")
            if not isinstance(request.parameters, GravityL2Parameters):
                raise ApiError(422, "method_ineligible", "M02 ordinary-L2 parameters do not match the typed contract")
            asset, source = await _owned_asset(session, project_id, dataset.raw_asset_id, user)
            source_eligible, reasons = eligible_upload(payload, asset, source)
            if not source_eligible:
                raise ApiError(422, "dataset_physics_ineligible", "Uploaded gravity observations do not satisfy M02 source admission", reasons)
            await asyncio.to_thread(_verified_file, settings, asset)
            try:
                from app.gravity_l2_compute import native_memory_preflight
                estimated_memory = native_memory_preflight(
                    dataset.row_count, dataset.row_count,
                    sum(request.parameters.mesh.active), False,
                )["maximum"]
            except (ImportError, ValueError, RuntimeError) as exc:
                raise ApiError(413, "job_resource_ineligible", "M02 native memory preflight rejected this mesh or runtime") from exc
            method_memory, method_scratch, method_wall = GRAVITY_L2_MEMORY, GRAVITY_L2_SCRATCH, GRAVITY_L2_WALL
            estimated_scratch = asset.byte_count + 16 * 1024 * 1024
            qc_screen_sha = None
        elif dataset.modality == "gravity_station" and request.method_id == METHOD_ID and isinstance(request.parameters, JobParameters):
            method_memory, method_scratch, method_wall = METHOD_MEMORY_BYTES, METHOD_SCRATCH_BYTES, METHOD_WALL_SECONDS
            estimated_memory = 64 * 1024 * 1024 + 20 * dataset.byte_count
            estimated_scratch = 4 * dataset.byte_count
            qc_screen_sha = None
        else:
            raise ApiError(422, "method_ineligible", "Method is not eligible for this dataset")
        active = (await session.execute(select(func.count()).select_from(ProcessingJob).where(
            ProcessingJob.owner_id == user.id, ProcessingJob.state.in_(["queued", "running"]),
        ))).scalar_one()
        if active:
            raise ApiError(409, "active_job_limit", "Only one active processing job per account is allowed")
        queued = (await session.execute(select(func.count()).select_from(ProcessingJob).where(
            ProcessingJob.state == "queued",
        ))).scalar_one()
        if queued >= settings.max_queued_jobs:
            raise ApiError(429, "job_queue_full", "Processing queue is full")
        memory = min(settings.worker_memory_bytes, method_memory)
        scratch = min(settings.worker_scratch_bytes, method_scratch)
        wall = min(settings.worker_wall_seconds, method_wall)
        if estimated_memory > memory or estimated_scratch > scratch:
            raise ApiError(413, "job_resource_ineligible", "Dataset exceeds this method's resource limits")
        raw_usage = (await session.execute(select(AccountUsage.raw_bytes).where(
            AccountUsage.user_id == user.id,
        ))).scalar_one_or_none() or 0
        if raw_usage + await account_derived_usage(session, user.id) + method_scratch > settings.account_quota_bytes:
            raise ApiError(507, "account_quota_exceeded", "Account private-byte quota exceeded")
        job_id = str(uuid.uuid4())
        parameters = request.parameters.model_dump(mode="json", by_alias=True)
        immutable = {
            "schema": "geophysics.processing-request/v1", "job_id": job_id,
            "project_id": project_id, "dataset_id": dataset.id, "dataset_sha256": dataset.sha256,
            "method_id": request.method_id, "parameters": parameters,
        }
        if mt or profile or gravity_l2 or magnetic:
            immutable.update(raw_asset_id=dataset.raw_asset_id, raw_sha256=dataset.raw_sha256)
            if magnetic:
                immutable.update(raw_bytes=asset.byte_count, source_id=source.id)
            if profile:
                immutable.update(profile_child_sha256=profile_child_hash(),
                                 profile_code_hashes=profile_code_hashes(request.method_id))
            if qc_screen_sha is not None:
                immutable["qc_screen_sha256"] = qc_screen_sha
        if gravity_l2:
            immutable.update(raw_bytes=asset.byte_count, source_id=source.id,
                             implementation_sha256=implementation_hashes())
        if waveform:
            from app.waveform_contract import implementation_sha256
            immutable.update(waveform_sources=payload["sources"], scientific_request=payload["request"],
                             scientific_request_sha256=payload["scientific_request_sha256"],
                             implementation_sha256=implementation_sha256())
        preflight = {"estimated_memory_bytes": estimated_memory, "memory_limit_bytes": memory,
                     "scratch_limit_bytes": scratch, "wall_limit_seconds": wall}
        if mt or profile or gravity_l2 or magnetic:
            preflight["estimated_scratch_bytes"] = estimated_scratch
        if waveform:
            preflight.update(estimated_scratch_bytes=estimated_scratch,
                memory_kind="platform_committed_or_cgroup_charge_not_rss", cpu_budget_ns=60000000000,
                cpu_stop_ns=57000000000)
        item = ProcessingJob(
            id=job_id, project_id=project_id, owner_id=user.id,
            dataset_id=dataset.id, dataset_sha256=dataset.sha256, method_id=request.method_id,
            request_json=immutable, request_sha256=sha256(canonical_bytes(immutable)),
            preflight=preflight,
            state="queued", cancel_requested=False, created_at=utcnow(),
        )
        session.add(item)
        await session.commit()
        return _job_view(item)

    @router.get("/jobs")
    async def list_jobs(
        project_id: str, user: User = Depends(current_user), session: AsyncSession = Depends(get_session),
    ):
        await _owned_project(session, project_id, user)
        rows = (await session.execute(select(ProcessingJob).where(
            ProcessingJob.project_id == project_id, ProcessingJob.owner_id == user.id,
        ).order_by(ProcessingJob.created_at))).scalars().all()
        return {"jobs": [_job_view(row) for row in rows]}

    @router.get("/jobs/{job_id}")
    async def get_job(
        project_id: str, job_id: str, user: User = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ):
        return _job_view(await _owned_job(session, project_id, job_id, user))

    @router.post("/jobs/{job_id}/cancel")
    async def cancel_job(
        project_id: str, job_id: str, user: User = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ):
        await _owned_project(session, project_id, user)
        await session.rollback()
        await session.execute(text("BEGIN IMMEDIATE"))
        await session.refresh(user)
        item = await _owned_job(session, project_id, job_id, user)
        from app.physical_persistence import CORRECTION, TRANSFORM
        if item.method_id in (CORRECTION, TRANSFORM) and item.state == 'queued':
            from app.physical_assembly import PhysicalAssembly
            from app.physical_async_sql import run_native_transaction
            import time
            physical = getattr(app.state, 'physical_assembly', None)
            if not isinstance(physical, PhysicalAssembly) or session.info.get('physical_assembly') is not physical:
                raise ApiError(409, 'physical_admission_closed', 'Physical cancellation requires the installed custody assembly')
            physical.leases.require_held()
            finished = utcnow()
            try:
                await run_native_transaction(session, 'cancel_queued_physical_transaction', files=physical.leases.files,
                    owner_id=str(user.id), project_id=project_id, job_id=job_id,
                    finished_at=finished.isoformat(), finished_us=time.time_ns()//1000)
            except (ValueError, OSError) as error:
                raise ApiError(409, 'physical_cancel_unavailable', 'Physical custody could not be verified; reservation retained') from error
            await session.commit()
            await session.refresh(item)
            return _job_view(item)
        if item.state == "queued":
            item.state = "cancelled"
            item.cancel_requested = True
            item.error_code = "user_cancelled"
            item.error_message = "Owner cancelled before execution"
            item.finished_at = utcnow()
        elif item.state == "running":
            item.cancel_requested = True
        else:
            raise ApiError(409, "job_terminal", "A terminal job cannot be cancelled")
        await session.commit()
        return _job_view(item)

    @router.get("/jobs/{job_id}/result")
    async def get_result(
        project_id: str, job_id: str, user: User = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ):
        job = await _owned_job(session, project_id, job_id, user)
        from app.physical_persistence import CORRECTION, TRANSFORM
        if job.method_id in (CORRECTION, TRANSFORM):
            if job.state != 'succeeded':
                raise ApiError(409, 'result_not_ready', 'Processing result is not available')
            from app.physical_result_read import owned_physical_result
            body = await owned_physical_result(session, getattr(app.state, 'physical_assembly', None), job)
            return Response(body, media_type='application/json', headers={'Cache-Control':'no-store'})
        payload = _result_payload(settings, job)
        # Canonical lexical bytes preserve the stored digest and Python float
        # tokens for independently checked profile producer content.
        return Response(canonical_bytes(payload), media_type="application/json", headers={"Cache-Control": "no-store"})

    @router.get("/jobs/{job_id}/inspection")
    async def inspect_gravity_result(
        project_id: str, job_id: str, fit_index: int, frame_index: int,
        user: User = Depends(current_user), session: AsyncSession = Depends(get_session),
    ):
        """Replay and project one actual M02 calibration fit/frame in a child."""
        job = await _owned_job(session, project_id, job_id, user)
        if job.method_id != GRAVITY_L2_ID:
            raise ApiError(422, "inspection_method_unsupported", "Native fit/frame inspection is available for M02 results")
        if job.state != "succeeded":
            raise ApiError(409, "result_not_ready", "Only a successful stored M02 result can be inspected")
        if type(fit_index) is not int or not 0 <= fit_index <= 24 or type(frame_index) is not int or frame_index < -1:
            raise ApiError(422, "inspection_index_invalid", "Fit/frame indices are outside the native inspection contract")
        python = getattr(settings, "gravity_l2_python", None)
        if python is None or not python.is_absolute() or not python.is_file():
            raise ApiError(503, "gravity_runtime_unavailable", "Pinned M02 replay runtime is unavailable")
        if not job.preflight or not job.preflight.get("memory_limit_bytes") or not job.preflight.get("scratch_limit_bytes"):
            raise ApiError(409, "job_receipt_invalid", "Stored M02 resource receipt is incomplete")
        scratch_limit = min(int(job.preflight["scratch_limit_bytes"]), int(settings.worker_scratch_bytes))
        if job.result_bytes is not None and job.result_bytes > scratch_limit:
            raise ApiError(413, "inspection_input_too_large", "Stored result exceeds the replay scratch limit")
        dataset = await _owned_dataset(session, project_id, job.dataset_id, user)
        dataset_payload = _dataset_payload(settings, dataset)
        result_payload = _result_payload(settings, job)
        input_bytes = await asyncio.to_thread(canonical_bytes, {"result": result_payload, "dataset": dataset_payload})
        if len(input_bytes) > scratch_limit:
            raise ApiError(413, "inspection_input_too_large", "Stored result and dataset exceed the replay scratch limit")
        staging_root = settings.data_dir / ".gravity-inspection-staging"
        if staging_root.is_symlink():
            raise ApiError(409, "inspection_staging_unresolved", "Private inspection staging requires operator review")
        staging_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not staging_root.is_dir():
            raise ApiError(409, "inspection_staging_unresolved", "Private inspection staging is unavailable")
        repo_root = str(Path(__file__).resolve().parents[1])
        environment = {
            "PATH": os.environ.get("PATH", ""), "PYTHONPATH": repo_root,
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8",
            "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1", "BLIS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
        }
        if os.name == "nt":
            for name in ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "PROGRAMDATA", "ALLUSERSPROFILE"):
                if name in os.environ:
                    environment[name] = os.environ[name]
        timeout = min(int(settings.worker_wall_seconds), GRAVITY_L2_WALL)
        memory_limit = min(int(job.preflight["memory_limit_bytes"]), GRAVITY_L2_MEMORY)
        if gravity_inspection_lock.locked():
            raise ApiError(429, "inspection_busy", "Another private M02 replay is using the inspection resource slot")
        await gravity_inspection_lock.acquire()
        try:
            with tempfile.TemporaryDirectory(prefix="m02-view-", dir=staging_root) as temp_name:
                stage = Path(temp_name)
                child_environment = dict(environment)
                child_environment.update({"TMP": str(stage), "TEMP": str(stage), "TMPDIR": str(stage),
                                         "HOME": str(stage), "USERPROFILE": str(stage)})
                input_path, output_path = stage / "inspection.json", stage / "view.json"
                await asyncio.to_thread(input_path.write_bytes, input_bytes)
                command = [str(python), "-m", "app.gravity_l2_inspection", "--input", str(input_path),
                           "--output", str(output_path), "--fit", str(fit_index), "--frame", str(frame_index),
                           "--memory-limit", str(memory_limit), "--scratch-limit", str(scratch_limit)]
                process = await asyncio.create_subprocess_exec(
                    *command, cwd=repo_root, env=child_environment,
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
                )
                try:
                    _stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
                except asyncio.TimeoutError as exc:
                    process.kill()
                    await process.wait()
                    raise ApiError(504, "inspection_timeout", "Native M02 replay exceeded its wall-time limit") from exc
                if process.returncode != 0:
                    detail = (stderr or b"").decode("utf-8", "replace")[:300]
                    raise ApiError(409, "inspection_replay_failed", detail or "Native M02 replay rejected the stored result")
                packet_bytes = await asyncio.to_thread(output_path.read_bytes)
                if len(packet_bytes) > 4 * 1024**2:
                    raise ApiError(409, "inspection_packet_invalid", "Native M02 view exceeded its packet limit")
                packet = json.loads(packet_bytes)
                if (packet.get("schema") != "geophysics.gravity-survey-view/v1"
                        or packet.get("calibration_sha256") != result_payload["gravity_l2"]["calibration_native_sha256"]):
                    raise ApiError(409, "inspection_packet_invalid", "Native M02 view does not bind to the stored calibration")
                return Response(packet_bytes, media_type="application/json", headers={"Cache-Control": "no-store"})
        except ApiError:
            raise
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            raise ApiError(503, "inspection_unavailable", "Private native M02 inspection could not be completed") from exc
        finally:
            gravity_inspection_lock.release()

    @router.get("/jobs/{job_id}/export/lineage")
    async def export_physical_lineage(
        project_id: str, job_id: str, user: User = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ):
        job = await _owned_job(session, project_id, job_id, user)
        from app.physical_contract import CORRECTION, TRANSFORM
        if job.method_id not in (CORRECTION, TRANSFORM):
            raise ApiError(409, 'lineage_unavailable', 'Lineage export requires a physical child result')
        if job.state != 'succeeded':
            raise ApiError(409, 'result_not_ready', 'Processing result is not available')
        from app.physical_result_read import owned_physical_result
        from app.physical_lineage_bundle import lineage_zip
        members = await owned_physical_result(session, getattr(app.state, 'physical_assembly', None), job, lineage=True)
        try:
            body = lineage_zip(members)
        except ValueError as error:
            raise ApiError(409, 'derived_integrity_failed', 'Physical lineage export could not be verified') from error
        return Response(body, media_type='application/zip', headers={
            'Cache-Control':'no-store', 'Content-Disposition':f'attachment; filename="physical-lineage-{job_id}.zip"'})

    @router.get("/jobs/{job_id}/export")
    async def export_result(
        project_id: str, job_id: str, user: User = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ):
        job = await _owned_job(session, project_id, job_id, user)
        from app.physical_persistence import CORRECTION, TRANSFORM
        if job.method_id in (CORRECTION, TRANSFORM):
            if job.state != 'succeeded':
                raise ApiError(409, 'result_not_ready', 'Processing result is not available')
            from app.physical_result_read import owned_physical_result, physical_bundle_response
            members = await owned_physical_result(session, getattr(app.state, 'physical_assembly', None), job, bundle=True)
            return physical_bundle_response(members, job_id)
        dataset = await _owned_dataset(session, project_id, job.dataset_id, user)
        data = _dataset_payload(settings, dataset)
        result = _result_payload(settings, job)
        if job.method_id == WAVEFORM_ID:
            from app.waveform_result import result_directory, zip_response
            directory=await result_directory(session,settings,job,result)
            return await asyncio.to_thread(zip_response,settings,directory,result)
        try:
            bundle = build_bundle(data, result, dataset.sha256, job.result_sha256)
        except ValueError as exc:
            raise ApiError(409, "derived_integrity_failed", "Processing bundle contract is invalid") from exc
        response = StreamingResponse(iter([bundle]), media_type="application/zip")
        response.headers["Content-Disposition"] = f'attachment; filename="processing-{job.id}.zip"'
        response.headers["Cache-Control"] = "no-store"
        return response

    @router.get('/jobs/{job_id}/artifacts/{name}')
    async def waveform_member(project_id: str,job_id: str,name: str,user: User=Depends(current_user),
                              session: AsyncSession=Depends(get_session)):
        job=await _owned_job(session,project_id,job_id,user)
        if job.method_id!=WAVEFORM_ID:
            raise ApiError(404,'not_found','Waveform member not found')
        payload=_result_payload(settings,job)
        row=next((item for item in payload['members'] if item['name']==name),None)
        if row is None:
            raise ApiError(404,'not_found','Waveform member not found')
        from app.waveform_result import result_directory, member_response
        directory=await result_directory(session,settings,job,payload)
        return member_response(directory,name,row)

    app.include_router(router)
