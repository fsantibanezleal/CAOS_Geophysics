"""Geometry export, bounded NPY members, and locally persisted result bundles.

The reader checks request identity and internal result consistency, including
partition metrics, but does not re-execute the solver or establish scientific
acceptance. Generation writes are exclusive and read back; crash durability
beyond the tested local filesystem behavior remains unaccepted.
"""

import hashlib
import io
import json
import math
import os
import re
import stat
import sys
import uuid
from pathlib import Path
from magnetic_survey_json import (
    InputError, SurveyHandle, _Lexer, _Schema, canonical, digest, fail, keys, parse_request,
)
from magnetic_survey import plan_geometry

MAX_EXPORT_BYTES = 16777216
MAX_ARRAY_MEMBER_BYTES = 128 * 1024 * 1024
MAX_ARRAY_HEADER_BYTES = 65536
MAX_ARRAY_ELEMENTS = MAX_ARRAY_MEMBER_BYTES // 8
MAX_BUNDLE_BYTES = 128 * 1024 * 1024
MAX_LOCAL_VIEW_BYTES = 64 * 1024 * 1024
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_BUNDLE_MEMBERS = 64
_MEMBER_NAME = re.compile(r"[A-Za-z0-9_.-]{1,96}\.npy\Z", re.ASCII)
_ID = re.compile(r"[A-Za-z0-9_.-]{1,96}\Z", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
_ARRAY_UNITS = {"nT", "nT^2", "SI", "m", "1", "index", "bool"}
_HISTORY_PHASES = ("l2", "irls_surrogate", "irls_fixed")
_HISTORY_STATUSES = ("iterating", "converged", "failed")
_HISTORY_BETAS = (0.0001, 0.001, 0.01, 0.1, 1.0, 10.0, 100.0, 1000.0)
_HISTORY_INDEX_MEMBER = "history-index.npy"
_HISTORY_NUMERIC_MEMBER = "history-numeric.npy"
_HISTORY_HASH_MEMBER = "history-model-hash-words.npy"
_EMPTY_RESULT_MEMBERS = {f"result-fold-{fold}-buffered.npy" for fold in range(3)}


def _array_member_metadata(member, *, history_empty=False, empty_allowed=False):
    """Validate the bounded public member descriptor without NumPy imports."""
    keys(member, "name dtype shape unit bytes sha256", "$/member")
    name = member["name"]
    if (type(name) is not str or not _MEMBER_NAME.fullmatch(name)
            or ".." in name or "/" in name or "\\" in name):
        fail("type", "$/member/name", "Flat bounded NPY member name required")
    dtype = member["dtype"]
    if type(dtype) is not str or dtype not in {"float64", "int64", "bool"}:
        fail("type", "$/member/dtype", "Unsupported NPY member dtype")
    shape = member["shape"]
    if type(shape) is not list or not 1 <= len(shape) <= 3:
        fail("count", "$/member/shape", "One to three dimensions required")
    elements = 1
    for dimension in shape:
        minimum = 0 if history_empty or empty_allowed else 1
        if type(dimension) is not int or dimension < minimum or dimension > MAX_ARRAY_ELEMENTS:
            fail("count", "$/member/shape", "Array dimension outside member capacity")
        if dimension == 0:
            elements = 0
            continue
        if elements == 0:
            continue
        if elements > MAX_ARRAY_ELEMENTS // dimension:
            fail("resource", "$/member/shape", "Array element product exceeds member capacity")
        elements *= dimension
    unit = member["unit"]
    if type(unit) is not str or unit not in _ARRAY_UNITS:
        fail("enum", "$/member/unit", "Unsupported typed NPY unit")
    expected_dtype = "bool" if unit == "bool" else "int64" if unit == "index" else "float64"
    if dtype != expected_dtype:
        fail("type", "$/member/dtype", "Member dtype conflicts with its declared unit")
    size = member["bytes"]
    if type(size) is not int or not 1 <= size <= MAX_ARRAY_MEMBER_BYTES:
        fail("resource", "$/member/bytes", "NPY member byte count exceeds capacity")
    digest = member["sha256"]
    if type(digest) is not str or not _SHA256.fullmatch(digest):
        fail("hash", "$/member/sha256", "Lowercase SHA-256 required")
    return dtype, tuple(shape), elements, size, digest


def encode_array_member(array, *, name, unit, _history_empty=False, _empty_allowed=False):
    """Encode one bounded float64/int64/bool array as an uncompressed NPY member.

    This primitive does not validate or publish a magnetic Result bundle.
    """
    import numpy as np

    if type(array) is not np.ndarray:
        fail("type", "$/array", "Built-in NumPy array required")
    shape = array.shape
    minimum = 0 if _history_empty or _empty_allowed else 1
    if (array.ndim < 1 or array.ndim > 3
            or any(type(d) is not int or d < minimum for d in shape)):
        fail("count", "$/array/shape", "One to three dimensions required")
    elements = 1
    for dimension in shape:
        if dimension == 0:
            elements = 0
            continue
        if elements == 0:
            continue
        if elements > MAX_ARRAY_ELEMENTS // dimension:
            fail("resource", "$/array/shape", "Array element product exceeds member capacity")
        elements *= dimension
    dtype = array.dtype
    if dtype == np.dtype(np.float64):
        dtype_name = "float64"
        if not np.isfinite(array).all():
            fail("type", "$/array", "Nonfinite numeric member is forbidden")
    elif dtype == np.dtype(np.int64):
        dtype_name = "int64"
    elif dtype == np.dtype(np.bool_):
        dtype_name = "bool"
    else:
        fail("type", "$/array/dtype", "Only float64, int64, and bool members are supported")
    # Reuse metadata validation for name, unit and dtype binding before copying.
    descriptor = {"name": name, "dtype": dtype_name, "shape": list(shape), "unit": unit,
                  "bytes": 1, "sha256": "0"*64}
    _array_member_metadata(descriptor, history_empty=_history_empty, empty_allowed=_empty_allowed)
    if elements * dtype.itemsize > MAX_ARRAY_MEMBER_BYTES:
        fail("resource", "$/array", "Array payload exceeds 128 MiB")
    contiguous = np.ascontiguousarray(array)
    stream = io.BytesIO()
    np.lib.format.write_array(stream, contiguous, version=(2, 0), allow_pickle=False)
    raw = stream.getvalue()
    if len(raw) > MAX_ARRAY_MEMBER_BYTES:
        fail("resource", "$/array", "NPY header and payload exceed 128 MiB")
    descriptor["bytes"] = len(raw)
    descriptor["sha256"] = hashlib.sha256(raw).hexdigest()
    return descriptor, raw


def decode_array_member(member, raw, *, _history_empty=False, _empty_allowed=False):
    """Validate an exact NPY file and return an owned array without pickle."""
    dtype_name, shape, elements, expected_bytes, expected_hash = _array_member_metadata(
        member, history_empty=_history_empty, empty_allowed=_empty_allowed)
    if type(raw) is not bytes:
        fail("type", "$/member/data", "Immutable byte string required")
    if len(raw) != expected_bytes:
        fail("count", "$/member/data", "NPY member byte count mismatch")
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        fail("hash", "$/member/data", "NPY member hash mismatch")

    import numpy as np
    stream = io.BytesIO(raw)
    try:
        version = np.lib.format.read_magic(stream)
        if version not in {(1, 0), (2, 0), (3, 0)}:
            fail("encoding", "$/member/data", "Unsupported NPY format version")
        header_shape, fortran_order, disk_dtype = np.lib.format._read_array_header(
            stream, version, max_header_size=MAX_ARRAY_HEADER_BYTES)
    except InputError:
        raise
    except (EOFError, OSError, ValueError, TypeError, OverflowError):
        fail("encoding", "$/member/data", "Malformed or oversized NPY header")
    if fortran_order or tuple(header_shape) != shape:
        fail("count", "$/member/data", "NPY order or shape differs from descriptor")
    expected_kind_size = {"float64": ("f", 8), "int64": ("i", 8), "bool": ("b", 1)}[dtype_name]
    if disk_dtype.hasobject or (disk_dtype.kind, disk_dtype.itemsize) != expected_kind_size:
        fail("type", "$/member/data", "NPY header dtype differs from descriptor")
    data_offset = stream.tell()
    if data_offset + elements*disk_dtype.itemsize != len(raw):
        fail("count", "$/member/data", "NPY payload has a wrong length or trailing bytes")
    try:
        result = np.frombuffer(raw, dtype=disk_dtype, count=elements, offset=data_offset).reshape(shape).astype(
            np.dtype(dtype_name), copy=True, order="C")
    except (ValueError, TypeError, OverflowError):
        fail("encoding", "$/member/data", "NPY numeric payload cannot be decoded")
    if dtype_name == "float64" and not np.isfinite(result).all():
        fail("type", "$/member/data", "Nonfinite numeric member is forbidden")
    return result


def _history_validate(history, candidates):
    if type(history) is not list or len(history) > 4096:
        fail("count", "$/result/history", "History must contain zero to 4096 records")
    if type(candidates) is not list or len(candidates) != 16:
        fail("count", "$/result/candidates", "History requires the frozen 16-candidate order")
    candidate_ids = []
    for index, candidate in enumerate(candidates):
        if type(candidate) is not dict or type(candidate.get("id")) is not str or not _ID.fullmatch(candidate["id"]):
            fail("type", "$/result/candidates", "Candidate IDs are required for history references")
        keys(candidate, "id beta penalty folds status score", "$/result/candidates")
        beta = candidate["beta"]
        if (type(beta) not in (int, float) or beta != _HISTORY_BETAS[index//2]
                or candidate["penalty"] != ("l2" if index % 2 == 0 else "sparse_smallness")):
            fail("type", "$/result/candidates", "Candidate order must be frozen beta-major with L2 first")
        candidate_ids.append(candidate["id"])
    if len(set(candidate_ids)) != 16:
        fail("type", "$/result/candidates", "Candidate IDs must be unique")
    candidate_index = {value: index for index, value in enumerate(candidate_ids)}
    normalized = []
    for row_index, record in enumerate(history):
        path = f"$/result/history/{row_index}"
        keys(record, "candidate fold phase outer_iteration inner_iteration beta epsilon_q phi_d phi_regularizer objective kkt_inf model_sha256 status", path)
        candidate = record["candidate"]
        if type(candidate) is not str or candidate not in candidate_index:
            fail("type", path + "/candidate", "Unknown candidate ID")
        fold = record["fold"]
        if type(fold) is not int or fold not in (-1, 0, 1, 2):
            fail("count", path + "/fold", "Fold must be -1 or one of 0, 1, 2")
        phase = record["phase"]
        if type(phase) is not str or phase not in _HISTORY_PHASES:
            fail("enum", path + "/phase", "Unknown history phase")
        status = record["status"]
        if type(status) is not str or status not in _HISTORY_STATUSES:
            fail("enum", path + "/status", "Unknown history status")
        counters = (record["outer_iteration"], record["inner_iteration"])
        if any(type(value) is not int or value < 0 or value > 2**63-1 for value in counters):
            fail("count", path, "History iteration counters must be nonnegative int64")
        numeric = []
        for name in ("beta", "epsilon_q", "phi_d", "phi_regularizer", "objective", "kkt_inf"):
            value = record[name]
            try:
                finite = type(value) in (int, float) and math.isfinite(float(value))
            except (OverflowError, ValueError):
                finite = False
            if not finite or value < 0:
                fail("type", path + "/" + name, "History metric must be finite and nonnegative")
            numeric.append(float(value))
        if numeric[0] <= 0:
            fail("type", path + "/beta", "Beta must be positive")
        if numeric[0] != candidates[candidate_index[candidate]]["beta"]:
            fail("type", path + "/beta", "History beta differs from its frozen candidate")
        if (phase == "l2") != (numeric[1] == 0):
            fail("type", path + "/epsilon_q", "Only the L2 phase uses zero epsilon_q")
        model_hash = record["model_sha256"]
        if type(model_hash) is not str or not _SHA256.fullmatch(model_hash):
            fail("hash", path + "/model_sha256", "Lowercase model SHA-256 required")
        normalized.append((candidate_index[candidate], fold, _HISTORY_PHASES.index(phase),
                          counters[0], counters[1], _HISTORY_STATUSES.index(status),
                          numeric, model_hash))
    return normalized, candidate_ids


def encode_history_table(history, candidates):
    """Encode the contract's lossless three-array history representation."""
    import numpy as np

    normalized, _ = _history_validate(history, candidates)
    count = len(normalized)
    index = np.empty((count, 6), dtype=np.int64)
    numeric = np.empty((count, 6), dtype=np.float64)
    hash_words = np.empty((count, 4), dtype=np.int64)
    for row, values in enumerate(normalized):
        candidate, fold, phase, outer, inner, status, metrics, model_hash = values
        index[row] = (candidate, fold, phase, outer, inner, status)
        numeric[row] = metrics
        raw_hash = bytes.fromhex(model_hash)
        hash_words[row] = [int.from_bytes(raw_hash[offset:offset+8], "little", signed=True)
                           for offset in range(0, 32, 8)]
    members = []
    payloads = {}
    for array, name, unit in (
            (index, _HISTORY_INDEX_MEMBER, "index"),
            (numeric, _HISTORY_NUMERIC_MEMBER, "1"),
            (hash_words, _HISTORY_HASH_MEMBER, "index")):
        descriptor, payload = encode_array_member(array, name=name, unit=unit, _history_empty=True)
        members.append(descriptor)
        payloads[name] = payload
    return members, payloads


def decode_history_table(members, payloads, candidates):
    """Restore history records in the original order with exact ID/hash values."""
    import numpy as np

    if type(members) is not list or len(members) != 3 or type(payloads) is not dict:
        fail("count", "$/members", "History requires exactly three typed members")
    by_name = {}
    for member in members:
        if type(member) is not dict or member.get("name") in by_name:
            fail("type", "$/members", "Duplicate or malformed history member")
        by_name[member["name"]] = member
    expected = {
        _HISTORY_INDEX_MEMBER: ("int64", "index", (6,)),
        _HISTORY_NUMERIC_MEMBER: ("float64", "1", (6,)),
        _HISTORY_HASH_MEMBER: ("int64", "index", (4,)),
    }
    if set(by_name) != set(expected) or set(payloads) != set(expected):
        fail("type", "$/members", "History member inventory differs from contract")
    arrays = {}
    row_count = None
    for name, (dtype, unit, suffix) in expected.items():
        member = by_name[name]
        if (member.get("dtype"), member.get("unit"), type(member.get("shape")) is list,
                tuple(member.get("shape", ())[1:]) if type(member.get("shape")) is list else ()) != (
                dtype, unit, True, suffix):
            fail("type", "$/members", "History member dtype, unit, or shape differs")
        if row_count is None:
            row_count = member["shape"][0]
        elif member["shape"][0] != row_count:
            fail("count", "$/members", "History arrays have inconsistent row counts")
        arrays[name] = decode_array_member(member, payloads[name], _history_empty=True)
    if row_count is None or row_count > 4096:
        fail("count", "$/members", "History row count exceeds contract")
    if type(candidates) is not list or len(candidates) != 16:
        fail("count", "$/result/candidates", "History requires the frozen 16-candidate order")
    candidate_ids = []
    for index, candidate in enumerate(candidates):
        if type(candidate) is not dict or type(candidate.get("id")) is not str:
            fail("type", "$/result/candidates", "Candidate IDs are required for history references")
        keys(candidate, "id beta penalty folds status score", "$/result/candidates")
        if (type(candidate["beta"]) not in (int, float)
                or candidate["beta"] != _HISTORY_BETAS[index//2]
                or candidate["penalty"] != ("l2" if index % 2 == 0 else "sparse_smallness")
                or not _ID.fullmatch(candidate["id"])):
            fail("type", "$/result/candidates", "Candidate order must be frozen beta-major with L2 first")
        candidate_ids.append(candidate["id"])
    if len(set(candidate_ids)) != 16:
        fail("type", "$/result/candidates", "Candidate IDs must be unique")
    index = arrays[_HISTORY_INDEX_MEMBER]
    numeric = arrays[_HISTORY_NUMERIC_MEMBER]
    hash_words = arrays[_HISTORY_HASH_MEMBER]
    records = []
    for row in range(row_count):
        candidate, fold, phase, outer, inner, status = map(int, index[row])
        if not 0 <= candidate < 16 or fold not in (-1, 0, 1, 2):
            fail("count", "$/history", "History candidate or fold index outside contract")
        if not 0 <= phase < len(_HISTORY_PHASES) or not 0 <= status < len(_HISTORY_STATUSES):
            fail("enum", "$/history", "History phase or status index outside contract")
        if outer < 0 or inner < 0:
            fail("count", "$/history", "Negative history iteration count")
        metrics = list(map(float, numeric[row]))
        if any(not np.isfinite(value) or value < 0 for value in metrics) or metrics[0] <= 0:
            fail("type", "$/history", "History numeric array contains invalid values")
        if (_HISTORY_PHASES[phase] == "l2") != (metrics[1] == 0):
            fail("type", "$/history", "History epsilon does not match phase")
        hash_bytes = b"".join(int(word).to_bytes(8, "little", signed=True) for word in hash_words[row])
        records.append({
            "candidate": candidate_ids[candidate], "fold": fold,
            "phase": _HISTORY_PHASES[phase], "outer_iteration": outer,
            "inner_iteration": inner, "beta": metrics[0], "epsilon_q": metrics[1],
            "phi_d": metrics[2], "phi_regularizer": metrics[3],
            "objective": metrics[4], "kkt_inf": metrics[5],
            "model_sha256": hash_bytes.hex(), "status": _HISTORY_STATUSES[status],
        })
    _history_validate(records, candidates)
    return records


def _bundle_member_refs(value, found, path="$", *, inside_history=False):
    if type(value) is dict:
        if "member" in value:
            keys(value, "member", path)
            name = value["member"]
            if type(name) is not str or not _MEMBER_NAME.fullmatch(name) or ".." in name:
                fail("type", path, "Exact bounded member reference required")
            found.setdefault(name, []).append(path)
            return
        if "data" in value:
            fail("type", path, "Array payloads must be member references")
        for key, child in value.items():
            _bundle_member_refs(child, found, f"{path}/{key}", inside_history=inside_history)
    elif type(value) is list:
        for index, child in enumerate(value):
            _bundle_member_refs(child, found, f"{path}/{index}", inside_history=inside_history)


def _request_member_unit(path, request):
    if path.startswith("$/request_metadata/"):
        path = "$/" + path[len("$/request_metadata/"):]
    if path.endswith("/origin") or path.endswith("/origin_m") or path.endswith("/receivers_m"):
        return "m"
    if path.endswith("/widths_x_m") or path.endswith("/widths_y_m") or path.endswith("/widths_z_m"):
        return "m"
    if path.endswith("/block_width_m") or path.endswith("/lengths_m"):
        return "m"
    if path in {"$/geometry/usable", "$/geometry/mesh/active"}:
        return "bool"
    if path == "$/observations/values":
        return "nT"
    if path == "$/noise/values":
        noise_kind = request["noise"].get("kind") if type(request.get("noise")) is dict else None
        if noise_kind == "diagonal_sd":
            return "nT"
        if noise_kind == "full_covariance":
            return "nT^2"
        fail("type", path, "Noise kind must determine typed covariance units")
    if any(path == "$/prior/" + key for key in ("lower_si", "upper_si", "start_si", "reference_si")):
        return "SI"
    fail("type", path, "No scientific unit mapping exists for this request array")


def encode_request_metadata(request_bytes):
    """Validate source request bytes and externalize every typed input array."""
    import numpy as np

    if type(request_bytes) is not bytes:
        fail("type", "$/request", "Exact request bytes required")
    # parse_request performs the full bounded schema and semantic checks before
    # values are externalized. Its private byte owner is not modified.
    parse_request(request_bytes)
    lexer = _Lexer(request_bytes)
    document = lexer.document()
    schema = _Schema(lexer)
    schema.validate(document)
    references = {}
    members = []
    payloads = {}
    for index, (descriptor, path) in enumerate(schema.descriptors):
        unit = _request_member_unit(path, document)
        dtype = descriptor["dtype"]
        shape = descriptor["shape"]
        values = schema.values(descriptor)
        array = np.asarray(values, dtype={"float64": np.float64, "int64": np.int64,
                                         "bool": np.bool_}[dtype]).reshape(shape, order="C")
        name = f"request-{index:03d}.npy"
        member, raw = encode_array_member(array, name=name, unit=unit)
        members.append(member)
        payloads[name] = raw
        references[id(descriptor)] = {"member": name}

    def externalize(value):
        if type(value) is dict:
            reference = references.get(id(value))
            if reference is not None:
                return reference
            return {key: externalize(child) for key, child in value.items()}
        if type(value) is list:
            return [externalize(child) for child in value]
        return value

    metadata = externalize(document)
    if len(canonical(metadata)) > 262144:
        fail("resource", "$/request_metadata", "Bundle request metadata exceeds 256 KiB")
    return metadata, members, payloads


def _sparse_refit_history(fit, selected, handle, expected_rows):
    """Recompute each accepted sparse-refit state before making portable history."""
    import numpy as np
    from magnetic_fit_assembly import assemble_magnetic_fit_objective
    from magnetic_fold_score import model_q_sha256
    from magnetic_regularization import SPARSE_EPSILON_Q

    stages = fit.get("stages")
    source_history = fit.get("history")
    if (type(stages) is not list or len(stages) != len(SPARSE_EPSILON_Q)
            or any(type(stage) is not dict or stage.get("epsilon_q") != epsilon
                   or stage.get("status") != "converged"
                   for stage, epsilon in zip(stages, SPARSE_EPSILON_Q))
            or type(source_history) is not list or not 1 <= len(source_history) <= 4096):
        fail("dependency", "$/result/history", "A complete eight-stage sparse refit history is required")

    assembled = assemble_magnetic_fit_objective(handle, -1)
    if not np.array_equal(assembled["fit_rows"], np.asarray(expected_rows, dtype=np.int64)):
        fail("dependency", "$/result/history", "Sparse history objective rows differ from the final-refit receipt")
    objective = assembled["objective"]
    regularizer = assembled["regularizer"]
    beta = float(selected["beta"])
    result = []
    history_index = 0
    for stage, epsilon in zip(stages, SPARSE_EPSILON_Q):
        count = stage.get("outer_updates")
        if type(count) is not int or count < 1 or history_index + count > len(source_history):
            fail("count", "$/result/history", "Sparse stage update count is invalid")
        stage_rows = source_history[history_index:history_index + count]
        if len(stage_rows) != count:
            fail("count", "$/result/history", "Sparse stage history is incomplete")
        for outer_index, source in enumerate(stage_rows, start=1):
            if (type(source) is not dict or source.get("epsilon_q") != epsilon
                    or source.get("outer_iteration") != outer_index
                    or source.get("core_certificate") is not True
                    or source.get("monotonicity_pass") is not True):
                fail("dependency", "$/result/history", "Sparse history contains an unaccepted or misordered state")
            inner = source.get("inner_iterations")
            projected = source.get("projected_gradient_inf")
            true_objective = source.get("true_objective")
            model = np.asarray(source.get("model_q"), dtype=np.float64)
            if (type(inner) is not int or inner < 0
                    or type(projected) not in (int, float) or not math.isfinite(projected) or projected < 0
                    or type(true_objective) not in (int, float)
                    or not math.isfinite(true_objective) or true_objective < 0
                    or model.ndim != 1 or model.shape != (regularizer.parameter_count,)
                    or not np.isfinite(model).all()):
                fail("type", "$/result/history", "Sparse accepted-state fields are malformed")
            phi_d = float(objective.evaluate(model)["phi_d"])
            sparse = regularizer.evaluate_sparse(model, float(epsilon))
            phi_m = float(sparse["true_fixed_epsilon_psi"])
            reconstructed = phi_d + beta * phi_m
            if not math.isclose(float(true_objective), reconstructed, rel_tol=2e-10, abs_tol=2e-10):
                fail("dependency", "$/result/history", "Sparse receipt objective differs from independently assembled terms")
            result.append({
                "candidate": selected["id"], "fold": -1, "phase": "irls_fixed",
                "outer_iteration": outer_index, "inner_iteration": inner,
                "beta": beta, "epsilon_q": float(epsilon), "phi_d": phi_d,
                "phi_regularizer": phi_m, "objective": reconstructed,
                "kkt_inf": float(projected), "model_sha256": model_q_sha256(model),
                "status": "iterating",
            })
        history_index += count
    if history_index != len(source_history):
        fail("count", "$/result/history", "Sparse receipt has history outside its completed stages")
    frozen_model = np.asarray(fit.get("model_q"), dtype=np.float64)
    if (frozen_model.ndim != 1 or not np.isfinite(frozen_model).all()
            or model_q_sha256(frozen_model) != result[-1]["model_sha256"]):
        fail("dependency", "$/result/history", "Last sparse history state differs from the frozen model")
    last_state = regularizer.evaluate_sparse(frozen_model, float(SPARSE_EPSILON_Q[-1]))
    last_phi_d = float(objective.evaluate(frozen_model)["phi_d"])
    final_objective = fit.get("objective")
    expected_objective = {
        "phi_d": last_phi_d,
        "phi_m_true_fixed_epsilon": float(last_state["true_fixed_epsilon_psi"]),
        "phi_engine_true_fixed_epsilon": last_phi_d + beta * float(last_state["true_fixed_epsilon_psi"]),
        "epsilon_q": float(SPARSE_EPSILON_Q[-1]),
    }
    if (type(final_objective) is not dict or any(
            type(final_objective.get(key)) not in (int, float)
            or not math.isfinite(final_objective[key])
            or not math.isclose(float(final_objective[key]), value, rel_tol=2e-10, abs_tol=2e-10)
            for key, value in expected_objective.items())):
        fail("dependency", "$/result/history", "Frozen sparse objective differs from its verified final history state")
    result[-1]["status"] = "converged"
    return result


def _exact_history_record(selected, solver, model_sha256, phi_d):
    """Project the final exact-total state into the common unweighted history contract."""
    beta = float(selected["beta"])
    epsilon = 0. if selected["penalty"] == "l2" else float(solver["stages"][-1]["epsilon_q"])
    total = float(solver["phi_engine"])
    kkt = (solver["kkt_normalized"] if epsilon == 0. else
           solver["history"][-1]["projected_gradient_inf"])
    if total < phi_d - 2e-10 * max(1., abs(total), abs(phi_d)):
        fail("type", "$/result/history", "Exact objective is smaller than its data term")
    return {"candidate": selected["id"], "fold": -1,
        "phase": "l2" if epsilon == 0. else "irls_fixed", "outer_iteration": int(solver["iterations"]),
        "inner_iteration": 0, "beta": beta, "epsilon_q": epsilon, "phi_d": float(phi_d),
        "phi_regularizer": max(0., (total-phi_d)/beta), "objective": total,
        "kkt_inf": float(kkt), "model_sha256": model_sha256, "status": "converged"}


def _verified_exact_receipts(request_bytes, matrix_dir, freeze_path):
    """Select the exact solver by schema, then invoke its full verifiers."""
    import magnetic_exact_freeze as exact_freeze
    import magnetic_exact_outer as exact_outer
    import magnetic_newton_freeze as newton_freeze
    import magnetic_newton_outer as newton_outer
    from magnetic_final_refit import _safe_data_path

    freeze_path = _safe_data_path(freeze_path, must_exist=True)
    with freeze_path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_BUNDLE_BYTES:
            fail("resource", "$/receipts", "Freeze exceeds the bounded receipt capacity")
        raw = stream.read(MAX_BUNDLE_BYTES + 1)
    if len(raw) != info.st_size:
        fail("resource", "$/receipts", "Freeze changed while being read")
    schema = json.loads(raw).get("schema")
    if schema == newton_freeze.SCHEMA:
        matrix, selected, plan = newton_freeze.verify_matrix(request_bytes, matrix_dir)
        frozen = newton_freeze.verify_exact_freeze(request_bytes, matrix_dir, freeze_path)
        outer = newton_outer.verify(request_bytes, matrix_dir, freeze_path)
    elif schema == exact_freeze.SCHEMA:
        matrix, selected, plan = exact_freeze.verify_matrix(request_bytes, matrix_dir)
        frozen = exact_freeze.verify_exact_freeze(request_bytes, matrix_dir, freeze_path)
        outer = exact_outer.verify_exact_outer(request_bytes, matrix_dir, freeze_path)
    else:
        fail("dependency", "$/receipts", "Unsupported exact-total freeze schema")
    return matrix, selected, plan, frozen, outer


def _replay_exact_bundle_metrics(plan, usable, observed, predicted, noise, document, metrics):
    """Check the exported arrays against the consumed receipt without a new fit."""
    import numpy as np
    from magnetic_outer_evaluation import _metric

    positions = {row: index for index, row in enumerate(usable)}
    kind = document["noise"]["kind"]
    for role in ("development", "outer"):
        indices = [positions[row] for row in plan["partition"][role + "_rows"]["data"]]
        selected_noise = noise[indices] if kind == "diagonal_sd" else noise[np.ix_(indices, indices)]
        replay = _metric(document, observed[indices], predicted[indices], selected_noise, kind, 1)
        stored = metrics.get(role, {})
        if (any(type(stored.get(key)) is not int or stored[key] != replay[key]
                for key in ("n_rows", "n_components"))
                or any(not isinstance(stored.get(key), (float, int))
                       or isinstance(stored[key], bool)
                       or not np.isclose(stored[key], replay[key], rtol=1e-10, atol=1e-10)
                       for key in ("phi_d", "rms_nT", "normalized_rms"))):
            fail("dependency", "$/result/metrics", "Exact receipt metrics differ from exported arrays")


def build_verified_result_bundle(request_bytes, matrix_dir, freeze_path, outer_path):
    """Build a complete bundle only from independently verified M04 receipts.

    The final-refit and one-time outer-evaluation verifiers bind the matrix,
    request, selected model, source commits, and predictions before arrays are
    copied into the portable bundle. This preserves solver evidence without
    upgrading its scientific or field-data claims.
    """
    import copy
    import numpy as np
    import magnetic_final_refit
    import magnetic_outer_evaluation

    if type(request_bytes) is not bytes:
        fail("type", "$/request", "Exact request bytes required")
    handle = parse_request(request_bytes)
    exact = handle.metadata()["processing"]["quantity"] == "exact_total_anomaly_nT"
    if exact:
        from sources import local_data_root
        from magnetic_final_refit import _safe_data_path
        expected = (local_data_root() / "research-runs" / "m04-exact-outer" /
                    (hashlib.sha256(request_bytes).hexdigest() + ".result.json")).resolve()
        if _safe_data_path(outer_path, must_exist=True) != expected or outer_path.is_symlink():
            fail("dependency", "$/receipts", "Exact outer path differs from the verified ledger")
        matrix, selected, plan, freeze, outer = _verified_exact_receipts(request_bytes, matrix_dir, freeze_path)
        # Normalize the independently verified exact lane to the portable schema.
        import magnetic_inverse
        from time import monotonic
        usable = tuple(i for i, flag in enumerate(plan["inventory"]["usable"]["data"]) if flag)
        q = np.asarray(freeze["fit"]["solver"]["q"], dtype=np.float64)
        operator = magnetic_inverse.build_operator(request_bytes, usable, deadline=monotonic()+120.)
        predicted = operator.evaluate(q)["prediction_nT"].reshape(-1, 1)
        from magnetic_fit_assembly import read_selected_likelihood
        document, observed, noise = read_selected_likelihood(handle, usable, plan["identity"]["seal_sha256"])
        _replay_exact_bundle_metrics(plan, usable, observed, predicted.ravel(), noise, document, outer["metrics"])
        observed = observed.reshape(-1, 1)
        outer = dict(outer, selection={"candidate_id": selected["id"],
            "selected_model_sha256": freeze["frozen_model_sha256"]},
            prediction={"quantity": "exact_total_anomaly_nT", "components": ["scalar"], "rows": usable,
                "values_nT": predicted, "residual_observed_minus_predicted_nT": observed-predicted},
            claims={k: False for k in ("field_source_verified", "field_geology_known", "method_accepted", "online_admitted")})
        freeze = dict(freeze, fit=dict(freeze["fit"], model_q=q), runtime={})
    else:
        matrix, selected, plan, handle = magnetic_final_refit._load_and_verify_matrix(request_bytes, matrix_dir)
        freeze = magnetic_final_refit.verify_final_refit(request_bytes, matrix_dir, freeze_path)
        outer = magnetic_outer_evaluation.verify_outer_evaluation(request_bytes, matrix_dir, freeze_path, outer_path)
    if (outer.get("status") != "complete"
            or outer.get("selection", {}).get("candidate_id") != selected["id"]
            or outer.get("selection", {}).get("selected_model_sha256") != freeze.get("frozen_model_sha256")
            or any(outer.get("claims", {}).get(name) is not False for name in (
                "field_source_verified", "field_geology_known", "method_accepted", "online_admitted",
            ))):
        fail("dependency", "$/receipts", "A verified complete evaluation with false acceptance claims is required")

    request_doc = json.loads(request_bytes)
    metadata, members, payloads = encode_request_metadata(request_bytes)

    def add(name, array, unit, *, empty=False):
        array = np.asarray(array)
        descriptor, raw = encode_array_member(
            array, name=name, unit=unit, _empty_allowed=empty,
        )
        members.append(descriptor)
        payloads[name] = raw
        return {"member": name}

    def index_array(name, source, *, empty=False):
        return add(name, np.asarray(source, dtype=np.int64), "index", empty=empty)

    inventory_plan = plan["inventory"]
    result_inventory = {
        "row_ids": copy.deepcopy(inventory_plan["row_ids"]),
        "group_ids": copy.deepcopy(inventory_plan["group_ids"]),
        "usable": add("result-inventory-usable.npy",
                       np.asarray(inventory_plan["usable"]["data"], dtype=np.bool_), "bool"),
        "qc_reason": copy.deepcopy(inventory_plan["qc_reason"]),
        "receivers_m": add("result-inventory-receivers.npy",
                           np.asarray(inventory_plan["receivers_m"]["data"], dtype=np.float64).reshape(-1, 3), "m"),
    }
    partition_plan = plan["partition"]
    result_partition = {
        "unit_ids": copy.deepcopy(partition_plan["unit_ids"]),
        "outer_rows": index_array("result-partition-outer.npy", partition_plan["outer_rows"]["data"]),
        "development_rows": index_array(
            "result-partition-development.npy", partition_plan["development_rows"]["data"],
        ),
        "folds": [],
        "sha256": partition_plan["sha256"],
    }
    for fold, fold_plan in enumerate(partition_plan["folds"]):
        fold_doc = {}
        for field in ("fit_rows", "validation_rows", "buffered_rows"):
            fold_doc[field] = index_array(
                f"result-fold-{fold}-{field.removesuffix('_rows')}.npy",
                fold_plan[field]["data"], empty=(field == "buffered_rows"),
            )
        result_partition["folds"].append(fold_doc)

    candidates = copy.deepcopy(matrix["candidates"])
    history_records = []
    fit = freeze["fit"]
    trace = fit.get("trace")
    from magnetic_fold_score import model_q_sha256
    beta = float(selected["beta"])
    if exact:
        # The nonlinear solver records scalar iteration diagnostics and the
        # final model. Export only the actual final model hash as a history row.
        from magnetic_fit_assembly import read_selected_likelihood
        from magnetic_likelihood import GaussianWhitener
        fit_exact = freeze["fit"]
        solver = fit_exact["solver"]
        fit_rows = np.asarray(fit_exact["fit_rows"], dtype=np.int64)
        doc, obs, noise = read_selected_likelihood(handle, tuple(int(i) for i in fit_rows), plan["identity"]["seal_sha256"])
        whitener = GaussianWhitener(doc["noise"]["kind"], noise, np.arange(len(obs), dtype=np.int64))
        residual = whitener.whiten(np.asarray(fit_exact["prediction_nT"]) - obs)
        phi_d = float(residual @ residual)
        history_records.append(_exact_history_record(
            selected, solver, model_q_sha256(freeze["fit"]["model_q"]), phi_d))
    elif selected["penalty"] == "l2":
        if type(trace) is not dict:
            fail("dependency", "$/result/history", "L2 final refit has no trace object")
        trace_names = ("models_q", "kkt_normalized", "phi_d", "phi_m", "phi_engine")
        if any(type(trace.get(name)) is not list for name in trace_names):
            fail("type", "$/result/history", "L2 refit trace is missing a required numerical series")
        count = len(trace["models_q"])
        if (not 1 <= count <= 4096
                or any(len(trace[name]) != count for name in trace_names)
                or type(trace.get("cg_counts")) is not list or len(trace["cg_counts"]) != count - 1
                or type(trace.get("line_search_counts")) is not list
                or len(trace["line_search_counts"]) != count - 1):
            fail("count", "$/result/history", "L2 refit trace lengths are inconsistent or exceed the history contract")
        for iteration in range(count):
            history_records.append({
                "candidate": selected["id"], "fold": -1, "phase": "l2",
                "outer_iteration": iteration,
                "inner_iteration": 0 if iteration == 0 else int(trace["cg_counts"][iteration - 1]),
                "beta": beta, "epsilon_q": 0.0,
                "phi_d": float(trace["phi_d"][iteration]),
                "phi_regularizer": float(trace["phi_m"][iteration]),
                "objective": float(trace["phi_engine"][iteration]),
                "kkt_inf": float(trace["kkt_normalized"][iteration]),
                "model_sha256": model_q_sha256(np.asarray(trace["models_q"][iteration], dtype=np.float64)),
                "status": "converged" if iteration == count - 1 else "iterating",
            })
    elif selected["penalty"] == "sparse_smallness":
        history_records = _sparse_refit_history(fit, selected, handle, plan["final_refit_rows"]["data"])
    else:
        fail("enum", "$/result/history", "Selected candidate has an unknown regularization method")

    history_members, history_payloads = encode_history_table(history_records, candidates)
    members.extend(history_members)
    payloads.update(history_payloads)
    refs = {key: {"member": value} for key, value in (
        ("index", _HISTORY_INDEX_MEMBER), ("numeric", _HISTORY_NUMERIC_MEMBER),
        ("model_hash_words", _HISTORY_HASH_MEMBER),
    )}

    model_q = np.asarray(fit["model_q"], dtype=np.float64)
    chi_scale = float(handle.metadata()["prior"]["chi_scale_si"])
    chi_si = model_q * chi_scale
    active_mask = np.asarray(request_doc["geometry"]["mesh"]["active"]["data"], dtype=np.bool_)
    mesh_sha256 = hashlib.sha256(canonical(request_doc["geometry"]["mesh"])).hexdigest()
    physical_model_sha256 = hashlib.sha256(np.asarray(chi_si, dtype="<f8").tobytes()).hexdigest()
    result_model = {
        "chi_si": add("result-model-chi.npy", chi_si, "SI"),
        "active_indices": index_array("result-model-active.npy", np.flatnonzero(active_mask)),
        "mesh_sha256": mesh_sha256, "sha256": physical_model_sha256,
    }

    prediction = outer["prediction"]
    result_prediction = {
        "quantity": prediction["quantity"], "components": copy.deepcopy(prediction["components"]),
        "rows": index_array("result-prediction-rows.npy", prediction["rows"]),
        "values_nT": add("result-prediction-values.npy",
                          np.asarray(prediction["values_nT"], dtype=np.float64), "nT"),
        "residual_nT": add("result-prediction-residual.npy",
                           np.asarray(prediction["residual_observed_minus_predicted_nT"], dtype=np.float64), "nT"),
    }
    metrics = {}
    for name in ("development", "outer"):
        source = outer["metrics"][name]
        metrics[name] = {key: source[key] for key in (
            "n_rows", "n_components", "phi_d", "rms_nT", "normalized_rms",
        )}
    for penalty, target in (("l2", "l2_baseline"), ("sparse_smallness", "sparse_comparison")):
        complete = [candidate for candidate in candidates
                    if candidate["penalty"] == penalty and candidate["status"] == "complete"]
        best = min(complete, key=lambda candidate: (candidate["score"], -candidate["beta"], candidate["id"])) if complete else None
        metrics[target] = best["id"] if best else None

    diagnostics = {"reason": None, "resolution_kind": "none",
                   "resolution_arrays": None, "resources": None}
    if selected["penalty"] in ("l2", "sparse_smallness"):
        # Reconstruct the development-only objective at the frozen model.
        # The free face is defined by the actual declared susceptibility bounds.
        from time import monotonic
        import magnetic_inverse
        import magnetic_optimizer_adapter
        from magnetic_fit_assembly import read_selected_likelihood
        from magnetic_likelihood import GaussianWhitener
        from magnetic_resolution import resolution
        prior = handle.metadata()["prior"]
        rows = tuple(plan["final_refit_rows"]["data"])
        operator = magnetic_inverse.build_operator(request_bytes, rows, deadline=monotonic()+120.)
        jac = operator.evaluate(np.asarray(fit["model_q"], dtype=np.float64))["jacobian_nT_per_q"]
        components = operator.components
        flat = tuple(i*components+c for i in rows for c in range(components))
        doc, _, noise = read_selected_likelihood(handle, flat, plan["identity"]["seal_sha256"])
        white = GaussianWhitener(doc["noise"]["kind"], noise, np.arange(len(flat), dtype=np.int64))
        q = np.asarray(fit["model_q"], dtype=np.float64)
        penalty = ({} if selected["penalty"] == "l2" else
                   {"penalty": "sparse", "epsilon_q": .001, "weight_model": q})
        reg = magnetic_optimizer_adapter.MagneticRegularizer(
            magnetic_inverse.mesh_from_metadata(handle.metadata()),
            np.asarray(prior["reference_si"]["data"], dtype=np.float64)/.01,
            np.asarray(prior["lengths_m"]["data"], dtype=np.float64), **penalty)
        lower = np.asarray(prior["lower_si"]["data"], dtype=np.float64)
        upper = np.asarray(prior["upper_si"]["data"], dtype=np.float64)
        free = np.flatnonzero((chi_si > lower) & (chi_si < upper)).astype(np.int64)
        arrays = resolution(white.whiten(jac), reg.hessian * .5, beta, free)
        resolution_refs = {}
        for name, value in arrays.items():
            if value is None or value.size == 0:
                resolution_refs[name] = None
            else:
                resolution_refs[name] = add("result-resolution-" + name.replace("_", "-") + ".npy",
                                 value, "index" if name.endswith("indices") else "1")
        diagnostics = {"reason": None, "resolution_kind": "local_fixed_objective",
                       "resolution_arrays": resolution_refs, "resources": None}

    source = request_doc["source"]
    evidence_identity = ({"final_refit_product_commit": freeze["identity"]["product_commit"],
        "matrix_product_commit": matrix["identity"]["product_commit"],
        "matrix_sha256": freeze["identity"]["matrix_sha256"], "freeze_receipt_sha256": freeze["receipt_sha256"],
        "outer_receipt_sha256": outer["receipt_sha256"], "runtime": {}} if exact else {
        "final_refit_product_commit": freeze["identity"]["final_refit_product_commit"],
        "matrix_product_commit": freeze["identity"]["matrix_product_commit"],
        "matrix_sha256": freeze["identity"]["matrix_sha256"],
        "freeze_receipt_sha256": freeze["receipt_sha256"],
        "outer_receipt_sha256": outer["receipt_sha256"],
        "runtime": freeze["runtime"],
    })
    optimizer_source = hashlib.sha256(canonical(matrix["identity"]["sources"] if exact else freeze["identity"]["sources"])).hexdigest()
    result = {
        "schema": "magnetic-survey-result-1", "status": "complete",
        "identity": {
            **plan["identity"], "engine_epoch": canonical(evidence_identity).decode("utf-8"),
            "optimizer_source": optimizer_source,
        },
        "inventory": result_inventory, "partition": result_partition,
        "candidates": candidates, "selected": selected["id"],
        "model": result_model, "prediction": result_prediction, "metrics": metrics,
        "history": {"codec": "magnetic-history-table-1", **refs},
        "diagnostics": diagnostics,
        "claims": {"full_method_accepted": False, "field_source_verified": False,
                   "geology_truth_known": False, "online_admitted": False},
    }
    manifest = {
        "schema": "magnetic-survey-bundle-1", "result": result,
        "request_metadata": metadata,
        "original": {"sha256": source["original_sha256"], "bytes": source["original_bytes"],
                     "scope": source["scope"], "rights": source["rights"], "included": False},
        "members": members,
    }
    manifest["generation_sha256"] = digest(manifest)
    validate_bundle_container(manifest, payloads)
    return manifest, payloads


def _request_array_digest(array, dtype):
    import numpy as np

    if dtype == "float64":
        raw = np.asarray(array, dtype="<f8").tobytes(order="C")
    elif dtype == "int64":
        raw = np.asarray(array, dtype="<i8").tobytes(order="C")
    elif dtype == "bool":
        raw = np.asarray(array, dtype=np.bool_).tobytes(order="C")
    else:
        fail("type", "$/member/dtype", "Unsupported reconstructed request dtype")
    return hashlib.sha256(raw).hexdigest()


def _validate_request_metadata(request_metadata, member_by_name, payloads):
    def restore(value, path="$/request_metadata"):
        if type(value) is dict:
            if "member" in value:
                keys(value, "member", path)
                name = value["member"]
                if type(name) is not str or name not in member_by_name:
                    fail("count", path, "Request array member is absent")
                member = member_by_name[name]
                unit = _request_member_unit(path, request_metadata)
                if member["unit"] != unit:
                    fail("type", path, "Array unit disagrees with its scientific request field")
                array = decode_array_member(member, payloads[name])
                flat = array.reshape(-1, order="C")
                return {"dtype": member["dtype"], "shape": member["shape"],
                        "data": flat.tolist(), "sha256": _request_array_digest(array, member["dtype"])}
            if "data" in value:
                fail("type", path, "Request arrays must be member references")
            return {key: restore(child, path + "/" + key) for key, child in value.items()}
        if type(value) is list:
            return [restore(child, path + "/" + str(index)) for index, child in enumerate(value)]
        return value

    reconstructed = restore(request_metadata)
    request_raw = canonical(reconstructed)
    parse_request(request_raw)
    return request_raw


def _result_array(reference, path, member_by_name, payloads, *, dtype, unit, shape):
    """Resolve one result-array reference against its contract-owned descriptor."""
    keys(reference, "member", path)
    name = reference["member"]
    if type(name) is not str or name not in member_by_name:
        fail("count", path, "Result array member is absent")
    descriptor = member_by_name[name]
    if (descriptor["dtype"] != dtype or descriptor["unit"] != unit
            or tuple(descriptor["shape"]) != tuple(shape)):
        fail("type", path, "Result array dtype, unit, or shape disagrees with its physical field")
    return decode_array_member(descriptor, payloads[name], _empty_allowed=any(dimension == 0 for dimension in shape))


def _exact_real(value, path, *, minimum=0.):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        fail("type", path, "Finite real value outside the declared range")
    return float(value)


def _exact_int(value, path, *, minimum=0):
    if type(value) is not int or value < minimum:
        fail("count", path, "Integer value outside the declared range")
    return value


def _validate_complete_result(result, request_raw, member_by_name, payloads):
    """Validate a completed numerical run without upgrading scientific claims.

    The check reconstructs the request's independently sealed plan, verifies
    every result array binding, proves the prediction-minus-residual identity,
    and recomputes held-out metrics from the original observations and noise.
    It does not certify the method, field source, or geology.
    """
    import numpy as np

    keys(result["identity"], "seal_sha256 configuration_sha256 source_record_sha256 observations_sha256 noise_sha256 engine_epoch optimizer_source", "$/result/identity")
    from magnetic_survey_json import parse_request
    from magnetic_survey import plan_geometry

    handle = parse_request(request_raw)
    plan = plan_geometry(handle)
    identity = result["identity"]
    for name in ("seal_sha256", "configuration_sha256", "source_record_sha256", "observations_sha256", "noise_sha256"):
        if identity[name] != plan["identity"][name]:
            fail("hash", "$/result/identity/" + name, "Result identity differs from the reconstructed request")
    if type(identity["engine_epoch"]) is not str or not identity["engine_epoch"].strip():
        fail("type", "$/result/identity/engine_epoch", "Executed engine epoch is required")
    if type(identity["optimizer_source"]) is not str or not _SHA256.fullmatch(identity["optimizer_source"]):
        fail("hash", "$/result/identity/optimizer_source", "Executed optimizer source hash is required")

    metadata = json.loads(request_raw)
    inventory = result["inventory"]
    keys(inventory, "row_ids group_ids usable qc_reason receivers_m", "$/result/inventory")
    n = len(plan["inventory"]["row_ids"])
    for name in ("row_ids", "group_ids", "qc_reason"):
        if inventory[name] != plan["inventory"][name]:
            fail("type", "$/result/inventory/" + name, "Original row inventory differs from the request")
    usable = _result_array(inventory["usable"], "$/result/inventory/usable", member_by_name, payloads,
                           dtype="bool", unit="bool", shape=(n,))
    receivers = _result_array(inventory["receivers_m"], "$/result/inventory/receivers_m", member_by_name, payloads,
                              dtype="float64", unit="m", shape=(n, 3))
    if not np.array_equal(usable, np.asarray(plan["inventory"]["usable"]["data"], dtype=np.bool_)):
        fail("type", "$/result/inventory/usable", "Usable mask differs from the sealed plan")
    if not np.array_equal(receivers, np.asarray(plan["inventory"]["receivers_m"]["data"], dtype=np.float64).reshape(n, 3)):
        fail("type", "$/result/inventory/receivers_m", "Receiver coordinates differ from the sealed plan")

    partition = result["partition"]
    keys(partition, "unit_ids outer_rows development_rows folds sha256", "$/result/partition")
    if partition["unit_ids"] != plan["partition"]["unit_ids"] or partition["sha256"] != plan["partition"]["sha256"]:
        fail("partition", "$/result/partition", "Unit inventory or partition seal differs from the request")
    vectors = {}
    for name in ("outer_rows", "development_rows"):
        expected = plan["partition"][name]
        actual = _result_array(partition[name], "$/result/partition/" + name, member_by_name, payloads,
                               dtype="int64", unit="index", shape=tuple(expected["shape"]))
        if not np.array_equal(actual, np.asarray(expected["data"], dtype=np.int64)):
            fail("partition", "$/result/partition/" + name, "Partition membership differs from the sealed plan")
        vectors[name] = actual
    if type(partition["folds"]) is not list or len(partition["folds"]) != 3:
        fail("count", "$/result/partition/folds", "Exactly three frozen folds are required")
    for fold, actual_fold in enumerate(partition["folds"]):
        keys(actual_fold, "fit_rows validation_rows buffered_rows", f"$/result/partition/folds/{fold}")
        for name in ("fit_rows", "validation_rows", "buffered_rows"):
            expected = plan["partition"]["folds"][fold][name]
            actual = _result_array(actual_fold[name], f"$/result/partition/folds/{fold}/{name}",
                                   member_by_name, payloads, dtype="int64", unit="index",
                                   shape=tuple(expected["shape"]))
            if not np.array_equal(actual, np.asarray(expected["data"], dtype=np.int64)):
                fail("partition", f"$/result/partition/folds/{fold}/{name}", "Fold membership differs from the sealed plan")

    candidates = result["candidates"]
    if type(candidates) is not list or len(candidates) != 16:
        fail("count", "$/result/candidates", "Exactly 16 frozen beta/penalty candidates are required")
    candidate_ids = []
    candidate_scores = []
    for index, candidate in enumerate(candidates):
        path = f"$/result/candidates/{index}"
        keys(candidate, "id beta penalty folds status score", path)
        beta = _HISTORY_BETAS[index // 2]
        penalty = "l2" if index % 2 == 0 else "sparse_smallness"
        if (candidate["beta"] != beta or type(candidate["beta"]) not in (int, float)
                or candidate["penalty"] != penalty or type(candidate["id"]) is not str
                or not _ID.fullmatch(candidate["id"]) or candidate["id"] in candidate_ids):
            fail("type", path, "Candidate ID/order differs from the frozen beta-major policy")
        candidate_ids.append(candidate["id"])
        folds = candidate["folds"]
        if type(folds) is not list or len(folds) != 3:
            fail("count", path + "/folds", "Each candidate requires three fold outcomes")
        computed_complete = True
        score_n = 0
        score_phi = 0.
        for fold_index, metric in enumerate(folds):
            mpath = f"{path}/folds/{fold_index}"
            keys(metric, "fold status reason n_rows n_components phi_d rms_nT normalized_rms kkt_inf model_sha256", mpath)
            if metric["fold"] != fold_index or type(metric["fold"]) is not int:
                fail("count", mpath + "/fold", "Fold index differs from the frozen order")
            if metric["status"] == "failed":
                computed_complete = False
                if type(metric["reason"]) is not str or not metric["reason"].strip():
                    fail("type", mpath + "/reason", "Failed fold requires its recorded reason")
                if any(metric[key] is not None for key in ("phi_d", "rms_nT", "normalized_rms", "kkt_inf", "model_sha256")):
                    fail("type", mpath, "Failed fold cannot retain success metrics")
                if metric["n_rows"] != 0 or metric["n_components"] != 0:
                    fail("count", mpath, "Failed fold counts must be zero")
            elif metric["status"] == "converged":
                if metric["reason"] is not None:
                    fail("type", mpath + "/reason", "Converged fold reason must be null")
                rows = _exact_int(metric["n_rows"], mpath + "/n_rows", minimum=1)
                components = _exact_int(metric["n_components"], mpath + "/n_components", minimum=rows)
                phi = _exact_real(metric["phi_d"], mpath + "/phi_d")
                for key in ("rms_nT", "normalized_rms", "kkt_inf"):
                    _exact_real(metric[key], mpath + "/" + key)
                if components % rows or type(metric["model_sha256"]) is not str or not _SHA256.fullmatch(metric["model_sha256"]):
                    fail("type", mpath, "Converged fold component count or model hash is invalid")
                score_phi += phi
                score_n += components
            else:
                fail("enum", mpath + "/status", "Fold status must be converged or failed")
        expected_status = "complete" if computed_complete else "failed"
        expected_score = score_phi / score_n if computed_complete and score_n else None
        if candidate["status"] != expected_status:
            fail("type", path + "/status", "Candidate completion state disagrees with its three folds")
        if expected_score is None:
            if candidate["score"] is not None:
                fail("type", path + "/score", "Failed candidate score must be null")
        elif type(candidate["score"]) not in (int, float) or not math.isclose(float(candidate["score"]), expected_score, rel_tol=2e-13, abs_tol=1e-15):
            fail("type", path + "/score", "Candidate score does not reproduce from its validation folds")
        candidate_scores.append(expected_score)

    eligible = [i for i, score in enumerate(candidate_scores) if score is not None]
    if not eligible:
        fail("dependency", "$/result/selected", "Completed result requires a candidate with all three converged folds")
    best = min(candidate_scores[i] for i in eligible)
    tied = [i for i in eligible if abs(candidate_scores[i] - best) <= 64. * sys.float_info.epsilon * max(1., abs(candidate_scores[i]), abs(best))]
    selected_index = min(tied, key=lambda i: (0 if i % 2 == 0 else 1, -_HISTORY_BETAS[i // 2], candidate_ids[i]))
    if result["selected"] != candidate_ids[selected_index]:
        fail("type", "$/result/selected", "Selected candidate does not reproduce the frozen validation rule")

    if result["model"] is None or result["prediction"] is None or result["metrics"] is None:
        fail("type", "$/result", "Completed computation requires model, predictions, and metrics")
    model = result["model"]
    keys(model, "chi_si active_indices mesh_sha256 sha256", "$/result/model")
    active = np.asarray(plan["preflight"]["active_cells"], dtype=np.int64)
    chi = _result_array(model["chi_si"], "$/result/model/chi_si", member_by_name, payloads,
                        dtype="float64", unit="SI", shape=(int(active),))
    active_indices = _result_array(model["active_indices"], "$/result/model/active_indices", member_by_name, payloads,
                                   dtype="int64", unit="index", shape=(int(active),))
    mesh_active = np.asarray(metadata["geometry"]["mesh"]["active"]["data"], dtype=np.bool_)
    expected_active_indices = np.flatnonzero(mesh_active).astype(np.int64)
    lower = np.asarray(metadata["prior"]["lower_si"]["data"], dtype=np.float64)
    upper = np.asarray(metadata["prior"]["upper_si"]["data"], dtype=np.float64)
    if (not np.array_equal(active_indices, expected_active_indices)
            or chi.shape != lower.shape or upper.shape != lower.shape
            or np.any(chi < lower) or np.any(chi > upper)):
        fail("type", "$/result/model", "Physical model values or active-cell ordering are invalid")
    if any(type(model[key]) is not str or not _SHA256.fullmatch(model[key]) for key in ("mesh_sha256", "sha256")):
        fail("hash", "$/result/model", "Mesh and model SHA-256 values are required")
    mesh_sha256 = hashlib.sha256(canonical(metadata["geometry"]["mesh"])).hexdigest()
    model_sha256 = hashlib.sha256(np.asarray(chi, dtype="<f8", order="C").tobytes()).hexdigest()
    if model["mesh_sha256"] != mesh_sha256 or model["sha256"] != model_sha256:
        fail("hash", "$/result/model", "Mesh or physical model digest differs from its canonical arrays")

    prediction = result["prediction"]
    keys(prediction, "quantity components rows values_nT residual_nT", "$/result/prediction")
    quantity = metadata["processing"]["quantity"]
    expected_components = {"secondary_enu_nT": ["E", "N", "U"], "linear_tmi_nT": ["scalar"], "exact_total_anomaly_nT": ["scalar"]}.get(quantity)
    if prediction["quantity"] != quantity or prediction["components"] != expected_components:
        fail("type", "$/result/prediction", "Prediction quantity/components differ from the request")
    usable_rows = np.flatnonzero(usable).astype(np.int64)
    rows = _result_array(prediction["rows"], "$/result/prediction/rows", member_by_name, payloads,
                         dtype="int64", unit="index", shape=(len(usable_rows),))
    if not np.array_equal(rows, usable_rows):
        fail("partition", "$/result/prediction/rows", "Predictions must map every usable original row in order")
    component_count = len(expected_components)
    values = _result_array(prediction["values_nT"], "$/result/prediction/values_nT", member_by_name, payloads,
                           dtype="float64", unit="nT", shape=(len(rows), component_count))
    residual = _result_array(prediction["residual_nT"], "$/result/prediction/residual_nT", member_by_name, payloads,
                             dtype="float64", unit="nT", shape=(len(rows), component_count))
    observed_descriptor = metadata["observations"]["values"]
    observed = np.asarray(observed_descriptor["data"], dtype=np.float64).reshape(n, component_count)
    if not np.allclose(residual, observed[usable_rows] - values, rtol=2e-13, atol=1e-12):
        fail("type", "$/result/prediction/residual_nT", "Residual must equal observed minus predicted in original row order")

    # A generation hash proves byte integrity, not that the stored response
    # belongs to the stored physical model. Rebuild the pinned forward operator
    # from the closed request and evaluate the bundled susceptibility so a
    # rehashed but internally contradictory result cannot be imported.
    from time import monotonic
    from magnetic_inverse import build_operator
    from magnetic_quantity import CHI_SCALE_SI
    try:
        operator = build_operator(
            request_raw, tuple(int(row) for row in usable_rows),
            deadline=monotonic() + 120.0,
        )
        model_prediction = operator.evaluate(chi / CHI_SCALE_SI)["prediction_nT"]
        model_prediction = model_prediction.reshape(len(usable_rows), component_count)
    except MemoryError:
        fail("resource", "$/result/prediction/values_nT", "Forward consistency check exceeded available memory")
    except (OSError, RuntimeError, TimeoutError, TypeError, ValueError):
        fail("dependency", "$/result/prediction/values_nT", "Pinned forward engine could not verify the completed result")
    if not np.allclose(model_prediction, values, rtol=1e-12, atol=1e-10):
        fail("type", "$/result/prediction/values_nT", "Prediction does not reproduce from the declared physical model")

    metrics = result["metrics"]
    keys(metrics, "development outer l2_baseline sparse_comparison", "$/result/metrics")
    if type(metrics["development"]) is not dict or type(metrics["outer"]) is not dict:
        fail("type", "$/result/metrics", "Completed result requires development and sealed outer metrics")
    metric_keys = "n_rows n_components phi_d rms_nT normalized_rms"
    predicted_by_row = {int(row): values[i].reshape(-1) for i, row in enumerate(rows)}
    observed_flat = observed.reshape(-1)
    noise_doc = metadata["noise"]
    noise_values = np.asarray(noise_doc["values"]["data"], dtype=np.float64)
    from magnetic_likelihood import GaussianWhitener

    for name in ("development", "outer"):
        actual = metrics[name]
        mpath = "$/result/metrics/" + name
        keys(actual, metric_keys, mpath)
        original_rows = vectors["development_rows" if name == "development" else "outer_rows"]
        original_rows = np.asarray(original_rows, dtype=np.int64)
        flat_indices = (original_rows[:, None] * component_count + np.arange(component_count)).reshape(-1)
        obs = observed_flat[flat_indices]
        pred = np.concatenate([predicted_by_row[int(row)] for row in original_rows])
        noise_kind = noise_doc["kind"]
        if noise_kind == "diagonal_sd":
            selected_noise = noise_values[flat_indices].reshape(-1, 1)
        elif noise_kind == "full_covariance":
            covariance = noise_values.reshape(len(observed_flat), len(observed_flat))
            selected_noise = covariance[np.ix_(flat_indices, flat_indices)]
        else:
            fail("enum", "$/request_metadata/noise/kind", "Unsupported likelihood kind")
        whitener = GaussianWhitener(noise_kind, selected_noise, np.arange(len(flat_indices), dtype=np.int64))
        whitened = whitener.whiten(pred - obs)
        phi = float(np.sum(whitened * whitened, dtype=np.float64))
        expected_metrics = (len(original_rows), len(flat_indices), phi,
                            float(np.sqrt(np.mean((pred - obs) ** 2))),
                            float(np.sqrt(phi / len(flat_indices))))
        actual_metrics = (_exact_int(actual["n_rows"], mpath + "/n_rows", minimum=1),
                          _exact_int(actual["n_components"], mpath + "/n_components", minimum=1),
                          _exact_real(actual["phi_d"], mpath + "/phi_d"),
                          _exact_real(actual["rms_nT"], mpath + "/rms_nT"),
                          _exact_real(actual["normalized_rms"], mpath + "/normalized_rms"))
        for got, expected in zip(actual_metrics, expected_metrics, strict=True):
            if not math.isclose(float(got), float(expected), rel_tol=3e-12, abs_tol=1e-12):
                fail("type", mpath, "Partition metrics do not reproduce from bundled predictions and request noise")

    for name, penalty in (("l2_baseline", "l2"), ("sparse_comparison", "sparse_smallness")):
        candidate_id = metrics[name]
        if candidate_id is not None and (type(candidate_id) is not str or candidate_id not in candidate_ids
                                         or candidates[candidate_ids.index(candidate_id)]["penalty"] != penalty):
            fail("type", "$/result/metrics/" + name, "Comparison reference must identify a candidate of the matching penalty")

    diagnostics = result["diagnostics"]
    keys(diagnostics, "reason resolution_kind resolution_arrays resources", "$/result/diagnostics")
    if diagnostics["reason"] is not None or diagnostics["resolution_kind"] not in {"none", "local_fixed_objective"}:
        fail("type", "$/result/diagnostics", "Completed result requires a valid reason and resolution state")
    if diagnostics["resolution_kind"] == "none":
        if diagnostics["resolution_arrays"] is not None:
            fail("type", "$/result/diagnostics/resolution_arrays", "No-resolution state requires null arrays")
    else:
        arrays = diagnostics["resolution_arrays"]
        keys(arrays, "free_indices selected_indices diagonal point_spread matrix singular_values",
             "$/result/diagnostics/resolution_arrays")
        a = int(active)
        k = min(a, 8)
        selected = _result_array(arrays["selected_indices"], "$/result/diagnostics/resolution_arrays/selected_indices",
                                 member_by_name, payloads, dtype="int64", unit="index", shape=(k,))
        expected_selected = (np.arange(a, dtype=np.int64) if a <= 8 else
                             np.asarray([(i * (a - 1)) // 7 for i in range(8)], dtype=np.int64))
        if not np.array_equal(selected, expected_selected):
            fail("type", "$/result/diagnostics/resolution_arrays/selected_indices", "Selected indices differ from the deterministic spacing rule")
        free_shape = None
        if arrays["free_indices"] is None:
            free = np.empty(0, dtype=np.int64)
        else:
            if type(arrays["free_indices"]) is not dict:
                fail("type", "$/result/diagnostics/resolution_arrays/free_indices", "Free indices must be null or a member reference")
            free_descriptor = member_by_name.get(arrays["free_indices"].get("member"))
            if free_descriptor is None or free_descriptor["dtype"] != "int64" or free_descriptor["unit"] != "index" or len(free_descriptor["shape"]) != 1:
                fail("type", "$/result/diagnostics/resolution_arrays/free_indices", "Free-index descriptor is invalid")
            free_shape = tuple(free_descriptor["shape"])
            free = _result_array(arrays["free_indices"], "$/result/diagnostics/resolution_arrays/free_indices",
                                 member_by_name, payloads, dtype="int64", unit="index", shape=free_shape)
        f = len(free)
        if (f > a or np.any(free < 0) or np.any(free >= a) or np.any(np.diff(free) <= 0)
                or (f == 0) != (arrays["free_indices"] is None)):
            fail("type", "$/result/diagnostics/resolution_arrays/free_indices", "Free indices must be increasing original active-column indices")
        expected_free = np.flatnonzero((chi > lower) & (chi < upper))
        if not np.array_equal(free, expected_free):
            fail("type", "$/result/diagnostics/resolution_arrays/free_indices", "Free face must match the physical model and declared bounds")
        point = _result_array(arrays["point_spread"], "$/result/diagnostics/resolution_arrays/point_spread",
                              member_by_name, payloads, dtype="float64", unit="1", shape=(a, k))
        for optional_name, expected_shape in (("diagonal", (a,)), ("matrix", (a, a)), ("singular_values", (f,))):
            reference = arrays[optional_name]
            required = a <= 64 and (optional_name != "singular_values" or f > 0)
            if reference is None:
                if required:
                    fail("type", "$/result/diagnostics/resolution_arrays/" + optional_name, "Small-problem resolution array is required")
            else:
                if not required:
                    fail("resource", "$/result/diagnostics/resolution_arrays/" + optional_name, "Dense resolution array exceeds the A<=64 limit")
                unit = "1"
                dtype = "float64"
                _result_array(reference, "$/result/diagnostics/resolution_arrays/" + optional_name,
                              member_by_name, payloads, dtype=dtype, unit=unit, shape=expected_shape)
        if f == 0 and (np.any(point != 0)
                       or any(arrays[name] is not None and np.any(decode_array_member(
                           member_by_name[arrays[name]["member"]], payloads[arrays[name]["member"]]) != 0)
                              for name in ("diagonal", "matrix"))):
            fail("type", "$/result/diagnostics/resolution_arrays", "All-bound resolution arrays must be zero")
        if f and not set(free.tolist()).issuperset(set(range(a))):
            locked = np.setdiff1d(np.arange(a, dtype=np.int64), free, assume_unique=True)
            if len(locked) and np.any(point[locked] != 0):
                fail("type", "$/result/diagnostics/resolution_arrays/point_spread", "Bound-locked rows must have zero local point spread")
    resources = diagnostics["resources"]
    if resources is not None:
        keys(resources, "wall_s cpu_s peak_rss_bytes peak_private_bytes scratch_bytes", "$/result/diagnostics/resources")
        for key in ("wall_s", "cpu_s"):
            _exact_real(resources[key], "$/result/diagnostics/resources/" + key)
        for key in ("peak_rss_bytes", "peak_private_bytes", "scratch_bytes"):
            _exact_int(resources[key], "$/result/diagnostics/resources/" + key)


def validate_bundle_container(manifest, payloads):
    """Validate the bounded envelope, request semantics, and result consistency.

    A complete result is checked against its request, arrays, partitions, and
    recomputed metrics. This does not rerun the optimizer or certify the method.
    """
    if type(manifest) is not dict:
        fail("type", "$", "Bundle manifest object required")
    keys(manifest, "schema result request_metadata original members generation_sha256", "$")
    if manifest["schema"] != "magnetic-survey-bundle-1":
        fail("enum", "$/schema", "Unsupported magnetic bundle schema")
    keys(manifest["result"], "schema status identity inventory partition candidates selected model prediction metrics history diagnostics claims", "$/result")
    keys(manifest["request_metadata"], "schema source frame inducing_field acquisition processing geometry observations noise prior policy intent", "$/request_metadata")
    keys(manifest["original"], "sha256 bytes scope rights included", "$/original")
    source = manifest["request_metadata"]["source"]
    keys(source, "id kind original_sha256 original_bytes provider_url rights scope citation", "$/request_metadata/source")
    original = manifest["original"]
    if (type(original["sha256"]) is not str or not _SHA256.fullmatch(original["sha256"])
            or type(original["bytes"]) is not int or original["bytes"] < 1
            or type(original["scope"]) is not str
            or original["scope"] not in {"complete_acquisition", "declared_subset"}
            or type(original["rights"]) is not str
            or original["rights"] not in {"private_user_supplied", "provider_link_only", "redistribution_permitted", "unresolved"}
            or original["included"] is not False):
        fail("type", "$/original", "Closed original-byte reference required; raw inclusion is forbidden")
    if (original["sha256"] != source["original_sha256"]
            or original["bytes"] != source["original_bytes"]
            or original["scope"] != source["scope"] or original["rights"] != source["rights"]):
        fail("hash", "$/original", "Original reference differs from validated request metadata")
    result = manifest["result"]
    if result["schema"] != "magnetic-survey-result-1":
        fail("enum", "$/result/schema", "Unsupported magnetic result schema")
    if type(result["status"]) is not str or result["status"] not in {"complete", "failed", "ineligible"}:
        fail("enum", "$/result/status", "Unsupported result status")
    claims = result["claims"]
    keys(claims, "full_method_accepted field_source_verified geology_truth_known online_admitted", "$/result/claims")
    if any(value is not False for value in claims.values()):
        fail("type", "$/result/claims", "Unaccepted result claims must all remain false")
    history = result["history"]
    keys(history, "codec index numeric model_hash_words", "$/result/history")
    if history["codec"] != "magnetic-history-table-1":
        fail("enum", "$/result/history/codec", "Unsupported lossless history codec")
    history_members = [history[key] for key in ("index", "numeric", "model_hash_words")]
    if any(type(reference) is not dict or set(reference) != {"member"} for reference in history_members):
        fail("type", "$/result/history", "History arrays must be exact member references")

    members = manifest["members"]
    if type(members) is not list or not 1 <= len(members) <= MAX_BUNDLE_MEMBERS:
        fail("count", "$/members", "Bundle requires one to 64 array members")
    if type(payloads) is not dict:
        fail("type", "$/members", "Member payload mapping required")
    member_by_name = {}
    for member in members:
        if type(member) is not dict:
            fail("type", "$/members", "Member descriptor object required")
        name = member.get("name")
        if name in member_by_name:
            fail("type", "$/members", "Duplicate member name")
        member_by_name[name] = member
    if set(payloads) != set(member_by_name):
        fail("count", "$/members", "Payload inventory differs from the manifest")

    references = {}
    _bundle_member_refs(result, references, "$/result")
    _bundle_member_refs(manifest["request_metadata"], references, "$/request_metadata")
    if set(references) != set(member_by_name) or any(len(paths) != 1 for paths in references.values()):
        fail("count", "$/members", "Each member must be referenced exactly once, with no unused members")
    if any(reference["member"] not in member_by_name for reference in history_members):
        fail("count", "$/result/history", "History reference is absent from member table")

    total_bytes = 0
    member_specs = []
    for name, member in member_by_name.items():
        empty_history = name in {_HISTORY_INDEX_MEMBER, _HISTORY_NUMERIC_MEMBER, _HISTORY_HASH_MEMBER}
        metadata = _array_member_metadata(member, history_empty=empty_history, empty_allowed=name in _EMPTY_RESULT_MEMBERS)
        raw = payloads[name]
        if type(raw) is not bytes or len(raw) != member["bytes"]:
            fail("count", "$/members/" + str(name), "Exact immutable member bytes required")
        total_bytes += len(raw)
        if total_bytes > MAX_BUNDLE_BYTES:
            fail("resource", "$/members", "Bundle member bytes exceed 128 MiB")
        member_specs.append((name, member, raw, empty_history, metadata))
    unsigned = dict(manifest)
    generation = unsigned.pop("generation_sha256")
    if type(generation) is not str or not _SHA256.fullmatch(generation) or generation != digest(unsigned):
        fail("hash", "$/generation_sha256", "Canonical bundle generation identity mismatch")
    encoded_manifest = canonical(manifest)
    if len(encoded_manifest) > MAX_MANIFEST_BYTES:
        fail("resource", "$", "Bundle manifest exceeds 1 MiB")
    if total_bytes + len(encoded_manifest) > MAX_BUNDLE_BYTES:
        fail("resource", "$", "Complete bundle exceeds 128 MiB")
    for member_name, member, raw, empty_history, _metadata in member_specs:
        decode_array_member(
            member,
            raw,
            _history_empty=empty_history,
            _empty_allowed=member_name in _EMPTY_RESULT_MEMBERS,
        )
    request_raw = _validate_request_metadata(manifest["request_metadata"], member_by_name, payloads)
    history_payloads = {reference["member"]: payloads[reference["member"]]
                        for reference in history_members}
    decode_history_table([member_by_name[reference["member"]] for reference in history_members],
                         history_payloads, result["candidates"])
    if result["status"] == "complete":
        _validate_complete_result(result, request_raw, member_by_name, payloads)
    return {"generation_sha256": generation, "manifest_bytes": len(encoded_manifest),
            "member_bytes": total_bytes, "members": len(members)}


def _bundle_regular_file(path, maximum):
    if path.is_symlink():
        fail("durability", "$", "Symlink bundle file forbidden")
    try:
        with path.open("rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
                fail("resource", "$", "Regular bounded bundle file required")
            raw = stream.read(maximum + 1)
    except OSError:
        fail("durability", "$", "Bundle file could not be read")
    if len(raw) != info.st_size:
        fail("durability", "$", "Bundle file changed during read")
    return raw


def _read_bundle_generation(root, generation):
    directory = root / "generations" / generation
    if directory.is_symlink() or not directory.is_dir():
        fail("durability", "$", "Local bundle generation directory required")
    manifest_raw = _bundle_regular_file(directory / "manifest.json", MAX_MANIFEST_BYTES)
    lexer = _Lexer(manifest_raw, max_bytes=MAX_MANIFEST_BYTES, max_string=MAX_MANIFEST_BYTES,
                   max_strings=MAX_MANIFEST_BYTES, max_tokens=500000, defer=False)
    manifest = lexer.document()
    if type(manifest) is not dict or type(manifest.get("members")) is not list:
        fail("type", "$", "Closed bundle manifest required")
    if len(manifest["members"]) > MAX_BUNDLE_MEMBERS:
        fail("count", "$/members", "Bundle member cap exceeded")
    payloads = {}
    for member in manifest["members"]:
        if type(member) is not dict or type(member.get("name")) is not str:
            fail("type", "$/members", "Member descriptor required")
        name = member["name"]
        if name in payloads:
            fail("type", "$/members", "Duplicate member name")
        _array_member_metadata(member,
                               history_empty=name in {_HISTORY_INDEX_MEMBER, _HISTORY_NUMERIC_MEMBER, _HISTORY_HASH_MEMBER},
                               empty_allowed=name in _EMPTY_RESULT_MEMBERS)
        payloads[name] = _bundle_regular_file(directory / name, MAX_ARRAY_MEMBER_BYTES)
    expected_files = {"manifest.json", *payloads}
    try:
        if {item.name for item in directory.iterdir()} != expected_files:
            fail("type", "$/members", "Generation directory contains unlisted files")
    except OSError:
        fail("durability", "$", "Bundle generation inventory could not be read")
    validate_bundle_container(manifest, payloads)
    return manifest, payloads


def read_bundle_generation(base_directory):
    """Read and validate the generation selected by the local atomic pointer."""
    root = Path(base_directory)
    if root.is_symlink() or not root.is_dir():
        fail("durability", "$", "Existing local bundle root directory required")
    pointer_raw = _bundle_regular_file(root / "CURRENT.json", 1024)
    lexer = _Lexer(pointer_raw, max_bytes=1024, max_string=256, max_strings=1024,
                   max_tokens=32, defer=False)
    pointer = lexer.document()
    keys(pointer, "schema generation generation_sha256", "$/pointer")
    if (pointer["schema"] != "magnetic-bundle-pointer-1"
            or type(pointer["generation"]) is not str
            or re.fullmatch(r"g-[0-9a-f]{32}", pointer["generation"], re.ASCII) is None
            or type(pointer["generation_sha256"]) is not str
            or not _SHA256.fullmatch(pointer["generation_sha256"])):
        fail("type", "$/pointer", "Closed local generation pointer required")
    manifest, payloads = _read_bundle_generation(root, pointer["generation"])
    if manifest["generation_sha256"] != pointer["generation_sha256"]:
        fail("hash", "$/pointer", "Pointer and generation identities differ")
    return manifest, payloads


def _project_validated_result_view(manifest, payloads, report):
    """Project a fully verified local result bundle into a browser inspection document.

    The projection preserves scientific values and source identity while using a
    distinct local-bundle schema. It does not create owner/job UUIDs, attest the
    producer, or upgrade any of the bundle's false acceptance claims.
    """
    import numpy as np

    result = manifest["result"]
    if result["status"] != "complete":
        fail("type", "$/result/status", "Only a complete result can be projected")
    member_by_name = {member["name"]: member for member in manifest["members"]}

    def array(reference, path):
        if type(reference) is not dict or set(reference) != {"member"}:
            fail("type", path, "Typed result member reference required")
        name = reference["member"]
        if name not in member_by_name or name not in payloads:
            fail("count", path, "Result member is missing")
        member = member_by_name[name]
        decoded = decode_array_member(member, payloads[name])
        if decoded.dtype == np.dtype(np.float64):
            raw = np.asarray(decoded, dtype="<f8", order="C").tobytes()
            dtype = "float64"
        elif decoded.dtype == np.dtype(np.int64):
            raw = np.asarray(decoded, dtype="<i8", order="C").tobytes()
            dtype = "int64"
        elif decoded.dtype == np.dtype(np.bool_):
            raw = np.asarray(decoded, dtype=np.bool_, order="C").tobytes()
            dtype = "bool"
        else:
            fail("type", path, "Unsupported result member dtype")
        return {"dtype": dtype, "shape": list(decoded.shape), "data": decoded.reshape(-1).tolist(),
                "sha256": hashlib.sha256(raw).hexdigest()}

    request_raw = _validate_request_metadata(
        manifest["request_metadata"], member_by_name, payloads,
    )
    handle = parse_request(request_raw)
    request = json.loads(request_raw)
    handle.metadata()  # Enforce the parsed request's physical contract before projection.
    inventory = result["inventory"]
    partition = result["partition"]
    prediction = result["prediction"]
    usable = array(inventory["usable"], "$/result/inventory/usable")["data"]
    receivers = array(inventory["receivers_m"], "$/result/inventory/receivers_m")["data"]
    outer_rows = set(array(partition["outer_rows"], "$/result/partition/outer_rows")["data"])
    observed_descriptor = request["observations"]["values"]
    component_count = len(prediction["components"])
    observed = np.asarray(observed_descriptor["data"], dtype=np.float64).reshape(-1, component_count)
    predicted_rows = array(prediction["rows"], "$/result/prediction/rows")["data"]
    predicted_values = array(prediction["values_nT"], "$/result/prediction/values_nT")["data"]
    residual_values = array(prediction["residual_nT"], "$/result/prediction/residual_nT")["data"]
    predicted_values = np.asarray(predicted_values, dtype=np.float64).reshape(-1, component_count)
    residual_values = np.asarray(residual_values, dtype=np.float64).reshape(-1, component_count)
    value_by_row = {int(row): (predicted_values[i].tolist(), residual_values[i].tolist())
                    for i, row in enumerate(predicted_rows)}
    row_ids, group_ids = inventory["row_ids"], inventory["group_ids"]
    reasons = inventory["qc_reason"]
    rows = []
    for index, point in enumerate(np.asarray(receivers, dtype=np.float64).reshape(-1, 3)):
        usable_row = bool(usable[index])
        pair = value_by_row.get(index)
        rows.append({
            "row": index, "row_id": row_ids[index], "group_id": group_ids[index],
            "xyz_m": point.tolist(), "usable": usable_row,
            "qc_reason": reasons[index], "role": "outer" if index in outer_rows else "development",
            "observed_nT": observed[index].tolist(),
            "predicted_nT": pair[0] if usable_row and pair else None,
            "residual_nT": pair[1] if usable_row and pair else None,
        })

    mesh = request["geometry"]["mesh"]
    history = decode_history_table(
        [member_by_name[reference["member"]]
         for reference in (result["history"]["index"], result["history"]["numeric"],
                           result["history"]["model_hash_words"])],
        {reference["member"]: payloads[reference["member"]]
         for reference in (result["history"]["index"], result["history"]["numeric"],
                           result["history"]["model_hash_words"])},
        result["candidates"],
    )
    identity = result["identity"]
    diagnostics = dict(result["diagnostics"])
    if diagnostics["resolution_kind"] == "local_fixed_objective":
        projected = {}
        for name, reference in diagnostics["resolution_arrays"].items():
            if reference is None:
                projected[name] = None
            else:
                descriptor = array(reference, "$/result/diagnostics/resolution_arrays/" + name)
                descriptor["shape"] = [len(descriptor["data"])]
                projected[name] = descriptor
        diagnostics["resolution_arrays"] = projected
    sensitivity = None
    if diagnostics["resolution_kind"] == "local_fixed_objective":
        # Use only development rows, at the frozen final physical model. The
        # physical Jacobian is with respect to chi, not the scaled solver q.
        from time import monotonic
        from magnetic_inverse import build_operator
        from magnetic_fit_assembly import read_selected_likelihood
        from magnetic_likelihood import GaussianWhitener
        from magnetic_quantity import CHI_SCALE_SI
        from magnetic_survey import plan_geometry
        from magnetic_resolution import sensitivity_norms
        # The final fit excludes both outer observations and their buffer.
        development = tuple(plan_geometry(handle)["final_refit_rows"]["data"])
        operator = build_operator(request_raw, development, deadline=monotonic() + 120.)
        chi = np.asarray(array(result["model"]["chi_si"], "$/result/model/chi_si")["data"], dtype=np.float64)
        jac = operator.evaluate(chi / CHI_SCALE_SI)["jacobian_nT_per_q"]
        flat = tuple(i * component_count + c for i in development for c in range(component_count))
        doc, _, noise = read_selected_likelihood(handle, flat, result["identity"]["seal_sha256"])
        white = GaussianWhitener(doc["noise"]["kind"], noise, np.arange(len(flat), dtype=np.int64))
        def vector_descriptor(values):
            values = np.asarray(values, dtype="<f8", order="C")
            if values.shape != chi.shape or not np.isfinite(values).all():
                fail("type", "$/sensitivity", "Finite active-cell sensitivity required")
            return {"dtype": "float64", "shape": list(values.shape), "data": values.tolist(),
                    "sha256": hashlib.sha256(values.tobytes()).hexdigest()}
        physical_norm, weighted_norm = sensitivity_norms(jac, white, CHI_SCALE_SI)
        sensitivity = {"kind": "development_column_l2",
                       "physical_nT_per_si": vector_descriptor(physical_norm),
                       "whitened_per_si": vector_descriptor(weighted_norm)}
    return {
        "schema": "magnetic-local-result-view-2",
        "source": {"id": request["source"]["id"], "original_sha256": manifest["original"]["sha256"],
                   "original_bytes": manifest["original"]["bytes"], "scope": manifest["original"]["scope"],
                   "rights": manifest["original"]["rights"]},
        "generation_sha256": report["generation_sha256"],
        "configuration_sha256": identity["configuration_sha256"],
        "quantity": prediction["quantity"], "components": prediction["components"],
        "coordinate_frame": request["frame"], "rows": rows,
        "mesh": {
            "origin_m": {"dtype": "float64", "shape": mesh["origin_m"]["shape"], "data": mesh["origin_m"]["data"],
                         "sha256": hashlib.sha256(np.asarray(mesh["origin_m"]["data"], dtype="<f8").tobytes()).hexdigest()},
            "widths_x_m": {"dtype": "float64", "shape": mesh["widths_x_m"]["shape"], "data": mesh["widths_x_m"]["data"],
                           "sha256": hashlib.sha256(np.asarray(mesh["widths_x_m"]["data"], dtype="<f8").tobytes()).hexdigest()},
            "widths_y_m": {"dtype": "float64", "shape": mesh["widths_y_m"]["shape"], "data": mesh["widths_y_m"]["data"],
                           "sha256": hashlib.sha256(np.asarray(mesh["widths_y_m"]["data"], dtype="<f8").tobytes()).hexdigest()},
            "widths_z_m": {"dtype": "float64", "shape": mesh["widths_z_m"]["shape"], "data": mesh["widths_z_m"]["data"],
                           "sha256": hashlib.sha256(np.asarray(mesh["widths_z_m"]["data"], dtype="<f8").tobytes()).hexdigest()},
            "active": {"dtype": "bool", "shape": mesh["active"]["shape"], "data": mesh["active"]["data"],
                       "sha256": hashlib.sha256(np.asarray(mesh["active"]["data"], dtype=np.bool_).tobytes()).hexdigest()},
        },
        "model": {"chi_si": array(result["model"]["chi_si"], "$/result/model/chi_si"),
                  "active_indices": array(result["model"]["active_indices"], "$/result/model/active_indices"),
                  "mesh_sha256": result["model"]["mesh_sha256"], "sha256": result["model"]["sha256"]},
        "selected": result["selected"], "candidates": result["candidates"],
        "metrics": result["metrics"], "history": history,
        "diagnostics": diagnostics, "claims": result["claims"],
        "provenance": {"seal_sha256": identity["seal_sha256"],
                       "source_record_sha256": identity["source_record_sha256"],
                       "observations_sha256": identity["observations_sha256"],
                       "noise_sha256": identity["noise_sha256"],
                       "optimizer_source": identity["optimizer_source"],
                       "engine_epoch": identity["engine_epoch"]},
        "sensitivity": sensitivity,
        "sensitivity_reason": ("L2 column norms of the development-only Jacobian at the final model."
                               if sensitivity else "No local fixed-objective diagnostic is available."),
        "resolution_interpretation": ("Local fixed-objective free-face resolution; not posterior covariance."
            if diagnostics["resolution_kind"] == "local_fixed_objective" else
            "No resolution result is present in the verified bundle."),
    }


def build_local_result_view(manifest, payloads):
    """Validate a complete bundle once and return its local browser projection."""
    report = validate_bundle_container(manifest, payloads)
    view = _project_validated_result_view(manifest, payloads, report)
    if len(canonical(view)) > MAX_LOCAL_VIEW_BYTES:
        fail("resource", "$", "Local result view exceeds its 64 MiB export limit")
    return view


def read_local_result_view(base_directory):
    """Read the selected immutable generation and project it after one full validation."""
    root = Path(base_directory)
    if root.is_symlink() or not root.is_dir():
        fail("durability", "$", "Existing local bundle root directory required")
    pointer_raw = _bundle_regular_file(root / "CURRENT.json", 1024)
    lexer = _Lexer(pointer_raw, max_bytes=1024, max_string=256, max_strings=1024,
                   max_tokens=32, defer=False)
    pointer = lexer.document()
    keys(pointer, "schema generation generation_sha256", "$/pointer")
    if (pointer["schema"] != "magnetic-bundle-pointer-1"
            or type(pointer["generation"]) is not str
            or re.fullmatch(r"g-[0-9a-f]{32}", pointer["generation"], re.ASCII) is None
            or type(pointer["generation_sha256"]) is not str
            or not _SHA256.fullmatch(pointer["generation_sha256"])):
        fail("type", "$/pointer", "Closed local generation pointer required")
    manifest, payloads = _read_bundle_generation(root, pointer["generation"])
    if manifest["generation_sha256"] != pointer["generation_sha256"]:
        fail("hash", "$/pointer", "Pointer and generation identities differ")
    view = _project_validated_result_view(
        manifest, payloads, {"generation_sha256": manifest["generation_sha256"]},
    )
    if len(canonical(view)) > MAX_LOCAL_VIEW_BYTES:
        fail("resource", "$", "Local result view exceeds its 64 MiB export limit")
    return view


def write_bundle_generation(base_directory, manifest, payloads):
    """Publish one verified local bundle by same-volume atomic pointer replace.

    Directory durability semantics are filesystem-specific and not inferred from
    successful file fsync or atomic replacement.
    """
    report = validate_bundle_container(manifest, payloads)
    root = Path(base_directory)
    if root.exists() and (root.is_symlink() or not root.is_dir()):
        fail("durability", "$", "Bundle root must be a real directory")
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink():
        fail("durability", "$", "Symlink bundle root forbidden")
    generations = root / "generations"
    if generations.exists() and (generations.is_symlink() or not generations.is_dir()):
        fail("durability", "$", "Generation store must be a real directory")
    generations.mkdir(exist_ok=True)
    current = root / "CURRENT.json"
    if current.is_symlink() or (current.exists() and not current.is_file()):
        fail("durability", "$", "Current bundle pointer must be a regular file")
    generation = "g-" + uuid.uuid4().hex
    directory = generations / generation
    directory.mkdir(exist_ok=False)
    try:
        for member in manifest["members"]:
            name = member["name"]
            path = directory / name
            with path.open("xb") as stream:
                stream.write(payloads[name])
                stream.flush()
                os.fsync(stream.fileno())
        manifest_raw = canonical(manifest)
        with (directory / "manifest.json").open("xb") as stream:
            stream.write(manifest_raw)
            stream.flush()
            os.fsync(stream.fileno())
        stored, _ = _read_bundle_generation(root, generation)
        if stored["generation_sha256"] != report["generation_sha256"]:
            fail("durability", "$", "Generation readback identity differs")
        pointer = canonical({"schema": "magnetic-bundle-pointer-1", "generation": generation,
                             "generation_sha256": report["generation_sha256"]})
        temporary = root / ("CURRENT." + uuid.uuid4().hex + ".tmp")
        with temporary.open("xb") as stream:
            stream.write(pointer)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, current)
    except BaseException:
        # Do not modify the currently selected generation on any pre-swap error.
        # A crash may leave an unreferenced directory; readers never select it.
        raise
    return {**report, "generation": generation}


def export_geometry(handle):
    if type(handle) is not SurveyHandle:
        fail("type", "$", "Closed parsed byte handle required")
    raw = handle._export_bytes()
    doc = dict(schema="magnetic-geometry-export-1", request_sha256=hashlib.sha256(raw).hexdigest(),
               request_bytes=len(raw), request=raw.decode("utf-8"), plan=plan_geometry(handle))
    doc["generation_sha256"] = digest(doc)
    out = canonical(doc)
    if len(out) > MAX_EXPORT_BYTES:
        fail("resource", "$", "Geometry export byte capacity exceeded")
    return out


def import_geometry(raw):
    # A bounded outer document contains a single bounded request UTF8 string.
    # Root depth includes the plan, whose descriptor data remain bounded lists.
    lexer = _Lexer(raw, max_bytes=MAX_EXPORT_BYTES, max_string=8388608,
                   max_strings=MAX_EXPORT_BYTES, max_tokens=500000, defer=False)
    doc = lexer.document()
    keys(doc, "schema request_sha256 request_bytes request plan generation_sha256", "$")
    if doc["schema"] != "magnetic-geometry-export-1" or type(doc["request"]) is not str:
        fail("type", "$", "Closed geometry export required")
    generation = doc.pop("generation_sha256")
    if generation != digest(doc):
        fail("hash", "$", "Geometry generation identity mismatch")
    request = doc["request"].encode("utf-8")
    if type(doc["request_bytes"]) is not int or doc["request_bytes"] != len(request):
        fail("count", "$", "Request byte count mismatch")
    if doc["request_sha256"] != hashlib.sha256(request).hexdigest():
        fail("hash", "$", "Original request identity mismatch")
    expected = plan_geometry(parse_request(request))
    # Canonical comparison preserves numeric types/negative zero, unlike ==.
    if canonical(doc["plan"]) != canonical(expected):
        fail("hash", "$/plan", "Recomputed geometry plan mismatch")
    return expected


def write_geometry(path, handle):
    """Create only a new explicit local export; no provider reads or overwrite."""
    target = Path(path)
    raw = export_geometry(handle)
    created = False
    try:
        with target.open("xb") as stream:
            created = True
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        imported = read_geometry(target)
        if canonical(imported) != canonical(plan_geometry(handle)):
            fail("durability", "$", "Export readback differs")
    except BaseException:
        if created:
            # Only the exact newly created target, never a parent or prior file.
            target.unlink(missing_ok=True)
        raise


def read_geometry(path):
    target = Path(path)
    if target.is_symlink():
        fail("durability", "$", "Symlink export forbidden")
    with target.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            fail("durability", "$", "Regular local export file required")
        if info.st_size > MAX_EXPORT_BYTES:
            fail("resource", "$", "Geometry export byte capacity exceeded")
        raw = stream.read(MAX_EXPORT_BYTES+1)
    return import_geometry(raw)
