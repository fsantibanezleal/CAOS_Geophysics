from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_independent_study as study


def test_geometry_seals_disjoint_partitions_without_values():
    acquisition, geometry, points = study.geometry()
    raw = study.canonical(study.document([0.]*len(points), b'geometry-only', acquisition, geometry))
    plan = study.plan_geometry(study.parse_request(raw))
    assert plan['eligibility']['local_processing']
    outer = set(plan['partition']['outer_rows']['data'])
    development = set(plan['partition']['development_rows']['data'])
    assert len(points) == 512 and outer and not outer.intersection(development)
    for fold in plan['partition']['folds']:
        assert not outer.intersection(fold['fit_rows']['data'])
        assert not outer.intersection(fold['validation_rows']['data'])


def test_prisms_are_inside_declared_box_and_noise_is_positive():
    assert study.SD > 0
    for bounds, chi in study.BODIES:
        assert 0 < chi < .1
        for axis in range(3):
            lo, hi = bounds[2*axis:2*axis+2]
            assert study.ORIGIN[axis] <= lo < hi <= study.ORIGIN[axis] + sum(study.WIDTHS[axis])
