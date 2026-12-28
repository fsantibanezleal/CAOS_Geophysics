"""Replay a stored M02 calibration and emit one native fit/frame packet.

The API supplies only a verified stored job result and its normalized dataset.
This child reconstructs the original calibration request, verifies the complete
native result, and projects one recorded state. It never recalibrates or sees
sealed outer observations in the display packet.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

from app.gravity_l2_compute import build_native_requests


def _native(value):
    if type(value) is dict:
        if value.get("kind") == "ndarray":
            required = {"kind", "dtype", "shape", "order", "sha256", "data"}
            if set(value) != required or value["order"] != "C" or value["dtype"] not in ("<f8", "<i8", "|b1"):
                raise ValueError("typed M02 array descriptor is invalid")
            array = np.asarray(value["data"], dtype=np.dtype(value["dtype"]))
            if list(array.shape) != value["shape"] or hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest() != value["sha256"]:
                raise ValueError("typed M02 array shape or digest changed")
            if array.dtype.kind == "f" and not np.isfinite(array).all():
                raise ValueError("typed M02 array has nonfinite values")
            return array
        return {key: _native(item) for key, item in value.items()}
    if type(value) is list:
        # The API result serializer deliberately collapses native tuples to
        # JSON arrays. Native archive schemas use tuples for sequence fields.
        return tuple(_native(item) for item in value)
    return value


def project(payload: dict, dataset: dict, fit_index: int, frame_index: int) -> dict:
    if payload.get("method_id") != "gravity.survey-l2-ordinary/v1":
        raise ValueError("inspection accepts only a stored M02 ordinary-L2 result")
    block = payload.get("gravity_l2")
    if type(block) is not dict or block.get("schema") != "geophysics.gravity-survey-l2-result/v1":
        raise ValueError("stored M02 result schema is invalid")
    request = {"raw_sha256": payload["raw_sha256"], "raw_bytes": payload["raw_bytes"],
               "raw_asset_id": payload["raw_asset_id"],
               "source_id": payload["source_id"]}
    _parsed, plan, calibration_request, _active = build_native_requests(dataset, request, payload["parameters"])
    if plan["plan_sha256"] != block["plan_native_sha256"]:
        raise ValueError("reconstructed M02 plan differs from stored plan receipt")
    calibration = _native(block["calibration"])
    if calibration.get("result_sha256") != block["calibration_native_sha256"]:
        raise ValueError("stored calibration digest differs from its receipt")
    from gravity_workflow_io import archive_bytes
    from gravity_survey_view import project_archive_bytes
    archive = archive_bytes({"schema": "gravity-calibration-archive-1",
                             "request": calibration_request, "result": calibration})
    return project_archive_bytes(archive, fit_index, frame_index)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fit", type=int, required=True)
    parser.add_argument("--frame", type=int, required=True)
    parser.add_argument("--memory-limit", type=int, required=True)
    parser.add_argument("--scratch-limit", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        if min(args.memory_limit, args.scratch_limit) <= 0:
            raise ValueError("positive resource limits are required")
        if os.name == "posix":
            import resource
            resource.setrlimit(resource.RLIMIT_AS, (args.memory_limit, args.memory_limit))
            resource.setrlimit(resource.RLIMIT_FSIZE, (args.scratch_limit, args.scratch_limit))
        raw = args.input.read_bytes()
        if len(raw) > args.scratch_limit:
            raise ValueError("inspection input exceeds scratch limit")
        doc = json.loads(raw)
        if set(doc) != {"result", "dataset"}:
            raise ValueError("inspection input keys are invalid")
        packet = project(doc["result"], doc["dataset"], args.fit, args.frame)
        encoded = json.dumps(packet, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) > 4 * 1024**2 or len(encoded) > args.scratch_limit:
            raise ValueError("inspection packet exceeds its byte cap")
        with args.output.open("xb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
