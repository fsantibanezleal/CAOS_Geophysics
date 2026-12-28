"""Controls for the fixed acquisition comparison."""
import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("acquisition", ROOT / "scripts/experiment_m04_development_acquisition.py")
experiment = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(experiment)


def test_bracketing_preserves_count_and_validation_geometry():
    validation = experiment.coordinates(experiment.VALIDATION_LINES)
    assert validation.shape == (80, 3)
    for lines in experiment.TRAIN_LINES.values():
        assert len(lines) == 8
        points = experiment.coordinates(lines)
        assert points.shape == (160, 3)
        assert set(lines).isdisjoint(experiment.VALIDATION_LINES)
        assert np.array_equal(points[:20, 0], validation[:20, 0])
        assert np.array_equal(points[:20, 2], validation[:20, 2])
    bracketed = experiment.TRAIN_LINES["bracketed"]
    for line in experiment.VALIDATION_LINES:
        assert max(x for x in bracketed if x < line) == line-.5
        assert min(x for x in bracketed if x > line) == line+.5


def test_mesh_and_scientific_settings_are_fixed():
    assert experiment.FACTORS == (1, 1, 2)
    assert experiment.mesh.SD == .3
    assert experiment.mesh.BETA == 1.
    assert len(experiment.mesh.geometry(experiment.FACTORS)[0]) == 384
