"""Recompute selected SIRT evidence independently of the comparison solver."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "manuscripts/geometry-normalized-traveltime-refinement-v001"
sys.path.insert(0, str(ROOT / "data-pipeline"))
import velocity_physics_refinement as generator
import velocity_validation as ray


class SirtEvidenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads((PAPER / "generated/sirt-comparison.json").read_bytes())
        cls.primary_bytes = (PAPER / "data/primary-receipt.json").read_bytes()
        cls.primary = json.loads(cls.primary_bytes)

    def test_receipt_identity_and_paired_intervals(self):
        self.assertEqual(hashlib.sha256(self.primary_bytes).hexdigest(),
                         self.result["primary_receipt_sha256"])
        for i, name in enumerate(("id_test", "family_only", "acquisition_only", "joint_ood")):
            saved = self.result["cohorts"][name]
            original = self.primary["cohorts"][name]
            self.assertEqual(saved["manifest_sha256"], original["manifest_sha256"])
            self.assertEqual([r["id"] for r in saved["per_case"]],
                             [r["id"] for r in original["per_record"]])
            for j, (metric, learned_key) in enumerate((
                    ("velocity_rmse_m_s", "learned_velocity_rmse_m_s"),
                    ("time_rmse_ms", "learned_oracle_rmse_ms"))):
                x = np.array([r[learned_key] for r in original["per_record"]])
                y = np.array([r[metric] for r in saved["per_case"]])
                recorded = saved["paired_ratios"][metric]
                self.assertAlmostEqual(x.mean() / y.mean(), recorded["ratio"], places=12)
                rng = np.random.Generator(np.random.PCG64(6120326 + 2 * i + j))
                indices = rng.integers(0, len(x), size=(20000, len(x)))
                ratios = np.sum(x[indices], axis=1) / np.sum(y[indices], axis=1)
                np.testing.assert_allclose(np.quantile(ratios, [0.025, 0.975]),
                                           recorded["ci95"], rtol=1e-12)

    def test_joint_case_via_explicit_iteration_matrix(self):
        ops = ray.operators()
        data = generator.make_cohort("joint_ood", ops)
        record = data["records"][0]
        saved = self.result["cohorts"]["joint_ood"]["per_case"][0]
        self.assertEqual(record["id"], saved["id"])
        op = ops[record["acquisition"]]
        a = op["cell"].astype(np.float64)
        lengths = a.sum(axis=1)
        coverage = a.sum(axis=0)
        inverse_coverage = np.divide(1., coverage, out=np.zeros_like(coverage), where=coverage > 0)
        # Independently form the affine map s -> (I - B A)s + B t.
        backproject = (inverse_coverage[:, None] * a.T) / lengths[None, :]
        transition = np.eye(a.shape[1]) - backproject @ a
        forcing = backproject @ data["observed"][0]
        slowness = 1. / ray.background().ravel().astype(np.float64)
        for _ in range(self.result["selected_iterations"]):
            slowness = np.clip(transition @ slowness + forcing, 1. / 4000, 1. / 1400)
        velocity = 1. / slowness
        model_error = np.sqrt(np.mean((velocity - data["velocity"][0].ravel()) ** 2))
        time_error = 1000 * np.sqrt(np.mean((op["oracle"] @ slowness - data["observed"][0]) ** 2))
        np.testing.assert_allclose([model_error, time_error],
                                   [saved["velocity_rmse_m_s"], saved["time_rmse_ms"]], rtol=1e-10)

    def test_equal_data_do_not_identify_unequal_models(self):
        a = np.array([[1., 1.], [2., 2.]])
        s = np.array([0.0005, 0.0005])
        null = np.array([0.0001, -0.0001])
        np.testing.assert_allclose(a @ (s + null), a @ s, atol=1e-15)
        self.assertGreater(np.linalg.norm(1 / (s + null) - 1 / s), 0)


if __name__ == "__main__":
    unittest.main()
