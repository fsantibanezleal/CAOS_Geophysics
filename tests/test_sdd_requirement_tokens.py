from pathlib import Path
import runpy


ID_TOKEN = runpy.run_path(str(Path(__file__).parents[1] / "scripts" / "check_sdd.py"))["ID_TOKEN"]


def test_sha256_is_not_misread_as_requirement_id():
    assert ID_TOKEN.findall("SHA-256 of the exact source bytes") == []


def test_requirement_ids_remain_detectable_outside_requirement_rows():
    assert ID_TOKEN.findall("APFL-002 and VDG-001") == ["APFL-002", "VDG-001"]
