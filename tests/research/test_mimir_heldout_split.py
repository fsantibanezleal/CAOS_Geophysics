from __future__ import annotations

import runpy
from pathlib import Path

import numpy as np
import pytest


RUNNER = Path(__file__).resolve().parents[2] / "scripts" / "research" / "run_mimir_heldout.py"
RUNNER_MODULE = runpy.run_path(str(RUNNER))
source_group_partitions = RUNNER_MODULE["source_group_partitions"]
eikonal_fmm_predictions = RUNNER_MODULE["eikonal_fmm_predictions"]


def crosswell_acquisition() -> tuple[np.ndarray, np.ndarray]:
    left = np.column_stack((np.full(12, -4.5), np.linspace(-4.5, 4.5, 12)))
    top = np.column_stack((np.linspace(-4.5, 4.5, 12), np.full(12, -4.5)))
    left_receivers = np.column_stack((np.full(12, 4.5), np.linspace(-4.5, 4.5, 12)))
    top_receivers = np.column_stack((np.linspace(-4.5, 4.5, 12), np.full(12, 4.5)))
    sources = np.concatenate((np.repeat(left, 12, axis=0), np.repeat(top, 12, axis=0)))
    receivers = np.concatenate((np.tile(left_receivers, (12, 1)), np.tile(top_receivers, (12, 1))))
    return sources, receivers


def test_split_withholds_whole_source_gathers_in_three_disjoint_strata() -> None:
    sources, _ = crosswell_acquisition()

    train, validation, test = source_group_partitions(sources, seed=17)

    train_groups = set(map(tuple, np.unique(sources[train], axis=0)))
    validation_groups = set(map(tuple, np.unique(sources[validation], axis=0)))
    test_groups = set(map(tuple, np.unique(sources[test], axis=0)))
    assert train.any() and validation.any() and test.any()
    assert train.sum() + validation.sum() + test.sum() == len(sources)
    assert not train_groups & validation_groups
    assert not train_groups & test_groups
    assert not validation_groups & test_groups
    assert (len(train_groups), len(validation_groups), len(test_groups)) == (11, 6, 6)
    for mask, groups in ((train, train_groups), (validation, validation_groups), (test, test_groups)):
        for sx, sz in groups:
            selected = mask & np.all(sources == (sx, sz), axis=1)
            assert np.count_nonzero(selected) in (12, 24)


def test_three_way_split_is_deterministic_for_a_fixed_seed() -> None:
    sources, _ = crosswell_acquisition()
    first = source_group_partitions(sources, seed=23)
    second = source_group_partitions(sources, seed=23)
    assert all(np.array_equal(a, b) for a, b in zip(first, second, strict=True))


@pytest.mark.parametrize("fraction", [0.0, 1.0, -0.1, 1.1])
def test_split_rejects_invalid_validation_fraction(fraction: float) -> None:
    with pytest.raises(ValueError, match="strictly between"):
        sources, _ = crosswell_acquisition()
        source_group_partitions(sources, validation_fraction=fraction)


def test_split_rejects_geometry_without_two_source_walls() -> None:
    sources = np.repeat(np.column_stack((np.full(8, -4.5), np.linspace(-4.5, 4.5, 8))), 3, axis=0)
    with pytest.raises(ValueError, match="source-wall stratum"):
        source_group_partitions(sources)


@pytest.mark.parametrize("validation_fraction,test_fraction", [
    (0.0, 0.25), (0.25, 0.0), (0.8, 0.3), (1.1, 0.1), (0.1, 1.1),
])
def test_partition_rejects_invalid_combined_fractions(
    validation_fraction: float,
    test_fraction: float,
) -> None:
    sources, _ = crosswell_acquisition()
    with pytest.raises(ValueError):
        source_group_partitions(
            sources, validation_fraction=validation_fraction,
            test_fraction=test_fraction,
        )


def test_eikonal_oracle_rejects_non_square_cells() -> None:
    from types import SimpleNamespace

    spec = SimpleNamespace(
        nx=5, nz=3, domain_x=(0.0, 4.0), domain_z=(0.0, 4.0),
    )
    with pytest.raises(ValueError, match="square cells"):
        eikonal_fmm_predictions(
            np.full((3, 5), 2.0), np.array([[0.0, 0.0]]),
            np.array([[4.0, 4.0]]), spec,
        )


def test_eikonal_oracle_matches_constant_velocity_travel_time_scale() -> None:
    from types import SimpleNamespace

    spec = SimpleNamespace(
        nx=21, nz=21, domain_x=(0.0, 10.0), domain_z=(0.0, 10.0),
    )
    prediction = eikonal_fmm_predictions(
        np.full((21, 21), 2.0), np.array([[0.0, 0.0]]),
        np.array([[10.0, 10.0]]), spec,
    )
    analytic = np.sqrt(2.0) * 10.0 / 2.0
    assert prediction.shape == (1,)
    assert np.isfinite(prediction).all()
    assert abs(prediction[0] - analytic) < 0.7
