"""Resumable local magnetic workflow using the existing verified stage commands."""
import hashlib
import json
from pathlib import Path


def run_local(raw, request, original, output, wall_seconds, root, stage):
    from run_magnetic_survey import _data_path
    from magnetic_survey_json import parse_request
    from magnetic_survey import plan_geometry
    from magnetic_survey_bundle import read_local_result_view, canonical
    import magnetic_exact_outer
    import magnetic_outer_evaluation
    import magnetic_final_refit as storage

    output = _data_path(output, root, must_exist=False)
    output.mkdir(parents=True, exist_ok=True)
    matrix = output / "matrix"
    handle = parse_request(raw)
    plan = plan_geometry(handle)
    exact = handle.metadata()["processing"]["quantity"] == "exact_total_anomaly_nT"
    if matrix.is_symlink():
        raise ValueError("matrix: symlink forbidden")
    if not (matrix / "matrix.json").is_file():
        stage("calibrate", ("--request", request, "--original", original, "--output-dir", output,
                            "--wall-seconds", wall_seconds))
    document = json.loads((matrix / "matrix.json").read_bytes())
    selected = document["selected"]
    if not isinstance(selected, str) or not selected.replace("-", "").isalnum():
        raise ValueError("matrix: invalid selected candidate")
    freeze = matrix / f"final-refit-{selected}.json"
    if not freeze.exists():
        if exact:
            import magnetic_newton_freeze
            magnetic_newton_freeze.freeze_exact(raw, matrix, freeze, wall_seconds=wall_seconds)
        else:
            storage.run_final_refit(raw, matrix, freeze, wall_seconds=wall_seconds)
    verified = stage("verify", ("--request", request, "--original", original,
                                "--matrix-dir", matrix, "--freeze", freeze))
    if exact:
        base = root / "research-runs" / "m04-exact-outer"
        key = hashlib.sha256(raw).hexdigest()
        intent, result = base / f"{key}.intent.json", base / f"{key}.result.json"
    else:
        key = hashlib.sha256((matrix / "matrix.json").read_bytes()).hexdigest()
        intent, result = magnetic_outer_evaluation.evaluation_paths(key)
    if result.exists():
        if exact:
            import magnetic_newton_freeze
            if json.loads(freeze.read_bytes()).get('schema') == magnetic_newton_freeze.SCHEMA:
                import magnetic_newton_outer
                magnetic_newton_outer.verify(raw, matrix, freeze)
            else:
                magnetic_exact_outer.verify_exact_outer(raw, matrix, freeze)
        else:
            magnetic_outer_evaluation.verify_outer_evaluation(raw, matrix, freeze, result)
    elif intent.exists():
        raise ValueError("outer evaluation already consumed without a complete receipt; preserve its intent")
    else:
        stage("evaluate", ("--request", request, "--original", original,
                           "--matrix-dir", matrix, "--freeze", freeze))
    bundle = output / "bundle"
    if not (bundle / "CURRENT.json").is_file():
        stage("export", ("--request", request, "--matrix-dir", matrix, "--freeze", freeze,
                         "--outer-result", result, "--output-dir", bundle))
    view = read_local_result_view(bundle)
    identity = plan["identity"]
    if (view["configuration_sha256"] != identity["configuration_sha256"]
            or any(view["provenance"][key] != identity[key] for key in
                   ("seal_sha256", "source_record_sha256", "observations_sha256", "noise_sha256"))):
        raise ValueError("bundle: existing generation does not belong to this request")
    destination = output / "result-view.json"
    encoded = canonical(view)
    if destination.exists():
        if destination.is_symlink() or destination.read_bytes() != encoded:
            raise ValueError("result-view: existing bytes differ from verified bundle")
    else:
        stage("view", ("--bundle-dir", bundle, "--output", destination))
    return {"status": "completed", "selected": verified["selected"], "freeze": str(freeze),
            "outer_result": str(result), "bundle": str(bundle), "view": str(destination),
            "generation_sha256": view["generation_sha256"], "method_accepted": False,
            "online_admitted": False}
