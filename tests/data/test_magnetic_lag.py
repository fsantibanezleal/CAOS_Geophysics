from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from magnetic_lag import FIELDS, align_lag


def source(rows):
    return (','.join(FIELDS) + '\n' + '\n'.join(','.join(map(str, r)) for r in rows)).encode()


def test_fractional_delay_interpolates_navigation_without_changing_field():
    body = source([('F', 'flight', i, t, 10*t, 2*t, 100+t, 50+i) for i, t in enumerate((0, 1, 2, 5))])
    result = align_lag(body, .5, 1)
    assert result['excluded'] == [dict(row=0, reason='outside_navigation'), dict(row=3, reason='navigation_gap')]
    assert result['rows'][0]['easting_m'] == 5
    assert result['rows'][0]['sensor_height_m'] == 100.5
    assert result['rows'][0]['value_nt'] == 51
    assert len(result['source_sha256']) == 64


def test_line_boundaries_and_invalid_time():
    rows = [('F', 'flight', 0, 0, 0, 0, 10, 1), ('T', 'tie', 0, 1, 9, 9, 10, 2)]
    assert len(align_lag(source(rows), .5, 2)['excluded']) == 2
    with pytest.raises(ValueError, match='increase'):
        align_lag(source([rows[0], rows[0]]), 0, 1)
    with pytest.raises(ValueError):
        align_lag(source(rows), float('nan'), 1)


def test_nonfinite_interpolation_is_refused():
    rows = [('F', 'flight', 0, 0, -1e308, 0, 10, 50),
            ('F', 'flight', 1, 1, 1e308, 0, 10, 50)]
    with pytest.raises(ValueError, match='Nonfinite interpolated'):
        align_lag(source(rows), .5, 1)
