"""Pinned native ERT equivalence checks for bounded geometric factors."""
import importlib.util
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
import ert


@unittest.skipUnless(importlib.util.find_spec("pygimli"), "requires pinned native pyGIMLi")
class GeometricFactorBatches(unittest.TestCase):
    def test_full_mesh_and_row_order_match_native_reference(self):
        import numpy as np
        import pygimli as pg
        from pygimli.physics import ert as native

        pg.utils.noCache(True)
        pg.setThreadCount(1)
        for relief in (0.0, 0.7):
            with self.subTest(relief=relief):
                data = pg.DataContainerERT()
                for i in range(16):
                    data.createSensor([2.0*i, 0.0, relief*math.sin(i/3)])
                rows = [(a, a+3*d, a+d, a+2*d)
                        for d in (1, 2, 3) for a in range(16-3*d)]
                data.resize(len(rows))
                for column, values in zip("abmn", zip(*rows)):
                    data[column] = list(values)
                mesh = native.createInversionMesh(data).createH2().createP2()
                expected = np.asarray(native.createGeometricFactors(
                    data, numerical=True, mesh=mesh, h2=False, p2=False))
                for batch in (1, 7, 32):
                    actual = ert.numerical_geometric_factors_batched(
                        pg, native, data, batch_rows=batch, refined_mesh=mesh)
                    # Native sparse solve ordering changes roundoff across schemes.
                    # This is 100x tighter than the existing 1e-5 flat oracle.
                    np.testing.assert_allclose(actual, expected, rtol=1e-7, atol=1e-10)

    def test_invalid_batch_is_refused_before_native_work(self):
        for batch in (0, 33, True):
            with self.assertRaises(ert.ERTError):
                ert.numerical_geometric_factors_batched(None, None, None, batch_rows=batch)

    def test_inverse_manager_limits_native_workers(self):
        import pygimli as pg
        from pygimli.physics import ert as native

        data = pg.DataContainerERT()
        manager = ert._bounded_ert_manager(native, data)
        self.assertEqual(manager.fop._core.threadCount(), 1)

    def test_inverse_forward_and_jacobian_match_native(self):
        import numpy as np
        import pygimli as pg
        from pygimli.physics import ert as native

        pg.utils.noCache(True)
        pg.setThreadCount(1)
        data = pg.DataContainerERT()
        for i in range(12):
            data.createSensor([float(i), 0.0])
        rows = [(a, a+3*d, a+d, a+2*d)
                for d in (1, 2, 3) for a in range(12-3*d)]
        data.resize(len(rows))
        for column, values in zip("abmn", zip(*rows)):
            data[column] = list(values)
        data["k"] = native.createGeometricFactors(data, numerical=False, forceFlatEarth=True)
        data["rhoa"] = np.linspace(90., 110., len(rows))
        data["err"] = np.full(len(rows), 0.03)
        mesh = native.createInversionMesh(data)
        results = []
        for manager in (native.ERTManager(data.copy(), sr=True),
                        ert._bounded_ert_manager(native, data.copy())):
            manager.fop._core.setThreadCount(1)
            model = np.asarray(manager.invert(data.copy(), mesh=pg.Mesh(mesh),
                maxIter=2, lam=20., verbose=False))
            results.append((model.copy(), np.asarray(manager.inv.response).copy(),
                            np.asarray(manager.coverage()).copy(),
                            np.asarray(manager.fop.jacobian()).copy()))
        for reference, actual in zip(results[0], results[1]):
            np.testing.assert_allclose(actual, reference, rtol=1e-8, atol=1e-10)


if __name__ == "__main__":
    unittest.main()
