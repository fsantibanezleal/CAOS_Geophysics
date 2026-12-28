"""Regenerate browser parity controls from the pinned native M01 engine.

All values are authored synthetic controls, not field measurements.
"""
import json
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
helpers = runpy.run_path(str(ROOT / "tests/numerics/test_gravity_processing.py"))
survey, config, terrain = (helpers[k] for k in ("survey", "config", "terrain"))
process = helpers["process_survey"]

data = survey(4)
data["metadata"]["height_datum"] = "orthometric"
data["metadata"]["geoid_model"] = "Authored synthetic geoid control"
for r, receiver, surface, geoid in zip(data["stations"], [0, 1234, 5000, 100], [0, 1200, 4100, 50], [0, 32, -20, 12], strict=True):
    r.update(receiver_height_m=receiver, surface_height_m=surface, geoid_m=geoid,
             geoid_sigma_m=0.7, receiver_sigma_m=0.2, surface_sigma_m=0.3, latitude_sigma_deg=0.001)
data["stations"][2].update(surface_height_m=4100)
residual = terrain(data["stations"], additions_mgal=[-2, 0, 3.5, 1], sigma_mgal=[0.2, 0, 0.5, 0.1])
cases = []
for target, model in [("gravity_disturbance", "independent_first_order"),
                      ("bouguer_disturbance", "conservative_marginals"),
                      ("terrain_adjusted_disturbance", "conservative_marginals")]:
    options = config(target, uncertainty_model=model, density_sigma_kg_m3=20,
                     **({"terrain": residual} if target == "terrain_adjusted_disturbance" else {}))
    result = process(data, options)
    cases.append(dict(target=target, model=model, values=result["qc"]["derived_mgal"],
                      sigma=result["processing"]["uncertainty_mgal"]))
out = dict(stations=data["stations"], terrain=residual, cases=cases, engine="gravity_processing.process_survey")
destination = ROOT / "frontend/src/api/gravity-height-terrain-oracle.json"
destination.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="utf-8")
