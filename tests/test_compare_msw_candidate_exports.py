from __future__ import annotations

import csv
from pathlib import Path

import pytest

from scripts.compare_msw_candidate_exports import compare


FIELDS = ("distance_m", "depth_positive_down_m", "residue_real", "residue_imag")
SETTINGS = {
    "source_sha256": "a" * 64,
    "source_profile_gzip_sha256": "b" * 64,
    "source_profile_decoded_sha256": "c" * 64,
    "continuation_height_m": "60.96",
    "source_count_per_window": "3",
    "sample_count_per_window": "22",
    "sample_stride_and_window_advance": "16",
}


def _write_candidates(path: Path, rows, *, settings=None) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        for key, value in (settings or SETTINGS).items():
            stream.write(f"# {key}: {value}\n")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(rows)


def test_adversarial_comparator_sorts_rows_and_enforces_per_field_tolerances(tmp_path: Path) -> None:
    browser = tmp_path / "browser.csv"
    local = tmp_path / "local.csv"
    _write_candidates(browser, [(20, 40, 1.0, -2.0), (10, 30, -1.0, 0.5)])
    _write_candidates(local, [(10, 30, -1.0, 0.5), (20.000001, 40, 1.0, -2.0)])

    result = compare(browser, local)

    assert result["parity_passed"] is True
    assert result["browser_rows"] == result["local_rows"] == 2
    assert result["maximum_absolute_error_by_field"]["distance_m"] == pytest.approx(1e-6)
    assert "not an independent algorithm" in result["interpretation"]


def test_adversarial_comparator_rejects_setting_and_count_mismatch(tmp_path: Path) -> None:
    browser = tmp_path / "browser.csv"
    local = tmp_path / "local.csv"
    rows = [(10, 30, -1.0, 0.5)]
    _write_candidates(browser, rows)
    changed = dict(SETTINGS, source_sha256="d" * 64)
    _write_candidates(local, rows, settings=changed)
    with pytest.raises(ValueError, match="setting differs: source_sha256"):
        compare(browser, local)

    _write_candidates(local, [(10, 30, -1.0, 0.5), (20, 40, 1.0, -2.0)])
    with pytest.raises(ValueError, match="row counts differ"):
        compare(browser, local)


def test_adversarial_comparator_fails_when_one_coordinate_or_residue_exceeds_tolerance(tmp_path: Path) -> None:
    browser = tmp_path / "browser.csv"
    local = tmp_path / "local.csv"
    _write_candidates(browser, [(10, 30, -1.0, 0.5)])
    _write_candidates(local, [(10, 30.00002, -1.0, 0.5)])
    assert compare(browser, local)["parity_passed"] is False

    _write_candidates(local, [(10, 30, -1.0, 0.500002)])
    result = compare(browser, local)
    assert result["parity_passed"] is False
    assert result["maximum_absolute_error_by_field"]["residue_imag"] > 1e-6
