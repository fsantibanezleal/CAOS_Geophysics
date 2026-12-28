"""Small analytical checks for the frozen BS-1 manuscript, without training."""
import importlib.util
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import velocity_validation as ray
import velocity_physics_refinement as physics


class BS1ManuscriptContract(unittest.TestCase):
    def test_frozen_evidence_bytes(self):
        path = ROOT / "manuscripts/geometry-normalized-traveltime-refinement-v001/build_analysis.py"
        spec = importlib.util.spec_from_file_location("bs1_analysis", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.load_evidence()

    def test_constant_slowness_feature_and_operator_lengths(self):
        for operator in ray.operators().values():
            a, q = operator["cell"], operator["oracle"]
            np.testing.assert_allclose(a.sum(axis=1), q.sum(axis=1), atol=1e-9)
            v0 = ray.background().ravel()
            delta = 1e-6
            observed = a @ (1 / v0 + delta)
            features = physics.input_features(observed, a).reshape(2, -1)
            supported = a.sum(axis=0) > 0
            expected = np.where(supported, -v0 ** 2 * delta / 400, 0)
            np.testing.assert_allclose(features[0], expected, rtol=1e-6, atol=1e-8)
            self.assertEqual(float(features[1].max()), 1.0)

    def test_reference_matches_scaled_normal_equations(self):
        ops = ray.operators()
        a = ops["A"]["cell"]
        s0 = 1 / ray.background().ravel()
        y = a @ s0 + np.linspace(-1e-5, 1e-5, len(a))
        cohort = {"velocity": np.empty((1, 16, 16)), "acquisition": np.array(["A"]),
                  "observed": y[None, :]}
        prediction = ray.classical_predict(cohort, ops, 100).ravel()
        b = a / 10
        rhs = b.T @ ((y - a @ s0) / 0.01)
        normal = b.T @ b + 100 * ray._difference_gram() + 0.01 * np.eye(256)
        correction = (1 / prediction - s0) * 1000
        np.testing.assert_allclose(normal @ correction, rhs, rtol=1e-6, atol=1e-8)

    def test_normalized_kernel_and_noise_propagation(self):
        for operator in ray.operators().values():
            a = operator["cell"]
            lengths = a.sum(axis=1)
            coverage = a.sum(axis=0)
            active = coverage > 0
            h = (a[:, active].T / coverage[active, None]) / lengths[None, :]
            sigma = 0.001
            covariance = sigma ** 2 * h @ h.T
            expected_variance = (sigma / coverage[active]) ** 2 * np.sum(
                (a[:, active] / lengths[:, None]) ** 2, axis=0
            )
            np.testing.assert_allclose(np.diag(covariance), expected_variance)
            normalized = a[:, active] / np.sqrt(coverage[active])[None, :]
            kernel = (normalized.T / lengths) @ normalized
            eigenvalues = np.linalg.eigvalsh(kernel)
            self.assertGreaterEqual(float(eigenvalues.min()), -1e-10)
            self.assertLessEqual(float(eigenvalues.max()), 1 + 1e-10)
            self.assertLessEqual(int(np.sum(eigenvalues > 1e-10)), len(a))


if __name__ == "__main__":
    unittest.main()
