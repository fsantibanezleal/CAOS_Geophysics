"""Independent small-system checks of the exploratory simultaneous update."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "bs1_sirt", ROOT / "manuscripts/geometry-normalized-traveltime-refinement-v001/run_sirt_comparison.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SirtComparisonTest(unittest.TestCase):
    def test_one_step_matches_explicit_matrix(self):
        a = np.array([[2., 1., 0.], [1., 3., 0.]])
        initial = np.array([0.0005, 0.0005, 0.0005])
        y = np.array([0.0017, 0.0018])
        expected = initial + np.linalg.pinv(np.diag(a.sum(axis=0))) @ a.T @ (
            (y - a @ initial) / a.sum(axis=1)
        )
        np.testing.assert_allclose(1 / module.sirt(a, y, initial, 1)[0], expected)
        self.assertEqual(module.sirt(a, y, initial, 1)[0, 2], 1 / initial[2])

    def test_consistent_system_converges_and_bounds_hold(self):
        a = np.array([[2., 1.], [1., 3.]])
        truth = np.array([0.00045, 0.00055])
        prediction = module.sirt(a, a @ truth, np.array([0.0005, 0.0005]), 200)[0]
        np.testing.assert_allclose(1 / prediction, truth, atol=1e-12)
        clipped = module.sirt(a, np.array([10., -10.]), truth, 3)
        self.assertTrue(np.all((clipped >= 1400) & (clipped <= 4000)))

    def test_invalid_operator_rejected(self):
        with self.assertRaises(ValueError):
            module.sirt(np.zeros((1, 2)), np.zeros(1), np.ones(2), 1)

    def test_invalid_inputs_fail_closed(self):
        a = np.array([[1., 0.]])
        initial = np.array([0.0005, 0.0006])
        for observed, start, steps in (([np.nan], initial, 1), ([1., 2.], initial, 1),
                                       ([1.], [0., 0.0006], 1), ([1.], initial, 1.5),
                                       ([1.], initial, True)):
            with self.subTest(observed=observed, start=start, steps=steps):
                with self.assertRaises(ValueError):
                    module.sirt(a, observed, start, steps)

    def test_unobserved_cell_retains_reference_under_clipping(self):
        initial = np.array([0.0005, 0.0006])
        result = module.sirt([[1., 0.]], [10.], initial, 4)[0]
        self.assertAlmostEqual(result[0], 1400.)
        self.assertAlmostEqual(1 / result[1], initial[1])


if __name__ == "__main__":
    unittest.main()
