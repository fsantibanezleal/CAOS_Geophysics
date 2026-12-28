"""Identity and fail-closed controls for the bounded M06 intake."""
import hashlib
import json
from pathlib import Path

import pytest

from mt_field_intake import MANIFEST, screen, verify


def test_pinned_bytes_cannot_be_substituted():
    raw = b"original EDI bytes"
    digest = hashlib.sha256(raw).hexdigest()
    assert verify(raw, len(raw), digest) == raw
    with pytest.raises(ValueError, match="SHA-256"):
        verify(raw + b"!", None, digest)
    with pytest.raises(ValueError, match="SHA-256"):
        verify(raw, len(raw) + 1, digest)


def test_screen_never_admits_a_model():
    fixture = Path(__file__).resolve().parents[2] / "data/fixtures/edi/halfspace-100-native.edi"
    raw = fixture.read_bytes()
    result = screen(fixture, {"id": "synthetic-control", "bytes": len(raw),
                              "sha256": hashlib.sha256(raw).hexdigest()})
    assert result["status"] == "unresolved"
    assert result["one_d_inversion_eligible"] is False
    assert result["inversion_performed"] is False
    assert result["methods"] == {} and result["truth"] is None
    assert result["predicted"] is None and result["heldout_metrics"] is None


def test_manifest_sources_are_distinct_and_pinned():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for key in ("paralana", "mountain_pass"):
        source = manifest[key]
        assert source["license"] and source["citation"] and source["doi"].startswith("https://doi.org/")
        stations = source["stations"]
        assert len({s["id"] for s in stations}) == len(stations)
        for station in stations:
            assert len(bytes.fromhex(station["sha256"])) == 32 and station["bytes"] > 0
