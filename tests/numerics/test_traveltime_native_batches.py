"""Compare bounded native Dijkstra derivatives and inversion to the native reference."""
import importlib.util
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
import traveltime


@unittest.skipUnless(importlib.util.find_spec("pygimli"), "requires pinned native pyGIMLi")
class DijkstraBatches(unittest.TestCase):
    def fixture(self):
        import numpy as np
        import pygimli as pg
        from pygimli.physics import traveltime as tt

        pg.utils.noCache(True)
        pg.setThreadCount(1)
        data = tt.DataContainerTT()
        for x in range(0, 21, 2):
            data.createSensor([float(x), 0.0])
        # Interleaved rows exercise the scatter back to original order.
        pairs = [(s, g) for g in range(1, 11) for s in (0, 2, 4, 6, 8) if s != g]
        data.resize(len(pairs))
        data["s"], data["g"] = map(list, zip(*pairs))
        data["t"] = [abs(s-g)*2 / (1000.0 if g < 6 else 1200.0) for s, g in pairs]
        data["err"] = np.full(len(pairs), 0.0001)
        mesh = pg.createGrid(x=np.arange(-2., 23., 2.), y=np.arange(-10., 1., 2.))
        return data, mesh

    def test_native_derivatives_and_inverse_match(self):
        import numpy as np
        import pygimli as pg
        from pygimli.physics import traveltime as tt

        data, mesh = self.fixture()
        results = []
        for fop in (None, traveltime.bounded_dijkstra_fop(shots_per_batch=2)):
            if fop is not None:
                self.assertEqual(fop._core.threadCount(), 1)
            manager = tt.TravelTimeManager(data.copy(), fop=fop, secNodes=1)
            inner = manager.inv.inv
            inner.setMaxCGLSIter(traveltime.CGLS_MAX_ITER)
            inner.setCGLSTolerance(traveltime.CGLS_TOLERANCE)
            velocity = np.asarray(manager.invert(data.copy(), mesh=pg.Mesh(mesh),
                startModel=1000., limits=[500., 2000.], lam=20., maxIter=3, verbose=False))
            if fop is not None:
                self.assertTrue(hasattr(fop, "_batch_jacobian"), "inverse bypassed bounded derivative")
            jac = pg.utils.sparseMatrix2coo(manager.fop.jacobian()).toarray()
            results.append((velocity.copy(), np.asarray(manager.inv.response).copy(),
                            np.asarray(manager.rayCoverage()).copy(), jac))
        for reference, actual in zip(results[0], results[1]):
            np.testing.assert_allclose(actual, reference, rtol=1e-8, atol=1e-10)

    def test_invalid_batch_refused(self):
        for value in (0, 33, True):
            with self.assertRaises(traveltime.TraveltimeError):
                traveltime.bounded_dijkstra_fop(shots_per_batch=value)


if __name__ == "__main__":
    unittest.main()
