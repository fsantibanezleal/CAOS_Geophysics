"""Bounded harness checks without a production inversion."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("enu_l2", ROOT / "scripts/run_m04_enu_l2_validation.py")
harness = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(harness)


def test_partition_refuses_overlap():
    plan = {"partition": {"folds": [{"fit_rows": {"data": [0, 1]},
                                    "validation_rows": {"data": [2]}}],
                          "outer_rows": {"data": [3]}}}
    assert harness.partition_rows(plan) == ((0, 1), (2,))
    plan["partition"]["outer_rows"]["data"] = [2]
    with pytest.raises(ValueError, match="overlapping"):
        harness.partition_rows(plan)


def test_zero_baseline_reads_validation_only(monkeypatch):
    from magnetic_survey import plan_geometry
    from magnetic_survey_json import parse_request
    import magnetic_fit_assembly

    doc, _, _ = harness.generator.request(harness.CASE, harness.QUANTITY)
    handle = parse_request(harness.canonical(doc))
    plan = plan_geometry(handle)
    fit, validation = harness.partition_rows(plan)
    outer = plan["partition"]["outer_rows"]["data"]
    assert set(fit).isdisjoint(outer) and set(validation).isdisjoint(outer)
    reader = magnetic_fit_assembly.read_selected_likelihood
    seen = []

    def capture(handle, indices, seal):
        seen.append(indices)
        return reader(handle, indices, seal)

    monkeypatch.setattr(magnetic_fit_assembly, "read_selected_likelihood", capture)
    result = harness.zero_baseline(handle, plan, validation)
    assert seen == [validation]
    assert result["observation_count"] == len(validation)
    assert result["noise_sd_min_nT"] == result["noise_sd_max_nT"] == .3
    assert result["phi_d"] > 0.


def test_fit_identity_and_certificate_required():
    from magnetic_survey_json import digest
    raw = b"synthetic request"
    inventory = {"survey_request_sha256": harness.sha(raw)}
    plan = {"identity": {"seal_sha256": "a"*64}}
    result = dict(fold_index=harness.FOLD, beta=harness.BETA, fit_rows=[1, 3],
                  geometry_seal_sha256="a"*64, source_inventory=inventory,
                  source_inventory_sha256=digest(inventory), status="failed",
                  terminal_audits=[], normalized_projected_kkt_inf=None)
    assert not harness.check_fit(result, plan, (1, 3), raw)
    result.update(status="converged", terminal_audits=[{"passed": True}], normalized_projected_kkt_inf=0.)
    assert harness.check_fit(result, plan, (1, 3), raw)
    with pytest.raises(ValueError, match="identity"):
        harness.check_fit(result, plan, (1, 3), b"different")
