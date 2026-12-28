"""Training-only physical sensitivity diagnostics for admitted M11 development data."""
import numpy as np

import joint_survey_compiled as compiled
import joint_survey_plan as planner

MAX_SVD_DIMENSION = 512


def _diagnose(matrix):
    """Column norms and bounded numerical rank of a whitened, scaled Jacobian."""
    if type(matrix) is not np.ndarray or matrix.dtype != np.float64 or matrix.ndim != 2 or not all(matrix.shape):
        raise ValueError('sensitivity: nonempty float64 matrix required')
    if not np.isfinite(matrix).all(): raise ValueError('sensitivity: nonfinite matrix')
    with np.errstate(over='raise',invalid='raise'):
        norms=np.linalg.norm(matrix,axis=0)
    if not np.isfinite(norms).all(): raise ValueError('sensitivity: nonfinite column norms')
    rows,columns=matrix.shape
    result={'training_rows':rows,'active_cells':columns,'column_norms':norms.tolist(),
            'exact_zero_columns':np.flatnonzero(norms==0).tolist(),
            'rank':None,'nullity':None,'rank_tolerance':None,'singular_values':None,
            'rank_status':'dimension_limit'}
    if max(rows,columns)<=MAX_SVD_DIMENSION:
        singular=np.linalg.svd(matrix,compute_uv=False)
        if not np.isfinite(singular).all(): raise ValueError('sensitivity: nonfinite singular values')
        tolerance=float(np.finfo(np.float64).eps*max(rows,columns)*singular[0])
        rank=int(np.count_nonzero(singular>tolerance))
        result.update(rank=rank,nullity=columns-rank,rank_tolerance=tolerance,
                      singular_values=singular.tolist(),rank_status='computed')
    return result


def joint_development_sensitivity(survey_request,development):
    """Admit actual native data and compute unregularized marginal training sensitivities.

    No sealed observations, regularizer, coupling or model recovery enter this diagnostic.
    """
    problem=compiled.compile_joint_development({'schema':'joint-survey-compile-request-1',
        'survey_request':survey_request,'development':development})
    out={}
    for modality,prop in (('gravity','density'),('magnetic','susceptibility')):
        out[modality]=_diagnose(problem.A[modality])
        out[modality].update(property_scale=problem.plan['prior'][prop]['scale'],
            property_unit='kg/m3' if modality=='gravity' else 'SI',
            training_row_ids=problem.plan[modality]['training_rows'].tolist(),
            cross_partition=problem.plan[modality]['noise']['cross_partition'])
    return {'schema':'joint-survey-training-sensitivity-1','plan_sha256':problem.plan['plan_sha256'],
        'development_sha256':problem.development_sha256,
        'active_full_indices':np.flatnonzero(problem.plan['mesh']['active']).tolist(),
        'rank_dimension_limit':MAX_SVD_DIMENSION,'modalities':out,
        'interpretation':'Column norms are whitened response per unit declared property scale. '
            'Numerical rank uses eps * max(shape) * largest singular value. Neither measures geological resolution.',
        'sealed_values_used':False,'inverse_completed':False,'field_eligible':False}
