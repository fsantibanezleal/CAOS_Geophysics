"""Generate fixed-partition browser parity controls with pinned Harmonica."""
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from gravity_transforms import fit_layer, support

stations = []
for iy in range(6):
    for ix in range(6):
        x, y = 100*ix + 3*(iy % 2), 100*iy + 2*(ix % 2)
        z = 100 + 2*ix + iy
        stations.append(dict(id=f"s-{iy}-{ix}", x=x, y=y, z=z,
                             value=3/(1+((x-230)**2+(y-270)**2)/40000), sigma=0.1+0.01*(ix % 3),
                             partition="holdout" if (iy, ix) in {(1, 2), (2, 3), (3, 2), (4, 3)} else "train"))
train = [s for s in stations if s["partition"] == "train"]
coords = tuple(np.array([s[k] for s in train]) for k in ("x", "y", "z"))
values, sigma = (np.array([s[k] for s in train]) for k in ("value", "sigma"))
with threadpool_limits(limits=1):
    engine, scale, transfer, _ = fit_layer(coords, values, sigma, 160, 0.01, 1e12)
    query = (np.array([250., 180., 1000.]), np.array([250., 280., 1000.]), np.array([200., 400., 200.]))
    keep, _, _, nearest = support(coords, query, 250)
    predictions = engine.predict(query)
    linear = (engine.jacobian(query, engine.points_)/scale) @ transfer
    sd = np.sqrt(np.sum((linear*sigma[None, :])**2, axis=1))
    correlation = 0.3 * np.ones((len(sigma), len(sigma))) + 0.7 * np.eye(len(sigma))
    covariance = correlation * sigma[:, None] * sigma[None, :]
    correlated_sd = np.sqrt(np.einsum("ij,ij->i", linear @ covariance, linear))
    out = dict(engine="harmonica==0.7.0", stations=stations,
               settings=dict(depth=160, damping=0.01, radius=250, spacing=100, height=400),
               coefficients=engine.coefs_.tolist(), sources=np.column_stack(engine.points_).tolist(),
               correlatedSigma=[float(s) if ok else None for s, ok in zip(correlated_sd, keep, strict=True)],
               query=[dict(x=float(x), y=float(y), z=float(z), value=float(v) if ok else None,
                           sigma=float(s) if ok else None, nearest=float(n))
                      for x,y,z,v,s,n,ok in zip(*query,predictions,sd,nearest,keep,strict=True)])
(ROOT / "frontend/src/api/gravity-equivalent-oracle.json").write_text(json.dumps(out, indent=2, allow_nan=False)+"\n", encoding="utf-8")
