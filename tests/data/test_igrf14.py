import hashlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from igrf14 import COEFFICIENT_SHA256, igrf14
from magnetic_reference_correction import IGRF_COLUMNS, correct_igrf_csv


# IAGA-VMOD/IGRF14eval sha_lib.py, commit 2899280ffbec7cae12e19fbcaa04ed9609092729.
@pytest.mark.parametrize('lat,lon,height,year,north,east,down', [
    (0, 0, 0, 2025, 27456.62176276022, -1926.54858286548, -15997.35290436313),
    (-33.45, -70.67, 0.6, 2020, 19465.49963297326, 456.46606126501, -13451.39733070248),
    (45, -75, 0.3, 2027.5, 18495.88705131785, -4187.09545446521, 49377.71116913034),
    (-90, 0, 0, 2030, 14238.24810967486, -8988.56770328538, -51367.79870173852),
    (60, 180, 400, 2013.25, 14751.99251578497, 1082.818786521, 42411.40934830947),
])
def test_matches_iaga_reference(lat, lon, height, year, north, east, down):
    result = igrf14(lat, lon, height, year)
    assert [result[k] for k in ('north_nt','east_nt','down_nt')] == pytest.approx([north,east,down], abs=1e-6)


def test_igrf_correction_binds_original_and_model():
    body = (','.join(IGRF_COLUMNS)+'\n10,20,L1,flight,100,1,50000,50003,50000,1,2,2,4,0,0,0,2025\n').encode()
    result = correct_igrf_csv(body, independent=True, reference='Base control')
    assert result['original_sha256'] == hashlib.sha256(body).hexdigest()
    assert result['mainFieldModel']['coefficientSha256'] == COEFFICIENT_SHA256
    assert result['rows'][0]['anomaly_nt'] == pytest.approx(49997-igrf14(0,0,0,2025)['total_nt'])
    assert result['rows'][0]['sigma_nt'] == 5
    with pytest.raises(ValueError):
        correct_igrf_csv(body, independent=False, reference='Base control')


@pytest.mark.parametrize('args', [(91,0,0,2025),(0,181,0,2025),(0,0,601,2025),(0,0,0,2031)])
def test_invalid_igrf_inputs(args):
    with pytest.raises(ValueError):
        igrf14(*args)
