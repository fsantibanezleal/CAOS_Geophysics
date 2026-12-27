"""Independent controls for Boulder repeat-flight source QC."""
import os
from pathlib import Path

import numpy as np
import pytest

from magnetic_boulder_uas import FIELDS, audit, parse_flight, repeat_pairs


def test_parse_original_channels_and_closure():
    raw = (','.join(FIELDS) + '\nL10,1,2,3,4,5,6,10,13,3\nT20,2,3,4,0,0,0,8,7,-1\n').encode()
    lines, closure = parse_flight(raw)
    np.testing.assert_array_equal(lines['L10'], [[0, 1, 2, 3, 3]])
    np.testing.assert_array_equal(closure, [0, 0])
    with pytest.raises(ValueError, match='fields'):
        parse_flight(b'Line,wrong\nL10,1\n')
    with pytest.raises(ValueError):
        parse_flight(raw.replace(b',13,3', b',nan,3'))


def test_repeat_pairs_are_mutual_and_height_limited():
    a = np.array([[0, 0, 0, 25, 10], [1, 3, 0, 25, 20], [2, 6, 0, 25, 30]], float)
    b = np.array([[0, .1, 0, 25, 8], [1, 3.1, 0, 30, 15], [2, 7.5, 0, 25, 25]], float)
    result = repeat_pairs(a, b)
    assert result == {'pairs': 1, 'mean_difference_nT': 2., 'rms_difference_nT': 2.}
    assert repeat_pairs(a[:0], b)['pairs'] == 0


def test_full_pinned_boulder_source_when_available():
    root = os.environ.get('GEOPHYSICS_BOULDER_SOURCE')
    if not root:
        pytest.skip('set GEOPHYSICS_BOULDER_SOURCE to the external pinned source directory')
    root = Path(root)
    result = audit(root/'BOUdata_processed.zip', root/'metadata_BOU_processed.xml')
    assert sum(f['rows'] for f in result['inventory'].values()) == 49371
    assert all(f['max_abs_tmi_closure_nT'] < 1e-9 for f in result['inventory'].values())
    assert result['field_inversion_eligible'] is False and result['geology_truth_known'] is False
    assert sum(v['pairs'] for v in result['repeat_by_nominal_height_m']['40'].values()) == 224
