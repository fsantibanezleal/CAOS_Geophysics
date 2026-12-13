from __future__ import annotations

import runpy
from pathlib import Path

import numpy as np
import pytest


RUNNER = Path(__file__).resolve().parents[2] / "scripts" / "research" / "run_mimir_heldout.py"
source_group_split = runpy.run_path(str(RUNNER))["source_group_split"]


def crosswell_acquisition() -> tuple[np.ndarray, np.ndarray]:
    left = np.column_stack((np.full(12, -4.5), np.linspace(-4.5, 4.5, 12)))
    top = np.column_stack((np.linspace(-4.5, 4.5, 12), np.full(12, -4.5)))
    left_receivers = np.column_stack((np.full(12, 4.5), np.linspace(-4.5, 4.5, 12)))
    top_receivers = np.column_stack((np.linspace(-4.5, 4.5, 12), np.full(12, 4.5)))
    sources = np.concatenate((np.repeat(left, 12, axis=0), np.repeat(top, 12, axis=0)))
    receivers = np.concatenate((np.tile(left_receivers, (12, 1)), np.tile(top_receivers, (12, 1))))
    return sources, receivers


def test_split_withholds_whole_source_gathers_in_both_strata() -> None:
    sources, receivers = crosswell_acquisition()

    train, heldout = source_group_split(sources, seed=17)

    train_groups = set(map(tuple, np.unique(sources[train], axis=0)))
    heldout_groups = set(map(tuple, np.unique(sources[heldout], axis=0)))
    assert train.any() and heldout.any()
    assert train.sum() + heldout.sum() == len(sources)
    assert not train_groups & heldout_groups
    assert len(train_groups) == 17
    assert len(heldout_groups) == 6
    for sx, sz in heldout_groups:
        selected = heldout & np.all(sources == (sx, sz), axis=1)
        assert np.count_nonzero(selected) in (12, 24)


def test_split_is_deterministic_for_a_fixed_seed() -> None:
    sources, receivers = crosswell_acquisition()
    first = source_group_split(sources, seed=23)
    second = source_group_split(sources, seed=23)
    assert np.array_equal(first[0], second[0])
    assert np.array_equal(first[1], second[1])


@pytest.mark.parametrize("fraction", [0.0, 1.0, -0.1, 1.1])
def test_split_rejects_invalid_validation_fraction(fraction: float) -> None:
    with pytest.raises(ValueError, match="strictly between"):
        sources, _ = crosswell_acquisition()
        source_group_split(sources, fraction)


def test_split_rejects_geometry_without_two_source_walls() -> None:
    sources = np.repeat(np.column_stack((np.full(8, -4.5), np.linspace(-4.5, 4.5, 8))), 3, axis=0)
    receivers = np.column_stack((np.full(len(sources), 4.5), np.repeat(np.linspace(-4.5, 4.5, 8), 3)))
    with pytest.raises(ValueError, match="source-wall stratum"):
        source_group_split(sources)
