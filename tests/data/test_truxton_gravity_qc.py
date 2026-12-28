import hashlib
import json
import math
import os
from pathlib import Path

import pytest

import truxton_gravity_qc as qc
from sources import acquire_source, load_ledger
from scripts.acquire_truxton_gravity import BASE, MEMBERS

ROOT = Path(__file__).resolve().parents[2]
ASSET = ROOT / "data/derived/field/truxton/browser.json"
PIN = "1483dcf20c5a972913d4d5c225e43b0ddea853ee7cd94588dc16e0775b0036b9"


def test_enu_reference_and_height_axis():
    assert qc.enu(35, -113, 1300, (35, -113, 1300)) == pytest.approx((0, 0, 0))
    assert qc.enu(0, 0, 12, (0, 0, 0)) == pytest.approx((0, 0, 12), abs=1e-8)
    assert qc.enu(0, 90, 0, (0, 0, 0)) == pytest.approx((qc.A, 0, -qc.A), abs=1e-8)


def test_catalogue_binds_both_originals():
    ledger = load_ledger()
    for (key, size, digest), (_, member_size, member_digest, query) in zip(
        (("usgs-truxton-gravity", 20903, qc.source.CSV_SHA),
         ("usgs-truxton-gravity-metadata", 19150, qc.source.XML_SHA)), MEMBERS, strict=True
    ):
        record = ledger[key]
        assert (size, digest) == (member_size, member_digest)
        assert record["object_url"] == BASE + query
        assert record["expected_bytes"] == size and record["sha256"] == digest
        assert record["rights_decision"] == "mirror" and "CC0" in record["rights_statement"]
        assert record["acquisition"] == "manual"


def test_public_asset_identity_and_contract():
    raw = ASSET.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PIN
    view = json.loads(raw)
    assert view["source"]["rights"] == "CC0 1.0"
    assert "Wildermuth" in view["source"]["attribution"]
    assert "Kahler" in view["source"]["fgdc_citation"]
    assert len(view["stations"]) == len({r["station"] for r in view["stations"]}) == 149
    assert view["screen"]["model_eligible"] is False
    assert view["screen"]["inversion_performed"] is False
    assert min(r["station_gravity_sd_mgal"] for r in view["stations"]) == 0.01
    assert max(r["station_gravity_sd_mgal"] for r in view["stations"]) == 0.043
    assert max(abs(r["cba_closure_mgal"]) for r in view["stations"]) <= 0.006001
    assert view["coordinate_check"]["mean_difference_m"] == pytest.approx(1.2842797304, abs=1e-6)
    assert view["coordinate_check"]["max_difference_m"] == pytest.approx(1.8333270726, abs=1e-6)
    assert all(math.isfinite(r["enu_u_m"]) for r in view["stations"])


@pytest.mark.skipif(not os.environ.get("GEOPHYSICS_TRUXTON_SOURCE"), reason="Pinned USGS source required")
def test_rebuild_exact_from_pinned_members():
    root = Path(os.environ["GEOPHYSICS_TRUXTON_SOURCE"])
    csv = root / "Truxton_AdjustedGravity_tabular.csv"
    xml = root / "Truxton_AdjustedGravity_tabular.xml"
    assert qc.serialize(qc.build(csv, xml)) == ASSET.read_bytes()


@pytest.mark.skipif(not os.environ.get("GEOPHYSICS_TRUXTON_SOURCE"), reason="Pinned USGS source required")
def test_import_both_originals_creates_immutable_receipts(tmp_path):
    source = Path(os.environ["GEOPHYSICS_TRUXTON_SOURCE"])
    for source_id, name, mime in (
        ("usgs-truxton-gravity", "Truxton_AdjustedGravity_tabular.csv", "text/csv"),
        ("usgs-truxton-gravity-metadata", "Truxton_AdjustedGravity_tabular.xml", "application/xml"),
    ):
        _, raw, receipt = acquire_source(source_id, local_file=source / name, root=tmp_path)
        assert raw.read_bytes() == (source / name).read_bytes()
        assert receipt["mime"] == mime and receipt["acquisition_method"] == "local-import"
        assert acquire_source(source_id, root=tmp_path)[2] == receipt
