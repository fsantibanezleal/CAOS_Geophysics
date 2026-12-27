import hashlib
import json
from pathlib import Path
import sys
import subprocess

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from magnetic_provider_grid import compare, verified, compare_user_gxf, read_user_gxf

ROOT = Path(__file__).resolve().parents[2]


def test_user_gxf_common_frame_bilinear_and_refusals():
    body=b'#POINTS\n2\n#ROWS\n2\n#PTSEPARATION\n10\n#RWSEPARATION\n10\n#TRANSFORM\n2,1,"nT"\n#GRID\n0 1\n2 3'
    result={'schema':'magnetic-flightline-process-result-2',
            'configuration':{'frame':{'crs':'metric'}},
            'source':{'value_unit':'nT','sensor_height_reference':'AGL','value_quantity':'anomaly'},
            'grid':{'x_easting_m':[5],'y_northing_m':[5],'values':[[7]],'support_mask':[[True]]}}
    receipt=compare_user_gxf(result,body,reference_crs='metric',height_reference='AGL',quantity='anomaly')
    assert receipt==dict(compared=1,excluded=0,mean=3,mae=3,rmse=3,differences=[[3]])
    with pytest.raises(ValueError,match='Matching'):
        compare_user_gxf(result,body,reference_crs='other',height_reference='AGL',quantity='anomaly')
    with pytest.raises(ValueError,match='compression'):
        read_user_gxf(body.replace(b'#GRID',b'#GTYPE\n3\n#GRID'))
    with pytest.raises(ValueError,match='overlapping'):
        compare_user_gxf(result,body.replace(b'#GRID',b'#DUMMY\n3\n#GRID'),
                         reference_crs='metric',height_reference='AGL',quantity='anomaly')
    with pytest.raises(ValueError,match='Matching'):
        compare_user_gxf(result,body,reference_crs='metric',height_reference='AGL',quantity='total')


def test_user_grid_cli_exclusive_output_and_hashes(tmp_path):
    result={'schema':'magnetic-flightline-process-result-2',
            'configuration':{'frame':{'crs':'metric'}},
            'source':{'value_unit':'nT','sensor_height_reference':'AGL','value_quantity':'anomaly'},
            'grid':{'x_easting_m':[5],'y_northing_m':[5],'values':[[7]],'support_mask':[[True]]}}
    parent,reference,output=(tmp_path/name for name in ('result.json','reference.gxf','out.json'))
    parent.write_text(json.dumps(result),encoding='utf-8')
    reference.write_bytes(b'#POINTS\n2\n#ROWS\n2\n#PTSEPARATION\n10\n#RWSEPARATION\n10\n#TRANSFORM\n2,1,"nT"\n#GRID\n0 1\n2 3')
    command=[sys.executable,'-B',str(ROOT/'scripts/compare_magnetic_user_grid.py'),
             '--result',str(parent),'--gxf',str(reference),'--reference-crs','metric',
             '--height-reference','AGL','--quantity','anomaly','--confirm-nt','--output',str(output)]
    subprocess.run(command,check=True,capture_output=True)
    receipt=json.loads(output.read_bytes())
    assert receipt['rmse']==3
    assert receipt['parentResultSha256']==hashlib.sha256(parent.read_bytes()).hexdigest()
    assert receipt['gridSha256']==hashlib.sha256(reference.read_bytes()).hexdigest()
    before=output.read_bytes()
    assert subprocess.run(command,capture_output=True).returncode==2
    assert output.read_bytes()==before


def test_pinned_provider_comparison_receipt():
    path = ROOT/'data/derived/field/amargosa/provider-grid-comparison-v1.json'
    body = path.read_bytes()
    assert hashlib.sha256(body).hexdigest() == '96f993a9cf98c0d4a2eec4f5dab2c7a8eb167830b21d03d5dd5be93c73ebfc09'
    receipt = json.loads(body)
    parent = ROOT/'data/derived/field/amargosa/amargosa-m03-20261111.json'
    assert receipt['parentResultSha256'] == hashlib.sha256(parent.read_bytes()).hexdigest()
    s = receipt['samples']
    d = np.array([v for row in s['difference_nt'] for v in row if v is not None])
    assert len(d) == receipt['compared'] == 2101
    assert np.mean(d) == pytest.approx(receipt['mean_nt'])
    assert np.sqrt(np.mean(d*d)) == pytest.approx(receipt['rmse_nt'])


def test_refuses_unbound_assets_and_frames(tmp_path):
    bad = tmp_path/'bad'
    bad.write_bytes(b'not a provider grid')
    with pytest.raises(ValueError, match='identity'):
        verified(bad, '0'*64, 100)
    with pytest.raises(ValueError, match='NAD27'):
        compare({'schema':'magnetic-flightline-process-result-2'}, bad, bad)
