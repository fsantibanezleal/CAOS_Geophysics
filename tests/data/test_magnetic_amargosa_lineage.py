import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_amargosa_lineage as lineage


def fixture_rows():
    rows = []
    for name, coords, offset in [
        *((f'F{i}', [(x, i * 50) for x in (0, 50, 100, 150, 200)], 5) for i in range(4)),
        *((f'T{i}', [(x, y) for y in (0, 50, 100, 150, 200)], 0) for i, x in enumerate((50, 150))),
    ]:
        for x, y in coords:
            field = 100 + x * .2 + y * .1 + offset
            rows.append(dict(source_record_index=len(rows) + 1, line_id=name,
                             easting_nad27_utm11_m=x, northing_nad27_utm11_m=y,
                             radar_clearance_reported_m=150, uncorrected_tmi_nT=field + 50000,
                             diurnally_corrected_tmi_nT=field + 50002,
                             igrf_removed_tmi_nT=field, levelled_tmi_nT=field - offset))
    return rows


def trajectory(rows, **changes):
    doc = dict(schema='amargosa-sensor-trajectory-1', source_sha256='a' * 64,
               vertical_datum='test datum', reference='synthetic independent trajectory',
               sensor_position_basis='magnetometer sensor elevation in metres',
               heights=[dict(source_record_index=r['source_record_index'], sensor_elevation_m=1000) for r in rows])
    doc.update(changes)
    return json.dumps(doc).encode()


@pytest.fixture
def archive(monkeypatch):
    rows = fixture_rows()
    monkeypatch.setattr(lineage, 'load_ledger', lambda: {lineage.SOURCE_ID: dict(
        rights_decision='provider-link-only', citation='synthetic fixture')})
    monkeypatch.setattr(lineage, 'audit_and_select', lambda *a, **kw: (dict(source_sha256='a' * 64), rows))
    select = lineage.select_tracks
    monkeypatch.setattr(lineage, 'select_tracks', lambda data, **kw: select(
        data, **{**kw, 'flight_cluster_m': 10, 'tie_cluster_m': 10}))
    return rows


def test_provider_differences_are_observed_without_recorrection(archive):
    result = lineage.process_archive('unused', bounds=(-1, 201, -1, 201))
    assert result['residual_leveling'] is None
    assert len(result['rows']) == len(archive)
    assert result['rows'][0]['stage_differences_nt'] == [2, -50002, -5]
    assert result['rights_decision'] == 'provider-link-only'


def test_independent_sensor_elevations_enable_heldout_diagnostic(archive):
    result = lineage.process_archive('unused', bounds=(-1, 201, -1, 201), sidecar=trajectory(archive),
                                     heldout_ties=['T002'], max_height_difference=1, max_segment_length=51)
    fit = result['residual_leveling']['fit']
    assert all(o['offset'] == pytest.approx(5) for o in fit['offsets'])
    assert fit['validation']['supported'] > 0
    assert fit['validation']['afterRmse'] == pytest.approx(0)
    assert archive[0]['levelled_tmi_nT'] == 100


@pytest.mark.parametrize('change', [dict(source_sha256='b' * 64), dict(vertical_datum=''),
                                   dict(sensor_position_basis='GPS antenna elevation'), dict(heights=[])])
def test_unbound_or_unsuitable_trajectory_rejected(archive, change):
    with pytest.raises(ValueError):
        lineage.process_archive('unused', bounds=(-1, 201, -1, 201), sidecar=trajectory(archive, **change),
                               heldout_ties=['T002'], max_height_difference=1, max_segment_length=51)


def test_height_and_gap_gates(archive):
    with pytest.raises(ValueError, match='trajectory'):
        lineage.process_archive('unused', heldout_ties=['T002'])
    with pytest.raises(ValueError, match='segment'):
        lineage.process_archive('unused', bounds=(-1, 201, -1, 201), sidecar=trajectory(archive),
                                heldout_ties=['T002'], max_height_difference=1, max_segment_length=49)
    sidecar = json.loads(trajectory(archive))
    sidecar['heights'][1]['source_record_index'] = sidecar['heights'][0]['source_record_index']
    with pytest.raises(ValueError, match='duplicate'):
        lineage.process_archive('unused', bounds=(-1, 201, -1, 201), sidecar=json.dumps(sidecar).encode(),
                                heldout_ties=['T002'], max_height_difference=1, max_segment_length=51)


def test_incompatible_elevations_do_not_support_offsets(archive):
    doc = json.loads(trajectory(archive))
    for row in doc['heights']:
        source = archive[row['source_record_index'] - 1]
        if source['line_id'].startswith('T'):
            row['sensor_elevation_m'] += 3
    result = lineage.process_archive('unused', bounds=(-1, 201, -1, 201), sidecar=json.dumps(doc).encode(),
                                     heldout_ties=['T002'], max_height_difference=1, max_segment_length=51)
    fit = result['residual_leveling']['fit']
    assert all(o['offset'] is None for o in fit['offsets'])
    assert fit['validation']['supported'] == 0
