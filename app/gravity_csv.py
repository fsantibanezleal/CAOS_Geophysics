"""Shared bounded gravity CSV reader for local and authenticated ingestion."""
from __future__ import annotations

import csv
import io
import math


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
