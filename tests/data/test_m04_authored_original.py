import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("m04_export_original", ROOT / "scripts/export_m04_authored_original.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_authored_original_matches_sealed_source_and_rejects_mutation():
    path = ROOT / "tests/fixtures/magnetic_survey/generated/requests/S2-A-exact_total_anomaly_nT.json"
    request = json.loads(path.read_bytes())
    original = MODULE.original_bytes(request)
    assert len(original) == request["source"]["original_bytes"]
    assert hashlib.sha256(original).hexdigest() == request["source"]["original_sha256"]
    request["observations"]["values"]["data"][0] += 1
    with pytest.raises(ValueError, match="sealed original identity"):
        MODULE.original_bytes(request)
