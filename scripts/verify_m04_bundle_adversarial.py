"""Attack a persisted M04 result bundle without changing its files."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))


def verify(bundle_root: Path) -> dict:
    if (not bundle_root.is_absolute() or bundle_root.is_symlink()
            or not bundle_root.is_dir()):
        raise ValueError("bundle root must be an existing absolute regular directory")
    pointer_path = bundle_root / "CURRENT.json"
    if pointer_path.is_symlink() or not pointer_path.is_file():
        raise ValueError("bundle root must contain a regular CURRENT.json pointer")
    pointer_before = pointer_path.read_bytes()

    import numpy as np
    import magnetic_survey_bundle as bundle
    from magnetic_survey_json import InputError, digest

    manifest, payloads = bundle.read_bundle_generation(bundle_root)
    if manifest["result"]["status"] != "complete":
        raise ValueError("adversarial result check requires a complete solver result")
    claims = manifest["result"]["claims"]
    if any(value is not False for value in claims.values()):
        raise ValueError("complete result must retain all four false acceptance claims")

    changed = copy.deepcopy(manifest)
    changed_payloads = dict(payloads)
    model_ref = changed["result"]["model"]["chi_si"]["member"]
    descriptor = next(member for member in changed["members"]
                      if member["name"] == model_ref)
    model = bundle.decode_array_member(descriptor, changed_payloads[model_ref])
    member_by_name = {member["name"]: member for member in changed["members"]}
    request_raw = bundle._validate_request_metadata(
        changed["request_metadata"], member_by_name, changed_payloads,
    )
    request_doc = json.loads(request_raw)
    lower = np.asarray(request_doc["prior"]["lower_si"]["data"], dtype=np.float64)
    upper = np.asarray(request_doc["prior"]["upper_si"]["data"], dtype=np.float64)
    room = np.maximum(upper - model, model - lower)
    index = int(np.argmax(room))
    if not room[index] > 0:
        raise ValueError("all model parameters are bound-locked; cannot form this model/prediction attack")
    if model[index] < upper[index]:
        model[index] += min(float(room[index]) * 0.5, 0.01)
    else:
        model[index] -= min(float(room[index]) * 0.5, 0.01)

    updated_descriptor, raw = bundle.encode_array_member(
        model, name=model_ref, unit="SI",
    )
    member_index = next(i for i, member in enumerate(changed["members"])
                        if member["name"] == model_ref)
    changed["members"][member_index] = updated_descriptor
    changed_payloads[model_ref] = raw
    changed["result"]["model"]["sha256"] = hashlib.sha256(
        np.asarray(model, dtype="<f8", order="C").tobytes()).hexdigest()
    changed.pop("generation_sha256")
    changed["generation_sha256"] = digest(changed)

    try:
        bundle.validate_bundle_container(changed, changed_payloads)
    except InputError as error:
        if "Prediction does not reproduce" not in str(error):
            raise
        rejected = True
        reason = str(error)
    else:
        raise ValueError("rehashable model/prediction inconsistency was accepted")

    if pointer_path.read_bytes() != pointer_before:
        raise ValueError("adversarial validation changed the persisted bundle pointer")
    return {
        "schema": "m04-result-bundle-adversarial-check-1",
        "generation_sha256": manifest["generation_sha256"],
        "model_parameter_mutated": index,
        "rehashed_generation_rejected": rejected,
        "reason": reason,
        "acceptance_claims": claims,
        "persisted_pointer_unchanged": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-root", type=Path, required=True)
    args = parser.parse_args()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS"):
        if os.environ.get(name) != "1":
            parser.error(f"{name}=1 is required before importing the numerical engine")
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        result = verify(args.bundle_root)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        parser.exit(2, f"M04 persisted-bundle adversarial check failed: {error}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
