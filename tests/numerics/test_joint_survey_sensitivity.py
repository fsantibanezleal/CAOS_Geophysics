"""Independent training-only sensitivity controls for supplied M11 data."""
import numpy as np
import pytest
import choclo.prism
from choclo.constants import VACUUM_MAGNETIC_PERMEABILITY as MU0

import joint_survey_compiled as compiled
import joint_survey_plan as planner
import joint_survey_sensitivity as sensitivity
from test_joint_survey_plan import request


def development(covariance=False):
    survey=request();plan=planner.plan_joint_survey(survey)
    dev={'plan_sha256':plan['plan_sha256']}
    for m in ('gravity','magnetic'):
        if covariance:
            survey[m]['noise'].update(kind='full_covariance',unit=survey[m]['unit']+'^2',cross_partition='possible_not_removed')
    plan=planner.plan_joint_survey(survey);dev['plan_sha256']=plan['plan_sha256']
    for m in ('gravity','magnetic'):
        s=plan[m];rows=np.r_[s['training_rows'],s['validation_rows']];n=len(rows)
        noise=np.eye(n)*2.+np.ones((n,n))*.2 if covariance else np.full(n,2.)
        observed=np.zeros(n)
        dev[m]={'rows':rows,'observed':observed,'noise_values':noise,
            'observations_sha256':planner._digest({'rows':rows,'observed':observed,'unit':s['unit'],'plan_sha256':plan['plan_sha256']}),
            'noise_sha256':planner._digest({'rows':rows,'noise_values':noise,'unit':s['noise']['unit'],
                'kind':s['noise']['kind'],'plan_sha256':plan['plan_sha256']})}
    return survey,dev


@pytest.mark.parametrize('covariance',[False,True])
def test_physical_finite_difference_and_independent_whitening(covariance):
    survey,dev=development(covariance)
    report=sensitivity.joint_development_sensitivity(survey,dev)
    problem=compiled.compile_joint_development({'schema':'joint-survey-compile-request-1',
        'survey_request':survey,'development':dev})
    for m,offset in (('gravity',0),('magnetic',problem.n)):
        rows=problem.plan[m]['training_rows'];columns=[];h=1e-3
        for j in range(problem.n):
            v=np.zeros(2*problem.n);v[offset+j]=h
            plus=problem.predict(problem.start+v)[m][rows]
            minus=problem.predict(problem.start-v)[m][rows]
            columns.append((plus-minus)/(2*h))
        jac=np.array(columns).T;noise=dev[m]['noise_values'];n=len(rows)
        white=np.linalg.solve(np.linalg.cholesky(noise[:n,:n]),jac) if covariance else jac/noise[:n,None]
        out=report['modalities'][m]
        np.testing.assert_allclose(out['column_norms'],np.sqrt(np.sum(white**2,axis=0)),rtol=2e-7,atol=1e-10)
        np.testing.assert_allclose(sum(x*x for x in out['singular_values']),np.sum(white**2),rtol=2e-7)
        assert out['nullity']>=problem.n-len(rows)
        assert out['training_row_ids']==rows.tolist()
    assert report['sealed_values_used'] is False and report['field_eligible'] is False


def test_rank_deficiency_and_large_matrix_limit():
    result=sensitivity._diagnose(np.array([[1.,2.,0.],[2.,4.,0.]]))
    assert result['rank']==1 and result['nullity']==2 and result['exact_zero_columns']==[2]
    result=sensitivity._diagnose(np.zeros((1,sensitivity.MAX_SVD_DIMENSION+1)))
    assert result['rank'] is None and result['rank_status']=='dimension_limit'
    with pytest.raises(ValueError): sensitivity._diagnose(np.array([[float('nan')]]))


def test_norms_against_independent_choclo_prisms():
    survey,dev=development()
    report=sensitivity.joint_development_sensitivity(survey,dev)
    mesh=survey['mesh']; widths=[mesh[k] for k in ('hx_m','hy_m','hz_m')]
    edges=[np.r_[mesh['origin_m'][i],mesh['origin_m'][i]+np.cumsum(w)] for i,w in enumerate(widths)]
    boxes=[]
    for full in np.flatnonzero(mesh['active']):
        ix=np.unravel_index(full,tuple(map(len,widths)),order='F')
        boxes.append(tuple(float(edges[a][ix[a]+j]) for a in range(3) for j in (0,1)))
    field=survey['magnetic']['inducing_field']
    inc,dec=np.deg2rad([field['inclination_deg'],field['declination_deg']])
    direction=np.array([np.cos(inc)*np.sin(dec),np.cos(inc)*np.cos(dec),-np.sin(inc)])
    magnetization=direction*field['amplitude_nt']*1e-9/MU0
    for m,prop in (('gravity','density'),('magnetic','susceptibility')):
        s=survey[m];rows=report['modalities'][m]['training_row_ids']
        if m=='gravity':
            jac=np.array([[choclo.prism.gravity_u(*r,*b,1.)*1e5 for b in boxes] for r in s['receivers_m'][rows]])
        else:
            jac=np.array([[np.dot(choclo.prism.magnetic_field(*r,*b,*magnetization),direction)*1e9
                           for b in boxes] for r in s['receivers_m'][rows]])
        jac*=survey['prior'][prop]['scale']
        jac/=dev[m]['noise_values'][:len(rows),None]
        np.testing.assert_allclose(report['modalities'][m]['column_norms'],np.sqrt(np.sum(jac**2,axis=0)),
                                   rtol=1e-6,atol=1e-9)
