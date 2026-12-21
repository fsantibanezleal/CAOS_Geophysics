"""Source rights, exact object identity, local immutability and publication boundary."""
import hashlib
import copy
import json
from pathlib import Path
import subprocess
from urllib.request import Request

import pytest
import sources

from sources import SourceError, _NoRedirect, acquire_source, load_ledger, local_data_root


ROOT = Path(__file__).resolve().parents[2]


def _test_ledger(tmp_path, payload=b"verified local bytes", *, mode="manual"):
    record = dict(load_ledger()["simpeg-gravity"])
    record.update(source_id="test-source", acquisition=mode, format="simpeg-obs-tar-gz",
                  expected_bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest(),
                  raw_path="data/downloads/test-source.tar.gz")
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}), encoding="utf-8")
    local = tmp_path / "incoming.bin"
    local.write_bytes(payload)
    return ledger, local, record


def test_ledger_contract_and_rights():
    records = load_ledger()
    assert set(records) == {"simpeg-gravity", "simpeg-magnetics", "original-synthetic",
                            "clear-lake-cl061", "auslamp-nsw-c15", "pygimli-slagdump", "pygimli-koenigsee",
                            "stead-metadata", "bartlett-fgdc", "clear-lake-author-potentials-v2",
                            "usgs-amargosa-aeromagnetic", "usgs-amargosa-full-1999-local",
                            "sparc-northern-palmer-magnetic", "usgs-taos-airborne-lines",
                            "usgs-frenchman-flat-ground-magnetic", "scedc-fdsn-waveforms",
                            "openfwi-benchmark-suite"}
    assert {record["rights_decision"] for record in records.values()} <= {
        "mirror", "provider-link-only", "derivative-only", "forbidden"}
    assert all(record["raw_path"].startswith("data/downloads/") for record in records.values()
               if record["raw_path"])
    assert records["original-synthetic"]["acquisition"] == "generated"
    assert records["original-synthetic"]["sha256"] is None
    for source_id in ("simpeg-gravity", "simpeg-magnetics"):
        assert records[source_id]["acquisition"] == "fetch"
        assert records[source_id]["rights_decision"] == "provider-link-only"
        assert records[source_id]["expected_bytes"] > 0


def test_amargosa_source_contract_is_pinned_and_attributed():
    source = load_ledger()["usgs-amargosa-aeromagnetic"]
    assert source["object_url"] == "https://pubs.usgs.gov/of/2000/of00-188/data/amargosa.xyz.gz"
    assert source["expected_bytes"] == 8_226_743
    assert source["sha256"] == "2698b48a79822f28122f7f8bcd49d0d28c3c103340ddc0012fee0228866ec22c"
    assert source["expanded_bytes"] == 26_963_280 and source["record_count"] == 374_490
    assert source["rights_decision"] == "mirror"
    assert "public domain" in source["rights_statement"]
    assert "subsurface truth" in source["use"]


def test_full_1999_amargosa_source_contract_is_pinned_and_bounded():
    source = load_ledger()["usgs-amargosa-full-1999-local"]
    assert source["format"] == "usgs-amargosa-150byte-gz"
    assert source["acquisition"] == "manual"
    assert source["object_url"] == "https://pubs.usgs.gov/of/2001/ofr-01-0145/data/amargosa-4230/amar_xyz.gz"
    assert source["expected_bytes"] == 126_233_426
    assert source["sha256"] == "2e0363ef28c9ea146ec8a9b08378075a87a38945c1adb34cb1ff1fdb05d428f0"
    assert source["expanded_bytes"] == 569_225_408 and source["record_count"] == 3_744_904
    assert source["rights_decision"] == "provider-link-only"
    assert "lever arm is supported" in source["use"]


def test_sparc_source_contract_is_pinned_and_attributed():
    source = load_ledger()["sparc-northern-palmer-magnetic"]
    assert source["format"] == "bas-sparc-xyz" and source["acquisition"] == "fetch"
    assert source["expected_bytes"] == 69_305_816
    assert source["sha256"] == "db63cf49dada843676429376f1991f2531c37eab8007f1da2feeb22b3b7943f8"
    assert source["rights_decision"] == "mirror"
    assert "Open Government Licence v3" in source["rights_statement"]
    assert "MagML excludes tie lines" in source["use"]


def test_immutable_raw_asset_and_receipt(tmp_path):
    ledger, local, record = _test_ledger(tmp_path)
    _, target, first = acquire_source("test-source", local_file=local, root=tmp_path, ledger_path=ledger)
    assert target.read_bytes() == local.read_bytes()
    assert first["asset_id"] == f"sha256:{record['sha256']}"
    assert first["storage_key"] == record["raw_path"]
    assert first["rights_decision"] == "provider-link-only"
    receipt_path = tmp_path / "data/raw/acquisition/test-source.json"
    assert json.loads(receipt_path.read_text(encoding="utf-8")) == first
    _, same_target, second = acquire_source("test-source", root=tmp_path, ledger_path=ledger)
    assert same_target == target and second == first
    local.write_bytes(b"different supplied input")
    with pytest.raises(SourceError, match="test-source: byte/hash mismatch"):
        acquire_source("test-source", local_file=local, root=tmp_path, ledger_path=ledger)
    assert target.read_bytes() == b"verified local bytes"
    damaged = dict(first, rights_decision="mirror")
    receipt_path.write_text(json.dumps(damaged), encoding="utf-8")
    with pytest.raises(SourceError, match="immutable receipt drift in rights_decision"):
        acquire_source("test-source", root=tmp_path, ledger_path=ledger)
    receipt_path.write_text(json.dumps(dict(first, owner_scope="another-owner")), encoding="utf-8")
    with pytest.raises(SourceError, match="immutable receipt drift in owner_scope"):
        acquire_source("test-source", root=tmp_path, ledger_path=ledger)
    receipt_path.write_text(json.dumps(first), encoding="utf-8")
    target.write_bytes(b"changed bytes")
    with pytest.raises(SourceError, match="test-source: byte/hash mismatch"):
        acquire_source("test-source", root=tmp_path, ledger_path=ledger)
    assert target.read_bytes() == b"changed bytes"  # acquisition did not overwrite the disputed asset


def test_existing_verified_receipt_is_reusable_without_retrieval_claim(tmp_path):
    ledger, local, record = _test_ledger(tmp_path)
    target = tmp_path / record["raw_path"]
    target.parent.mkdir(parents=True)
    target.write_bytes(local.read_bytes())
    _, first_target, first = acquire_source("test-source", root=tmp_path, ledger_path=ledger)
    assert first_target == target and first["acquisition_method"] == "existing-verified"
    receipt_path = tmp_path / "data/raw/acquisition/test-source.json"
    original_receipt, original_data = receipt_path.read_bytes(), target.read_bytes()
    _, second_target, second = acquire_source("test-source", root=tmp_path, ledger_path=ledger)
    assert second_target == target and second == first
    assert receipt_path.read_bytes() == original_receipt and target.read_bytes() == original_data
    changed = dict(first, acquisition_method="unverified")
    receipt_path.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(SourceError, match="invalid acquisition provenance"):
        acquire_source("test-source", root=tmp_path, ledger_path=ledger)


def test_working_data_root_requires_external_explicit_configuration(tmp_path, monkeypatch):
    monkeypatch.delenv("GEOPHYSICS_LOCAL_DATA_ROOT", raising=False)
    with pytest.raises(SourceError, match="Set GEOPHYSICS_LOCAL_DATA_ROOT"):
        local_data_root()
    for value in (ROOT, ROOT/"data/raw", Path("relative-data")):
        with pytest.raises(SourceError):
            local_data_root(value)
    monkeypatch.setenv("GEOPHYSICS_LOCAL_DATA_ROOT", str(tmp_path))
    assert local_data_root() == tmp_path.resolve()
    assert local_data_root(tmp_path/"explicit") == (tmp_path/"explicit").resolve()


def test_source_allowlist_and_link_only(tmp_path):
    ledger, local, record = _test_ledger(tmp_path)
    with pytest.raises(SourceError, match="Unknown source_id"):
        acquire_source("unknown", root=tmp_path, ledger_path=ledger)
    with pytest.raises(SourceError, match="automatic fetch is not approved.*--file"):
        acquire_source("test-source", root=tmp_path, ledger_path=ledger)
    with pytest.raises(SourceError, match="Unapproved redirect.*update the reviewed source ledger"):
        _NoRedirect().redirect_request(Request("https://storage.googleapis.com/approved"), None,
                                       302, "moved", {}, "https://evil.example/asset")
    for url in ("http://storage.googleapis.com/file.tar.gz", "https://127.0.0.1/file.tar.gz",
                "https://evil.example/file.tar.gz"):
        record.update(acquisition="fetch", object_url=url)
        ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}),
                          encoding="utf-8")
        with pytest.raises(SourceError, match="HTTPS|allowlist"):
            load_ledger(ledger)
    record.update(acquisition="manual", object_url="https://raw.githubusercontent.com/provider/object")
    record["raw_path"] = "data/downloads/../escaped.tar.gz"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}),
                      encoding="utf-8")
    with pytest.raises(SourceError, match="storage key"):
        load_ledger(ledger)


def test_clear_lake_source_pin():
    station = load_ledger()["clear-lake-cl061"]
    assert station["format"] == "edi-transfer-function"
    assert station["acquisition"] == "fetch"
    assert station["object_url"] == (
        "https://data.earthscope.org/archive/seismology/products/emtf/surveys/2022/"
        "MT_TF_USGS-GMEG.2022.cl061/USGS-GMEG.2022.cl061.edi")
    assert station["expected_bytes"] == 16411
    assert station["sha256"] == "90c5c96cd69d6d29c866a768097cb3b38bc20e8b9c143e24bf10b2d253261e83"
    assert station["release_doi"] == "10.5066/P14KAQ3M"
    assert station["transfer_function_doi"] == "10.17611/DP/EMTF/GMEG/Clearlake"
    assert station["rights_decision"] == "derivative-only"
    assert station["public_derivative"] == "data/derived/v2/edi/clear-lake-cl061-screen.json"
    edi_root = ROOT / "data/derived/v2/edi"
    manifest = json.loads((edi_root / "manifest.json").read_text(encoding="utf-8"))
    field = next(item for item in manifest["field_screens"] if item["id"] == "cl061")
    screen_file = edi_root / field["artifact"]
    screen = json.loads(screen_file.read_text(encoding="utf-8"))
    assert field["source_sha256"] == station["sha256"]
    assert field["source_bytes"] == station["expected_bytes"]
    assert field["station_url"] == station["provider_url"]
    assert hashlib.sha256(screen_file.read_bytes()).hexdigest() == field["artifact_sha256"]
    assert screen["id"] == "cl061" and len(screen["frequencies_hz"]) == 42
    assert screen["one_d_inversion_eligible"] is False
    assert screen["inversion_performed"] is False and screen["methods"] == {} and screen["truth"] is None


def test_auslamp_c15_source_contract():
    station = load_ledger()["auslamp-nsw-c15"]
    assert station["acquisition"] == "manual"
    assert station["format"] == "edi-transfer-function"
    assert station["object_url"] == "https://ausmt.auscope.org.au/data/edi/auslamp-nsw-2016-21/C15.edi"
    assert station["expected_bytes"] == 23021
    assert station["sha256"] == "353953564964015c59eaaa0ce8f808ebec48af0d51c11759a14c21be00b20a8f"
    assert station["rights_decision"] == "mirror"
    assert "CC BY 4.0" in station["rights_statement"]
    assert station["station_record_sha256"] == "50b82ab1c9326414e1dabc418470fc1cb956b4ed039d63864c44571760560444"
    assert station["dimensionality_record_sha256"] == "412b267270b8f86f52233025fa0b4ccdba3f92b40d172a5d53697689c621e590"


def test_pygimli_provider_links_and_pins():
    records = load_ledger()
    expected = {"pygimli-slagdump": (5435, "c010a11b78ea4392cb926d675e847c74010b4cdec536aacaf8db6a644e886de2"),
                "pygimli-koenigsee": (9844, "cf8f6c8c79fd0f60984eefc61aff67b567b0c875f8f5c663fe904cdbf0d0414a")}
    for source_id, (size, digest) in expected.items():
        record = records[source_id]
        assert record["expected_bytes"] == size and record["sha256"] == digest
        assert record["acquisition"] == "manual" and record["rights_decision"] == "provider-link-only"
        assert "3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67" in record["object_url"]
        assert record["provider_url"].startswith("https://www.pygimli.org/")


def test_stead_is_unverified_provider_metadata_only(tmp_path):
    record = copy.deepcopy(load_ledger()["stead-metadata"])
    record["verification_status"] = "user-reported-unverified"
    record.pop("verification_evidence")
    ledger = tmp_path / "legacy-ledger.json"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}), encoding="utf-8")
    assert load_ledger(ledger)["stead-metadata"] == record
    assert record["acquisition"] == "provider-link"
    assert record["rights_decision"] == "provider-link-only"
    assert record["format"] == "stead-metadata-csv"
    assert record["verification_status"] == "user-reported-unverified"
    assert record["raw_path"] is None
    assert record["expected_bytes"] == 402560190
    assert record["sha256"] == "9b9007406ebfef8c182060c8bb4266d29bbc433985f91f7e2dc476c8aca08efe"
    assert record["object_url"] == "https://seisbench.gfz-potsdam.de/mirror/datasets/stead/metadata.csv"
    with pytest.raises(SourceError, match="stead-metadata: provider-link metadata is not an acquirable raw asset"):
        acquire_source("stead-metadata", root=tmp_path, ledger_path=ledger)
    assert not (tmp_path / "data").exists()


def test_stead_verified_metadata_profile(tmp_path):
    record = load_ledger()["stead-metadata"]
    assert record["verification_status"] == "locally-verified-metadata"
    assert record["raw_path"] is None and record["acquisition"] == "provider-link"
    assert record["rights_decision"] == "provider-link-only"
    profile = ROOT / record["verification_evidence"]["path"]
    assert hashlib.sha256(profile.read_bytes()).hexdigest() == record["verification_evidence"]["sha256"]
    with pytest.raises(SourceError, match="not an acquirable raw asset"):
        acquire_source("stead-metadata", root=tmp_path)
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("variant", [
    "missing", "digest", "unsafe", "absolute", "alias", "unverified_with_evidence", "unknown_status",
    "status_object", "format", "profile_missing", "profile_hash", "profile_schema", "source_sha",
    "source_bytes", "source_url", "waveform_claim", "rows_boolean", "nonobject", "duplicate", "nonfinite", "oversize",
])
def test_verified_metadata_evidence_rejects_drift(tmp_path, monkeypatch, variant):
    record = copy.deepcopy(load_ledger()["stead-metadata"])
    profile_bytes = (ROOT / record["verification_evidence"]["path"]).read_bytes()
    profile = tmp_path / record["verification_evidence"]["path"]
    profile.parent.mkdir(parents=True)
    profile.write_bytes(profile_bytes)
    monkeypatch.setattr(sources, "ROOT", tmp_path)
    if variant == "missing":
        record.pop("verification_evidence")
    elif variant == "digest":
        record["verification_evidence"]["sha256"] = "invalid"
    elif variant in ("unsafe", "absolute", "alias"):
        record["verification_evidence"]["path"] = {
            "unsafe": "data/derived/phase/../profile.json", "absolute": "C:/Windows/profile.json",
            "alias": "data/derived/phase/con.json",
        }[variant]
    elif variant == "unverified_with_evidence":
        record["verification_status"] = "user-reported-unverified"
    elif variant in ("unknown_status", "status_object"):
        record["verification_status"] = "assumed" if variant == "unknown_status" else {}
    elif variant == "format":
        record["format"] = "edi-transfer-function"
    elif variant == "profile_missing":
        profile.unlink()
    elif variant == "profile_hash":
        profile.write_bytes(profile_bytes + b" ")
    else:
        value = json.loads(profile_bytes)
        if variant == "profile_schema":
            value["schema"] += "-unknown"
        elif variant in ("source_sha", "source_bytes", "source_url"):
            name = {"source_sha": "sha256", "source_bytes": "bytes", "source_url": "url"}[variant]
            value["source"][name] = {"source_sha": "0" * 64, "source_bytes": 1,
                                     "source_url": "https://example.org/other"}[variant]
        elif variant == "waveform_claim":
            value["source"]["waveforms_downloaded_by_this_receipt"] = True
        elif variant == "rows_boolean":
            value["rows"]["total"] = True
        if variant == "nonobject":
            changed = b"[]"
        elif variant == "duplicate":
            changed = b'{"schema":"a","schema":"b"}'
        elif variant == "nonfinite":
            changed = b'{"value":NaN}'
        elif variant == "oversize":
            changed = b" " * (2 * 1024 * 1024 + 1)
        else:
            changed = json.dumps(value).encode()
        profile.write_bytes(changed)
        record["verification_evidence"]["sha256"] = hashlib.sha256(changed).hexdigest()
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}), encoding="utf-8")
    with pytest.raises(SourceError):
        load_ledger(ledger)


def test_actionable_acquisition_errors(tmp_path):
    ledger, local, record = _test_ledger(tmp_path)
    wrong = tmp_path / "wrong.bin"
    wrong.write_bytes(b"invalid")
    with pytest.raises(SourceError, match="test-source: byte/hash mismatch.*SHA-256"):
        acquire_source("test-source", local_file=wrong, root=tmp_path, ledger_path=ledger)
    assert not (tmp_path / record["raw_path"]).exists()
    with pytest.raises(SourceError, match="test-source.*https://"):
        acquire_source("test-source", root=tmp_path, ledger_path=ledger)


def test_no_external_raw_tracked():
    tracked = subprocess.run(["git", "ls-files", "data/downloads", "data/raw"], cwd=ROOT,
                             text=True, capture_output=True, check=True)
    assert tracked.stdout.strip() == ""


def test_documented_source_inventory():
    guide = (ROOT / "docs/guides/05_sources.md").read_text(encoding="utf-8")
    guide += (ROOT / "docs/guides/11_potential_source_intake.md").read_text(encoding="utf-8")
    contract = (ROOT / "docs/data-contract/data-contract.md").read_text(encoding="utf-8")
    for source_id in load_ledger():
        assert source_id in guide
    for term in ("provider-link-only", "sha256", "data/downloads/", "data/raw/"):
        assert term in guide and term in contract


def test_dynamic_provider_services_and_dataset_suites_do_not_claim_raw_pins():
    records = load_ledger()
    scedc = records["scedc-fdsn-waveforms"]
    assert scedc["acquisition"] == "provider-link"
    assert scedc["verification_status"] == "provider-service-variable"
    assert scedc["format"] == "scedc-fdsn-service"
    assert scedc["expected_bytes"] is None and scedc["sha256"] is None and scedc["raw_path"] is None
    assert "three concurrent" in scedc["data_size_note"]

    openfwi = records["openfwi-benchmark-suite"]
    assert openfwi["acquisition"] == "provider-link"
    assert openfwi["verification_status"] == "provider-dataset-suite"
    assert openfwi["format"] == "openfwi-dataset-suite"
    assert len(openfwi["datasets"]) == 12
    assert openfwi["expected_bytes"] is None and openfwi["sha256"] is None and openfwi["raw_path"] is None
    assert "CC BY-NC-SA 4.0" in openfwi["rights_statement"]


@pytest.mark.parametrize("source_id,field,value", [
    ("scedc-fdsn-waveforms", "verification_status", "provider-dataset-suite"),
    ("scedc-fdsn-waveforms", "expected_bytes", 1),
    ("scedc-fdsn-waveforms", "sha256", "0" * 64),
    ("openfwi-benchmark-suite", "format", "scedc-fdsn-service"),
    ("openfwi-benchmark-suite", "raw_path", "data/downloads/openfwi.zip"),
    ("openfwi-benchmark-suite", "rights_decision", "mirror"),
])
def test_unpinned_provider_entries_reject_fabricated_byte_identity(tmp_path, source_id, field, value):
    payload = json.loads((ROOT / "data/source-ledger.json").read_text(encoding="utf-8"))
    item = next(source for source in payload["sources"] if source["source_id"] == source_id)
    item[field] = value
    target = tmp_path / "ledger.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(SourceError):
        load_ledger(target)


@pytest.mark.parametrize("field,value", [
    ("max_entries", True), ("max_entries", 1.5), ("max_entries", 513),
    ("max_entries", 10**1000), ("max_expanded_bytes", 0),
    ("max_expanded_bytes", 500_000_001), ("max_member_bytes", -1),
    ("max_member_bytes", 200_000_001), ("max_expansion_ratio", float("nan")),
    ("max_expansion_ratio", float("inf")), ("max_expansion_ratio", True),
    ("max_expansion_ratio", 1001), ("selected_members", {}), ("selected_members", []),
])
def test_archive_contract_limits_in_ledger(tmp_path, field, value):
    record = copy.deepcopy(load_ledger()["clear-lake-author-potentials-v2"])
    record["archive_contract"][field] = value
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}), encoding="utf-8")
    with pytest.raises(SourceError, match="limit"):
        load_ledger(ledger)


@pytest.mark.parametrize("name,pin", [
    ("../outside.csv", {"bytes": 1, "sha256": "0" * 64}),
    ("data/CON.csv", {"bytes": 1, "sha256": "0" * 64}),
    ("data/model.npy", {"bytes": 1, "sha256": "0" * 64}),
    ("data/valid.csv", {"bytes": True, "sha256": "0" * 64}),
    ("data/valid.csv", {"bytes": 1, "sha256": "A" * 64}),
    ("data/valid.csv", {"bytes": 1}),
    ("data/valid.csv", {"bytes": 1, "sha256": "0" * 64, "execute": True}),
])
def test_archive_contract_member_pins_in_ledger(tmp_path, name, pin):
    record = copy.deepcopy(load_ledger()["clear-lake-author-potentials-v2"])
    record["archive_contract"]["selected_members"] = {name: pin}
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}), encoding="utf-8")
    with pytest.raises(SourceError):
        load_ledger(ledger)


def test_archive_contract_required_only_for_research_zip(tmp_path):
    record = copy.deepcopy(load_ledger()["clear-lake-author-potentials-v2"])
    ledger = tmp_path / "ledger.json"
    for mutation in (dict(record, archive_contract=None), dict(record, format="fgdc-metadata-xml"),
                     dict(record, archive_contract=dict(record["archive_contract"], ignored_limit=1))):
        ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [mutation]}), encoding="utf-8")
        with pytest.raises(SourceError, match="archive_contract"):
            load_ledger(ledger)
