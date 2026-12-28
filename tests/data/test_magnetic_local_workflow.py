"""Workflow orchestration must preserve receipt ownership and consumed holdouts."""
import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

import magnetic_local_workflow as workflow
from run_magnetic_survey import _stage_receipt


def test_stage_receipt_accepts_progress_and_rejects_nonobjects():
    assert _stage_receipt("calibrate", 'DONE beta=1\n{"status":"calibrated"}\n') == {"status": "calibrated"}
    for output in ("", "DONE", "[]", "null"):
        with pytest.raises(ValueError, match="invalid stage receipt"):
            _stage_receipt("calibrate", output)


def test_existing_intent_without_result_is_never_reexecuted(tmp_path, monkeypatch):
    root = tmp_path / "data"
    root.mkdir()
    out = root / "run"
    matrix = out / "matrix"
    matrix.mkdir(parents=True)
    raw = b"request"
    (matrix / "matrix.json").write_text(json.dumps({"selected": "beta-1-l2"}))
    (matrix / "final-refit-beta-1-l2.json").write_text("{}")
    base = root / "research-runs" / "m04-exact-outer"
    base.mkdir(parents=True)
    (base / (hashlib.sha256(raw).hexdigest() + ".intent.json")).write_text("{}")
    class Handle:
        def metadata(self):
            return {"processing": {"quantity": "exact_total_anomaly_nT"}}
    monkeypatch.setattr("magnetic_survey_json.parse_request", lambda _: Handle())
    monkeypatch.setattr("magnetic_survey.plan_geometry", lambda _: {})
    stage = Mock(return_value={"selected": "beta-1-l2"})
    with pytest.raises(ValueError, match="already consumed"):
        workflow.run_local(raw, Path("request"), Path("original"), out, 120., root, stage)
    assert [call.args[0] for call in stage.call_args_list] == ["verify"]
