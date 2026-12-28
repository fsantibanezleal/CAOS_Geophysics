"""USGS service intake preserves measurements and separates vertical datums."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
from usgs_absolute_gravity import acquire, analyze, digest, export_view


def row(i=1, **changes):
    return {"ObjectId":i,"Station":"A","Latitude__NAD83_":35,"Longitude__NAD83_":-112,
            "Elevation__m_NAVD88_":1000,"Date":f"2020-01-0{i}","Time__UTC_":"12:00:00",
            "Setup_height__cm_":3,"Transfer_height__cm_":100,"Gradient__microGal_cm_":-3,
            "Gravity__microGal_":980000000+i*10,"Uncertainty__microGal_":10,
            "Set_Scatter__microGal_":2,"Number_of_sets":6,**changes}


def test_repeat_groups_preserve_datum_and_transfer_height():
    result=analyze([row(2),row(1),row(3,Transfer_height__cm_=200)])
    assert result["measurement_count"]==3 and result["location_height_groups"]==2
    assert result["repeat"][0]["measurement_ids"]==[1,2]
    assert result["repeat"][0]["delta_from_first_mgal"]==pytest.approx([0,0.01])
    assert result["records"][0]["sigma_mgal"]==0.01
    assert any("NAVD88" in s for s in result["limits"])
    with pytest.raises(ValueError,match="duplicate"):
        analyze([row(1),row(1)])
    with pytest.raises(ValueError,match="uncertainty"):
        analyze([row(1,Uncertainty__microGal_=0)])


def test_acquisition_checks_every_id_and_retains_original_bytes(tmp_path):
    def transport(url):
        payload={"objectIds":[1,2]} if "returnIdsOnly" in url else {"features":[{"attributes":row(1)},{"attributes":row(2)}]}
        return json.dumps(payload).encode()
    manifest,result=acquire(tmp_path/"source",transport)
    assert result["measurement_count"]==2
    assert manifest["responses"][1]["sha256"]==digest((tmp_path/"source/page-0000.json").read_bytes())
    export_view(tmp_path/"source", tmp_path/"view.json")
    assert len(json.loads((tmp_path/"view.json").read_text())["records"]) == 2
    analysis_path = tmp_path/"source/analysis.json"
    altered = json.loads(analysis_path.read_bytes())
    altered["records"][0]["gravity_mgal"] += 1
    analysis_path.write_text(json.dumps(altered), encoding="utf-8")
    manifest["analysis_sha256"] = digest(analysis_path.read_bytes())
    (tmp_path/"source/manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="original response replay"):
        export_view(tmp_path/"source", tmp_path/"altered.json")
    assert not (tmp_path/"altered.json").exists()
    manifest["responses"][1]["url"] += "&other=true"
    (tmp_path/"source/manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="Response identity"):
        export_view(tmp_path/"source", tmp_path/"wrong-source.json")
    with pytest.raises(ValueError,match="new directory"):
        acquire(tmp_path/"source",transport)
    def incomplete(url):
        return json.dumps({"objectIds":[1,2]} if "returnIdsOnly" in url else {"features":[{"attributes":row(1)}]}).encode()
    with pytest.raises(ValueError,match="Incomplete"):
        acquire(tmp_path/"incomplete",incomplete)
