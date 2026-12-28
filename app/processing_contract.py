"""Private, versioned gravity observation and processing-result contracts."""

from __future__ import annotations

import csv
import hashlib
import io
import math
import json
from pathlib import Path
from uuid import UUID

from app.config import Settings
from app.errors import ApiError
from app.models import ObservationDataset, ProcessingJob, RawAsset, SourceRecord


PARSER_VERSION = "gravity-station-csv/v1"
METHOD_ID = "gravity.station-outlier-flags/v1"
METHOD_MEMORY_BYTES = 256 * 1024 * 1024
METHOD_SCRATCH_BYTES = 8 * 1024 * 1024
METHOD_WALL_SECONDS = 30


def canonical_bytes(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dataset_key(owner_id: str, project_id: str, dataset_id: str) -> str:
    return f"derived/{owner_id}/{project_id}/datasets/{dataset_id}.json"


def result_key(owner_id: str, project_id: str, job_id: str) -> str:
    return f"derived/{owner_id}/{project_id}/results/{job_id}.json"


def checked_derived_path(settings: Settings, key: str) -> Path:
    parts = Path(key).parts
    if len(parts) != 5 or parts[0] != "derived" or parts[3] not in {"datasets", "results"}:
        raise RuntimeError("invalid derived storage key")
    try:
        UUID(parts[1]); UUID(parts[2]); UUID(parts[4].removesuffix(".json"))
    except ValueError as exc:
        raise RuntimeError("invalid derived storage identity") from exc
    if not parts[4].endswith(".json"):
        raise RuntimeError("invalid derived storage suffix")
    path = settings.data_dir.joinpath(*parts)
    if not path.resolve(strict=False).is_relative_to(settings.data_dir.resolve()):
        raise RuntimeError("derived storage escapes private root")
    for parent in (path, *path.parents):
        if parent == settings.data_dir:
            break
        if parent.is_symlink():
            raise RuntimeError("derived storage symlink requires recovery")
    return path


def verified_json(settings: Settings, key: str, expected_sha: str, expected_bytes: int) -> dict:
    path = checked_derived_path(settings, key)
    if not path.is_file() or path.stat().st_size != expected_bytes:
        raise ApiError(409, "derived_integrity_failed", "Processed derivative is missing or changed")
    raw = path.read_bytes()
    if sha256(raw) != expected_sha:
        raise ApiError(409, "derived_integrity_failed", "Processed derivative differs from its receipt")
    try:
        parsed = json.loads(raw)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ApiError(409, "derived_integrity_failed", "Processed derivative is not valid JSON") from exc
    if not isinstance(parsed, dict):
        raise ApiError(409, "derived_integrity_failed", "Processed derivative is not a JSON object")
    try:
        canonical = canonical_bytes(parsed)
    except (TypeError, ValueError) as exc:
        raise ApiError(409, "derived_integrity_failed", "Processed derivative contains invalid values") from exc
    if canonical != raw:
        raise ApiError(409, "derived_integrity_failed", "Processed derivative is not canonical JSON")
    return parsed


class GravityCsvError(ValueError):
    def __init__(self, status: int, code: str, message: str, fields: list[str]):
        super().__init__(message)
        self.status, self.code, self.fields = status, code, fields


def read_gravity_csv(raw: bytes, names: list[str], group_column: str | None, max_rows: int) -> dict:
    """Preserve source row order, station identities, coordinates and standard deviations."""
    def fail(status, code, message, fields):
        raise GravityCsvError(status, code, message, fields)

    def number(value, field):
        try:
            result = float(value)
        except (TypeError, ValueError):
            fail(422, "dataset_value_invalid", "Station table has a nonnumeric value", [field])
        if not math.isfinite(result):
            fail(422, "dataset_value_invalid", "Station table has a nonfinite value", [field])
        return result

    expected = [*names, group_column] if type(group_column) is str and group_column not in names else names
    stations, coordinates, values, sigma, groups, seen = [], [], [], [], [], set()
    station_set = set()
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="strict"), newline=""), strict=True)
        if reader.fieldnames is None or len(reader.fieldnames) != len(expected) or set(reader.fieldnames) != set(expected):
            fail(422, "dataset_columns_invalid", "CSV columns must exactly match the declared gravity station and optional group columns", ["physical.geometry"])
        for index, row in enumerate(reader, 1):
            if index > max_rows:
                fail(413, "dataset_row_limit", "Gravity dataset exceeds the station cap", [])
            if None in row or any(value is None for value in row.values()):
                fail(422, "dataset_columns_invalid", "CSV row has missing or extra columns", [f"rows.{index}"])
            station = row[names[0]].strip()
            if not station or station in station_set:
                fail(422, "dataset_station_invalid", "Station IDs must be nonblank and unique", [f"rows.{index}.station"])
            xyz = tuple(number(row[name], f"rows.{index}.{name}") for name in names[1:4])
            if xyz in seen:
                fail(422, "dataset_geometry_invalid", "Duplicate XYZ station coordinates", [f"rows.{index}.xyz"])
            value = number(row[names[4]], f"rows.{index}.{names[4]}")
            uncertainty = number(row[names[5]], f"rows.{index}.{names[5]}")
            if uncertainty <= 0:
                fail(422, "dataset_uncertainty_invalid", "Sigma must be positive in mGal", [f"rows.{index}.{names[5]}"])
            stations.append(station)
            station_set.add(station)
            coordinates.append(list(xyz))
            values.append(value)
            sigma.append(uncertainty)
            if group_column is not None:
                group = row[group_column].strip()
                if not group:
                    fail(422, "dataset_group_invalid", "Acquisition group IDs must be nonblank", [f"rows.{index}.{group_column}"])
                groups.append(group)
            seen.add(xyz)
    except (UnicodeError, csv.Error):
        fail(422, "dataset_csv_invalid", "Gravity station CSV cannot be parsed", ["asset_id"])
    if len(stations) < 4:
        fail(422, "dataset_row_limit", "At least four stations are required", ["asset_id"])
    return dict(station_ids=stations, xyz_m=coordinates, observed_mgal=values, sigma_mgal=sigma,
                partition_group_ids=groups if group_column is not None else [], raw_columns=expected)


def parse_gravity_dataset(
    raw: bytes, *, dataset_id: str, owner_id: str, project_id: str,
    asset: RawAsset, source: SourceRecord, settings: Settings,
) -> dict:
    if len(raw) > settings.max_dataset_bytes:
        raise ApiError(413, "dataset_too_large", "Gravity dataset exceeds the processing byte cap")
    if asset.detected_format != "gravity_csv":
        raise ApiError(422, "dataset_format_ineligible", "Only gravity station CSV has a processing adapter", ["asset_id"])
    if source.private_storage_permission != "attested":
        raise ApiError(422, "storage_permission_missing", "Private processing requires an explicit storage attestation", ["source.private_storage_permission"])
    physical = asset.physical_metadata
    geometry = physical.get("geometry", {})
    coordinate_reference = physical.get("coordinate_reference")
    coordinates_admissible = (coordinate_reference == "epsg" and type(physical.get("epsg")) is int
                              or coordinate_reference == "local" and isinstance(physical.get("local_crs"), str)
                              and bool(physical["local_crs"].strip()))
    if (not coordinates_admissible or physical.get("axis_order") != "xy"
            or physical.get("horizontal_unit") != "m" or physical.get("vertical_unit") != "m"
            or physical.get("measurement_unit") != "mGal" or not isinstance(geometry.get("sigma_column"), str)
            or not geometry["sigma_column"].strip()):
        raise ApiError(422, "dataset_physics_ineligible", "Gravity processing needs declared xy metres, vertical metres, mGal and a declared sigma column", ["physical"])
    names = [geometry.get(key) for key in (
        "station_id_column", "x_column", "y_column", "z_column", "value_column", "sigma_column",
    )]
    if any(not isinstance(name, str) or not name for name in names) or len(set(names)) != 6:
        raise ApiError(422, "dataset_geometry_invalid", "Six distinct station columns are required", ["physical.geometry"])
    ordinary = geometry.get("ordinary_l2")
    group_column = ordinary.get("partition_group_column") if type(ordinary) is dict else None
    if group_column is not None and (not isinstance(group_column, str) or not group_column or group_column in names):
        raise ApiError(422, "dataset_geometry_invalid", "Group column must be a nonblank name", ["physical.geometry"])
    try:
        table = read_gravity_csv(raw, names, group_column, settings.max_dataset_rows)
    except GravityCsvError as error:
        raise ApiError(error.status, error.code, str(error), error.fields) from error
    stations, coordinates = table["station_ids"], table["xyz_m"]
    return {
        "schema": "geophysics.observation-dataset/v1", "dataset_id": dataset_id, "version": 1,
        "owner_id": owner_id, "project_id": project_id, "raw_asset_id": asset.id,
        "parent_raw_sha256": asset.sha256, "parent_raw_bytes": asset.byte_count,
        "parser_version": PARSER_VERSION,
        "modality": "gravity_station", "dimensions": {"station": len(stations)},
        "axis_order": ["station"], "station_ids": stations, "xyz_m": coordinates,
        "partition_group_ids": table["partition_group_ids"],
        "raw_columns": table["raw_columns"],
        "observed_mgal": table["observed_mgal"], "sigma_mgal": table["sigma_mgal"], "uncertainty_kind": "per_station_standard_deviation",
        "mask": [False] * len(stations), "missing_reasons": [None] * len(stations),
        "physical_metadata": physical, "correction_history": [],
        "source": {"source_id": source.id, "provider": source.provider, "exact_url": source.exact_url,
                   "doi": source.doi, "citation": source.citation,
                   "retrieved_at": source.retrieved_at.isoformat() if source.retrieved_at else None,
                   "rights_decision": source.rights_decision, "rights_statement": source.rights_statement,
                   "attribution": source.attribution},
        "qc_verdict": "parsed_for_flag_qc_only", "rights_decision": source.rights_decision,
        "rights_statement": source.rights_statement, "attribution": source.attribution,
    }


def validate_dataset_identity(payload: dict, dataset: ObservationDataset) -> None:
    if dataset.modality == "magnetic_flightline":
        from app.magnetic_contract import validate_dataset_identity as validate_magnetic_dataset
        validate_magnetic_dataset(payload, dataset)
        return
    if dataset.modality in {"ert_profile", "traveltime_profile"}:
        from app.profile_contract import validate_profile_dataset
        validate_profile_dataset(payload, dataset)
        return
    if dataset.modality == "waveform_counts_response":
        from app.waveform_contract import validate_dataset
        validate_dataset(payload, dataset)
        return
    if dataset.modality == "edi_transfer_function":
        from app.mt_contract import validate_edi_dataset
        validate_edi_dataset(payload, dataset)
        return
    if (payload.get("schema") != "geophysics.observation-dataset/v1"
            or payload.get("dataset_id") != dataset.id or payload.get("version") != dataset.version
            or payload.get("owner_id") != str(dataset.owner_id)
            or payload.get("project_id") != dataset.project_id
            or payload.get("raw_asset_id") != dataset.raw_asset_id
            or payload.get("parent_raw_sha256") != dataset.raw_sha256
            or payload.get("parser_version") != dataset.parser_version
            or payload.get("modality") != dataset.modality
            or payload.get("dimensions") != {"station": dataset.row_count}
            or len(payload.get("observed_mgal", [])) != dataset.row_count
            or len(payload.get("sigma_mgal", [])) != dataset.row_count):
        raise ApiError(409, "derived_integrity_failed", "Dataset identity or shape differs from its receipt")


def validate_result_identity(payload: dict, job: ProcessingJob) -> None:
    if job.method_id == "magnetic.flightline-qc-grid/v1":
        request = job.request_json
        if (payload.get("schema") not in {
                    "magnetic-flightline-process-result-1",
                    "magnetic-flightline-process-result-2",
                }
                or payload.get("job_id") != job.id or payload.get("dataset_id") != job.dataset_id
                or payload.get("dataset_sha256") != job.dataset_sha256
                or payload.get("request_sha256") != job.request_sha256
                or payload.get("method_id") != job.method_id
                or payload.get("parameters") != request.get("parameters")
                or payload.get("raw_asset_id") != request.get("raw_asset_id")
                or payload.get("raw_sha256") != request.get("raw_sha256")
                or payload.get("source_id") != request.get("source_id")
                or payload.get("claims", {}).get("source_hash_recomputed_from_original_bytes") is not True):
            raise ApiError(409, "derived_integrity_failed", "M03 result identity differs from its job/source receipt")
        return
    from app.gravity_l2_contract import METHOD_ID as GRAVITY_L2_ID, validate_result as validate_gravity_l2_result
    from app.profile_contract import PROFILE_METHODS
    if job.method_id == GRAVITY_L2_ID:
        try:
            validate_gravity_l2_result(payload, job)
        except (TypeError, ValueError, KeyError) as exc:
            raise ApiError(409, "derived_integrity_failed", "M02 typed result differs from its scientific/job receipt") from exc
        return
    if job.method_id in PROFILE_METHODS:
        from app.profile_contract import validate_profile_result
        validate_profile_result(payload, job)
        return
    if job.method_id == "seismic.waveform-qc-classical/v1":
        from app.waveform_result import validate_result
        validate_result(payload, job)
        return
    if job.method_id.startswith("mt.edi-"):
        from app.mt_contract import validate_mt_result
        validate_mt_result(payload, job)
        return
    if (payload.get("schema") != "geophysics.processing-result/v1"
            or payload.get("job_id") != job.id or payload.get("dataset_id") != job.dataset_id
            or payload.get("dataset_sha256") != job.dataset_sha256
            or payload.get("method_id") != job.method_id
            or payload.get("request_sha256") != job.request_sha256
            or payload.get("parameters") != job.request_json["parameters"]
            or "predicted" in payload or "model" in payload or "residual" in payload):
        raise ApiError(409, "derived_integrity_failed", "Result identity differs from its job receipt")
