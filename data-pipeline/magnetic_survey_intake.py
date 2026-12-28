"""Build a closed M04 request from an explicitly described acquisition table."""
import csv
import hashlib
import io
import math
import re
import struct

from magnetic_survey_json import _Lexer, canonical, digest, parse_request

_DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z", re.ASCII)
_QUANTITIES = {
    "secondary_enu_nT": ("secondary_field_declared", ("E_nT", "N_nT", "U_nT")),
    "linear_tmi_nT": ("projection_of_secondary_declared", ("value_nT",)),
    "exact_total_anomaly_nT": ("total_norm_minus_declared_uniform_F", ("value_nT",)),
}


def _keys(value, names, label):
    if type(value) is not dict or set(value) != set(names.split()):
        raise ValueError(f"{label}: exact fields required")


def _number(token):
    if len(token) > 64 or not _DECIMAL.fullmatch(token):
        raise ValueError("table: finite decimal literals required")
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("table: nonfinite measurement")
    if value == 0. and any(c in "123456789" for c in token.lower().split("e")[0]):
        raise ValueError("table: measurement underflows binary64")
    return value


def _descriptor(dtype, shape, values):
    if not isinstance(values, (list, tuple)) and not hasattr(values, "__next__"):
        raise ValueError("descriptor: explicit numeric sequence required")
    values = list(values)
    if math.prod(shape) != len(values):
        raise ValueError("descriptor: shape does not match values")
    if dtype == "bool":
        if any(type(value) is not bool for value in values):
            raise ValueError("descriptor: Boolean values required")
    elif any(type(value) not in (int, float) or not math.isfinite(value) for value in values):
        raise ValueError("descriptor: finite numeric values required")
    fmt = {"float64": "<d", "bool": "<?"}[dtype]
    raw = b"".join(struct.pack(fmt, value) for value in values)
    return dict(dtype=dtype, shape=shape, data=values, sha256=hashlib.sha256(raw).hexdigest())


def assemble(metadata_raw: bytes, table_raw: bytes) -> tuple[bytes, bytes, bytes]:
    """Return request, normalized observations and a receipt binding the input bytes."""
    if len(metadata_raw) > 1_048_576 or len(table_raw) > 4_194_304:
        raise ValueError("intake: input exceeds bounded table or metadata size")
    meta = _Lexer(metadata_raw, max_bytes=1_048_576, defer=False).document()
    _keys(meta, "source frame inducing_field quantity timestamp_policy geometry_basis mesh partition prior noise policy", "metadata")
    _keys(meta["source"], "id kind provider_url rights scope citation", "source")
    _keys(meta["mesh"], "origin_m widths_x_m widths_y_m widths_z_m active", "mesh")
    _keys(meta["partition"], "block_width_m buffer_m", "partition")
    _keys(meta["prior"], "lower_si upper_si start_si reference_si chi_scale_si lengths_m reference_in_smooth spatial_weights basis", "prior")
    _keys(meta["noise"], "basis citation cross_partition_dependence", "noise")
    _keys(meta["policy"], "resource_profile optimizer_binding", "policy")
    quantity = meta["quantity"]
    if type(quantity) is not str or quantity not in _QUANTITIES:
        raise ValueError("quantity: unsupported magnetic observable")
    relation, components = _QUANTITIES[quantity]
    timestamp = meta["timestamp_policy"] == "recorded_utc"
    if meta["timestamp_policy"] not in ("recorded_utc", "unavailable_declared"):
        raise ValueError("timestamp_policy: explicit policy required")
    if b"\r" in table_raw or not table_raw.endswith(b"\n") or table_raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("table: UTF-8 without BOM, LF and final LF required")
    reader = csv.reader(io.StringIO(table_raw.decode("utf-8"), newline=""), strict=True)
    header = ["row_id", "group_id", "easting_m", "northing_m", "up_m", "qc_reason"]
    if timestamp:
        header.append("timestamp_utc")
    header.extend(components)
    header.extend("sd_" + name for name in components)
    if next(reader, None) != header:
        raise ValueError("table: header differs from declared quantity and timestamp policy")
    ids, groups, xyz, reasons, times, values, sd = [], [], [], [], [], [], []
    normalized = io.StringIO(newline="")
    writer = csv.writer(normalized, lineterminator="\n")
    writer.writerow(["row_id", *components])
    for row in reader:
        if len(ids) >= 2048 or len(row) != len(header):
            raise ValueError("table: row count or column count outside contract")
        record = dict(zip(header, row, strict=True))
        ids.append(record["row_id"])
        groups.append(record["group_id"])
        xyz.extend(_number(record[key]) for key in ("easting_m", "northing_m", "up_m"))
        reasons.append(record["qc_reason"])
        if timestamp:
            times.append(record["timestamp_utc"])
        values.extend(_number(record[key]) for key in components)
        sd.extend(_number(record["sd_" + key]) for key in components)
        writer.writerow([record["row_id"], *(record[key] for key in components)])
    n, c = len(ids), len(components)
    if not n:
        raise ValueError("table: at least one observation required")
    original = normalized.getvalue().encode("utf-8")
    original_sha = hashlib.sha256(original).hexdigest()
    obs = _descriptor("float64", [n, c], values)
    mesh = meta["mesh"]
    widths = [mesh[key] for key in ("widths_x_m", "widths_y_m", "widths_z_m")]
    if any(type(axis) is not list or not 1 <= len(axis) <= 64 for axis in widths):
        raise ValueError("mesh: explicit bounded axis widths required")
    full = math.prod(map(len, widths))
    active = mesh["active"]
    if full > 4096 or type(active) is not list or len(active) != full or any(type(v) is not bool for v in active):
        raise ValueError("mesh: explicit full-cell Boolean mask required")
    count = sum(active)
    mesh_doc = {"origin_m": _descriptor("float64", [3], mesh["origin_m"]),
                **{key: _descriptor("float64", [len(axis)], axis) for key, axis in zip(
                    ("widths_x_m", "widths_y_m", "widths_z_m"), widths, strict=True)},
                "active": _descriptor("bool", [full], active)}
    prior = dict(meta["prior"])
    for key in ("lower_si", "upper_si", "start_si", "reference_si"):
        value = prior[key]
        vals = value if type(value) is list else [value] * count
        prior[key] = _descriptor("float64", [count], vals)
    prior["lengths_m"] = _descriptor("float64", [3], prior["lengths_m"])
    params = {"kind": "identity"}
    frame = dict(meta["frame"])
    _keys(frame, "axes coordinate_unit vertical_positive crs vertical_datum origin transform_sha256", "frame")
    frame["origin"] = _descriptor("float64", [3], frame["origin"])
    request = dict(schema="magnetic-survey-inversion-1", intent="local_calibrate",
        source=dict(meta["source"], original_sha256=original_sha, original_bytes=len(original)),
        frame=frame, inducing_field=meta["inducing_field"],
        acquisition=dict(row_ids=ids, group_ids=groups, timestamp_policy=meta["timestamp_policy"],
                         timestamps=times if timestamp else None, geometry_basis=meta["geometry_basis"]),
        processing=dict(nodes=[dict(id="original", parents=[], operation="original", input_sha256=original_sha,
                                    output_sha256=obs["sha256"], parameters=params, parameters_sha256=digest(params),
                                    citation="Normalized observation CSV from the supplied acquisition table")],
                        final_node="original", quantity=quantity, background_relation=relation,
                        eligibility="explicit_induced_assumption"),
        geometry=dict(receivers_m=_descriptor("float64", [n, 3], xyz),
                      usable=_descriptor("bool", [n], (r == "accepted" for r in reasons)), qc_reason=reasons,
                      mesh=mesh_doc, partition=dict(meta["partition"], name="magnetic-geometry-seal-1", seed=104729,
                          block_width_m=_descriptor("float64", [2], meta["partition"]["block_width_m"]))),
        observations=dict(quantity=quantity, unit="nT", values=obs, values_sha256=obs["sha256"]),
        noise=dict(meta["noise"], kind="diagonal_sd", unit="nT", values=_descriptor("float64", [n, c], sd)),
        prior=prior, policy=dict(meta["policy"], name="magnetic-nested-l2-irls-1",
                               betas=[.0001, .001, .01, .1, 1., 10., 100., 1000.],
                               penalties=["l2", "sparse_smallness"]))
    raw = canonical(request)
    parse_request(raw)
    receipt = dict(schema="magnetic-survey-intake-1", inputs={"metadata_sha256": hashlib.sha256(metadata_raw).hexdigest(),
                   "table_sha256": hashlib.sha256(table_raw).hexdigest()},
                   outputs={"request_sha256": hashlib.sha256(raw).hexdigest(), "observations_sha256": original_sha},
                   field_source_verified=False, method_accepted=False)
    return raw, original, canonical(receipt)
