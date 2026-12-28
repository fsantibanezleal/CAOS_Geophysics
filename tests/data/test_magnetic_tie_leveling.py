from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from magnetic_tie_leveling import level_magnetic_ties, leveled_samples


def crossing(tie, difference, height=0):
    return dict(line_a='F',role_a='flight',line_b=tie,role_b='tie',easting_m=1,northing_m=2,
                value_a=100+difference,value_b=100,sensor_height_difference_a_minus_b_m=height)


def test_heldout_ties_do_not_influence_offsets():
    a = level_magnetic_ties([crossing('T1',7),crossing('T2',8),crossing('T3',99,4)], ['F'], ['T2'], 1)
    b = level_magnetic_ties([crossing('T1',7),crossing('T2',999),crossing('T3',99,4)], ['F'], ['T2'], 1)
    assert a['offsets'] == b['offsets'] == [dict(flight='F',trainingCount=1,offset=7)]
    assert a['validation'] == dict(total=1,supported=1,beforeRmse=8,afterRmse=1)
    assert a['residuals'][2]['correctedDifference'] is None
    assert leveled_samples([dict(line_id='F',role='flight',value=107)],a)[0]['value'] == 100


def test_missing_training_support_refuses_export():
    fit = level_magnetic_ties([crossing('T1',7,4),crossing('T2',8)], ['F'], ['T2'], 1)
    assert fit['offsets'][0]['offset'] is None
    with pytest.raises(ValueError):
        leveled_samples([dict(line_id='F',role='flight',value=107)],fit)
