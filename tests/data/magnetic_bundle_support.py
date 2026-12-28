"""Small envelope fixtures for local magnetic bundle container controls."""

import magnetic_survey_bundle as bundle
from magnetic_survey_json import digest
from magnetic_survey_support import encode, request as protocol_request


def make_candidates():
    betas = (0.0001, 0.001, 0.01, 0.1, 1., 10., 100., 1000.)
    return [{"id": f"candidate-{i:02d}", "beta": beta,
             "penalty": penalty, "folds": [], "status": "failed", "score": None}
            for i, (beta, penalty) in enumerate(
                (value, penalty) for value in betas for penalty in ("l2", "sparse_smallness"))]


def make_manifest(intent="local_calibrate", status="failed", *, request_document=None):
    candidates = make_candidates()
    history_members, history_payloads = bundle.encode_history_table([], candidates)
    request_metadata, request_members, request_payloads = bundle.encode_request_metadata(
        encode(protocol_request() if request_document is None else request_document))
    payloads = {**history_payloads, **request_payloads}
    members = history_members + request_members
    names = [member["name"] for member in history_members]
    result = {
        "schema": "magnetic-survey-result-1", "status": status,
        "identity": None, "inventory": None, "partition": None,
        "candidates": candidates, "selected": None, "model": None,
        "prediction": None, "metrics": None,
        "history": {"codec": "magnetic-history-table-1",
                    "index": {"member": names[0]},
                    "numeric": {"member": names[1]},
                    "model_hash_words": {"member": names[2]}},
        "diagnostics": None,
        "claims": {"full_method_accepted": False, "field_source_verified": False,
                   "geology_truth_known": False, "online_admitted": False},
    }
    request_metadata["intent"] = intent
    source = request_metadata["source"]
    manifest = {"schema": "magnetic-survey-bundle-1", "result": result,
                "request_metadata": request_metadata,
                "original": {"sha256": source["original_sha256"], "bytes": source["original_bytes"],
                             "scope": source["scope"], "rights": source["rights"],
                             "included": False},
                "members": members}
    manifest["generation_sha256"] = digest(manifest)
    return manifest, payloads


def make_complete_schema_fixture(*, sparse_selected=False, small_mesh=False):
    """Build a consistency fixture, not solver output or scientific evidence."""
    import numpy as np
    import magnetic_survey_bundle as bundle
    from magnetic_survey import plan_geometry
    from magnetic_survey_json import canonical, parse_request
    from magnetic_survey_support import descriptor

    request_doc = protocol_request()
    if small_mesh:
        mesh = request_doc["geometry"]["mesh"]
        for axis, widths in (("x", [200, 200]), ("y", [600, 600]), ("z", [150, 250])):
            mesh[f"widths_{axis}_m"] = descriptor("float64", [2], widths)
        mesh["active"] = descriptor("bool", [8], [True] * 8)
        for key, value in (("lower_si", 0.), ("upper_si", .1), ("start_si", 0.), ("reference_si", 0.)):
            request_doc["prior"][key] = descriptor("float64", [8], [value] * 8)
    request_raw = encode(request_doc)
    plan = plan_geometry(parse_request(request_raw))
    manifest, payloads = make_manifest("local_calibrate", "complete", request_document=request_doc)
    result = manifest["result"]
    candidates = make_candidates()
    for candidate in candidates:
        if candidate["id"] == "candidate-00" or (sparse_selected and candidate["id"] == "candidate-01"):
            candidate["status"] = "complete"
            candidate["folds"] = [{
                "fold": fold, "status": "converged", "reason": None,
                "n_rows": len(plan["partition"]["folds"][fold]["validation_rows"]["data"]),
                "n_components": 3 * len(plan["partition"]["folds"][fold]["validation_rows"]["data"]),
                "phi_d": (3. * len(plan["partition"]["folds"][fold]["validation_rows"]["data"])
                          if sparse_selected and candidate["id"] == "candidate-00" else 0.),
                "rms_nT": 0., "normalized_rms": 0.,
                "kkt_inf": 0., "model_sha256": "b" * 64,
            } for fold in range(3)]
            candidate["score"] = 1. if sparse_selected and candidate["id"] == "candidate-00" else 0.
        else:
            candidate["folds"] = [{
                "fold": fold, "status": "failed", "reason": "not_selected_in_schema_fixture",
                "n_rows": 0, "n_components": 0, "phi_d": None, "rms_nT": None,
                "normalized_rms": None, "kkt_inf": None, "model_sha256": None,
            } for fold in range(3)]
    result["identity"] = {
        **plan["identity"], "engine_epoch": "schema-fixture-only",
        "optimizer_source": "c" * 64,
    }
    members = list(manifest["members"])

    def add(name, array, unit, *, empty=False):
        array = np.asarray(array)
        descriptor, raw = bundle.encode_array_member(array, name=name, unit=unit, _empty_allowed=empty)
        members.append(descriptor)
        payloads[name] = raw
        return {"member": name}

    inv = plan["inventory"]
    result["inventory"] = {
        "row_ids": inv["row_ids"], "group_ids": inv["group_ids"],
        "usable": add("result-inventory-usable.npy", np.asarray(inv["usable"]["data"], dtype=np.bool_), "bool"),
        "qc_reason": inv["qc_reason"],
        "receivers_m": add("result-inventory-receivers.npy", np.asarray(inv["receivers_m"]["data"], dtype=np.float64).reshape(-1, 3), "m"),
    }
    partition = plan["partition"]
    result["partition"] = {
        "unit_ids": partition["unit_ids"],
        "outer_rows": add("result-partition-outer.npy", np.asarray(partition["outer_rows"]["data"], dtype=np.int64), "index"),
        "development_rows": add("result-partition-development.npy", np.asarray(partition["development_rows"]["data"], dtype=np.int64), "index"),
        "folds": [{name: add(f"result-fold-{fold}-{name.replace('_rows','')}.npy",
                             np.asarray(item[name]["data"], dtype=np.int64), "index",
                             empty=name == "buffered_rows")
                   for name in ("fit_rows", "validation_rows", "buffered_rows")}
                  for fold, item in enumerate(partition["folds"])],
        "sha256": partition["sha256"],
    }
    result["candidates"] = candidates
    result["selected"] = "candidate-01" if sparse_selected else "candidate-00"
    a = plan["preflight"]["active_cells"]
    chi = np.zeros(a, dtype=np.float64)
    mesh_sha = bundle.hashlib.sha256(canonical(request_doc["geometry"]["mesh"])).hexdigest()
    model_sha = bundle.hashlib.sha256(np.asarray(chi, dtype="<f8").tobytes()).hexdigest()
    mesh_active = np.asarray(request_doc["geometry"]["mesh"]["active"]["data"], dtype=np.bool_)
    result["model"] = {
        "chi_si": add("result-model-chi.npy", chi, "SI"),
        "active_indices": add("result-model-active.npy", np.flatnonzero(mesh_active).astype(np.int64), "index"),
        "mesh_sha256": mesh_sha, "sha256": model_sha,
    }
    usable_rows = np.flatnonzero(np.asarray(inv["usable"]["data"], dtype=np.bool_)).astype(np.int64)
    obs = np.asarray(request_doc["observations"]["values"]["data"], dtype=np.float64).reshape(-1, 3)
    zeros = np.zeros((len(usable_rows), 3), dtype=np.float64)
    result["prediction"] = {
        "quantity": "secondary_enu_nT", "components": ["E", "N", "U"],
        "rows": add("result-prediction-rows.npy", usable_rows, "index"),
        "values_nT": add("result-prediction-values.npy", zeros, "nT"),
        "residual_nT": add("result-prediction-residual.npy", obs[usable_rows] - zeros, "nT"),
    }
    metric = lambda rows: {"n_rows": len(rows), "n_components": 3 * len(rows),
                           "phi_d": 0., "rms_nT": 0., "normalized_rms": 0.}
    result["metrics"] = {
        "development": metric(partition["development_rows"]["data"]),
        "outer": metric(partition["outer_rows"]["data"]),
        "l2_baseline": "candidate-00", "sparse_comparison": "candidate-01" if sparse_selected else None,
    }
    result["history"] = {"codec": "magnetic-history-table-1",
                         "index": {"member": "history-index.npy"},
                         "numeric": {"member": "history-numeric.npy"},
                         "model_hash_words": {"member": "history-model-hash-words.npy"}}
    result["diagnostics"] = {"reason": None, "resolution_kind": "none",
                             "resolution_arrays": None, "resources": None}
    result["claims"] = {"full_method_accepted": False, "field_source_verified": False,
                         "geology_truth_known": False, "online_admitted": False}
    history = ([{"candidate": "candidate-01", "fold": -1, "phase": "irls_fixed",
                 "outer_iteration": 1, "inner_iteration": 1, "beta": candidates[1]["beta"],
                 "epsilon_q": .001, "phi_d": 0., "phi_regularizer": 0., "objective": 0.,
                 "kkt_inf": 0., "model_sha256": model_sha, "status": "converged"}]
               if sparse_selected else [])
    history_members, history_payloads = bundle.encode_history_table(history, candidates)
    members = [member for member in members if member["name"] not in {
        "history-index.npy", "history-numeric.npy", "history-model-hash-words.npy"}]
    members.extend(history_members)
    payloads.update(history_payloads)
    manifest["members"] = members
    manifest.pop("generation_sha256")
    manifest["generation_sha256"] = digest(manifest)
    return manifest, payloads
