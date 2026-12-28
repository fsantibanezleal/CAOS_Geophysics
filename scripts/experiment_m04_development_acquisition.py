"""One fixed comparison of line placement on a new synthetic M04 control."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys
from time import monotonic

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import experiment_m04_development_mesh as mesh

SEED = 963421
TRAIN_LINES = {"baseline": (0, 1, 3, 4, 6, 7, 9, 10),
               "bracketed": (1.5, 2.5, 4.5, 5.5, 7.5, 8.5, 10.5, 11.5)}
VALIDATION_LINES = (2, 5, 8, 11)
BODIES = [((-545., -245., -650., -315., -875., -380.), 2.2),
          ((125., 475., 160., 550., -1160., -690.), 2.5)]
FACTORS = (1, 1, 2)


def coordinates(lines):
    return np.array([[-710.+71.*s, -800.+145.*line, 72.+7.*(s % 4)]
                     for line in lines for s in range(20)])


def inputs():
    validation = coordinates(VALIDATION_LINES)
    training = {name: coordinates(lines) for name, lines in TRAIN_LINES.items()}
    rng_train, rng_validation = [np.random.Generator(np.random.PCG64(seed))
                                  for seed in np.random.SeedSequence(SEED).spawn(2)]
    train_noise = rng_train.normal(0., mesh.SD, len(training["baseline"]))
    validation_noise = rng_validation.normal(0., mesh.SD, len(validation))

    def clean(points):
        return sum(mesh.oracle.physical_matrix(points, [bounds], mesh.FIELD)[:, 0]*q for bounds, q in BODIES)

    valid_clean = clean(validation)
    return training, validation, {k: clean(p)+train_noise for k, p in training.items()}, \
        valid_clean+validation_noise, valid_clean


def source_hashes():
    return {p.name: mesh.oracle.sha(p.read_bytes()) for p in
            (Path(__file__), Path(mesh.__file__), Path(mesh.oracle.__file__))}


def rms(values):
    return float(np.sqrt(np.mean(values**2)))


def run(output):
    output = output.resolve()
    if not output.is_relative_to(Path("E:/_Temp").resolve()) or output.is_relative_to(ROOT):
        raise ValueError("Output must be under E:/_Temp")
    output.mkdir(parents=True, exist_ok=False)
    design = {"schema": "m04-acquisition-design-1", "seed": SEED, "train_lines": TRAIN_LINES,
              "validation_lines": VALIDATION_LINES, "bodies_bounds_and_q": BODIES,
              "field": mesh.FIELD, "mesh_factors": FACTORS, "beta": mesh.BETA,
              "sd_nT": mesh.SD, "lengths_m": mesh.LENGTHS.tolist(), "bounds_q": [0., 10.],
              "source_sha256": source_hashes(),
              "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "choclo")},
              "outer_partition": False}
    mesh.write_once(output / "design.json", design)
    training, validation, observations, valid_observed, valid_clean = inputs()
    bounds, volumes, faces = mesh.geometry(FACTORS)
    reg = mesh.penalty_matrix(volumes, faces)
    av = mesh.oracle.physical_matrix(validation, bounds, mesh.FIELD)
    results = {}
    for name, points in training.items():
        start = monotonic()
        a = mesh.oracle.physical_matrix(points, bounds, mesh.FIELD)
        q, certificate = mesh.fit_l2(a, observations[name], reg)
        mesh.write_once(output / (name + "-model.json"), q.tolist())
        residual = valid_observed-av @ q
        results[name] = {**certificate, "train_rms_nT": rms(observations[name]-a @ q),
                         "validation_rms_nT": rms(residual), "clean_validation_rms_nT": rms(valid_clean-av @ q),
                         "validation_phi_d": float(np.sum((residual/mesh.SD)**2)),
                         "line_rms_nT": {str(line): rms(residual[i*20:(i+1)*20])
                                         for i, line in enumerate(VALIDATION_LINES)},
                         "training_observations_sha256": mesh.oracle.sha(observations[name].astype("<f8").tobytes()),
                         "seconds": monotonic()-start}
    report = {"schema": "m04-acquisition-result-1", "design_sha256": mesh.oracle.sha((output/"design.json").read_bytes()),
              "validation_observations_sha256": mesh.oracle.sha(valid_observed.astype("<f8").tobytes()),
              "validation_zero_rms_nT": rms(valid_observed), "results": results,
              "outer_scored": False, "field_accepted": False, "method_accepted": False}
    mesh.write_once(output / "report.json", report)
    return report


def audit(folder):
    from magnetic_forward import ENGINE, FRAME, forward_magnetic

    design = json.loads((folder/"design.json").read_bytes())
    report = json.loads((folder/"report.json").read_bytes())
    if mesh.oracle.sha((folder/"design.json").read_bytes()) != report["design_sha256"] or design["source_sha256"] != source_hashes():
        raise ValueError("Design or source identity differs")
    training, validation, observations, valid_observed, valid_clean = inputs()
    if mesh.oracle.sha(valid_observed.astype("<f8").tobytes()) != report["validation_observations_sha256"]:
        raise ValueError("Validation observations differ")
    bounds, volumes, faces = mesh.geometry(FACTORS)
    widths = [np.repeat(np.asarray(w)/factor, factor) for w, factor in zip(mesh.WIDTHS, FACTORS)]
    results = {}
    for name, points in training.items():
        q = np.asarray(json.loads((folder/(name+"-model.json")).read_bytes()), dtype=np.float64)
        recorded = report["results"][name]
        if mesh.oracle.sha(q.astype("<f8").tobytes()) != recorded["model_sha256"] or np.any((q < 0) | (q > 10)):
            raise ValueError("Model identity or bounds differ")
        if mesh.oracle.sha(observations[name].astype("<f8").tobytes()) != recorded["training_observations_sha256"]:
            raise ValueError("Training observations differ")
        xyz = np.vstack((points, validation))
        direct = mesh.oracle.physical_matrix(xyz, bounds, mesh.FIELD)
        request = {"schema": "magnetic-prism-forward-request-1", "engine": ENGINE, "frame": dict(FRAME),
                   "mesh": {"origin_m": np.array(mesh.ORIGIN), "hx_m": widths[0], "hy_m": widths[1],
                            "hz_m": widths[2], "active": np.ones(len(q), dtype=bool)},
                   "receivers_m": xyz, "susceptibility_si": .01*q,
                   "inducing_field": {"amplitude_nt": mesh.FIELD["F_nT"], "inclination_deg": mesh.FIELD["I_deg"],
                                      "declination_deg": mesh.FIELD["D_deg"]}}
        production = forward_magnetic(request)["linear_tmi_nt"]
        difference = float(np.max(abs(production-direct@q)))
        count = len(points)
        pm, gm = mesh.oracle.penalty(q, np.zeros_like(q), volumes, faces, mesh.LENGTHS)
        a = direct[:count] / mesh.SD
        y = observations[name] / mesh.SD
        gradient = 2*a.T@(a@q-y) + mesh.BETA*gm
        projected = gradient.copy()
        projected[(q == 0) & (gradient > 0)] = 0
        projected[(q == 10) & (gradient < 0)] = 0
        kkt = float(np.max(abs(projected))/max(1., float(np.max(abs(2*a.T@y)))))
        val_rms = rms(valid_observed-production[count:])
        clean_rms = rms(valid_clean-production[count:])
        checks = {"forward": difference <= 1e-7, "kkt": kkt <= 1e-12,
                  "penalty": bool(np.isclose(pm, recorded["model_penalty"], rtol=1e-9, atol=1e-10)),
                  "validation": bool(np.isclose(val_rms, recorded["validation_rms_nT"], rtol=1e-7, atol=1e-7)),
                  "clean_validation": bool(np.isclose(clean_rms, recorded["clean_validation_rms_nT"], rtol=1e-7, atol=1e-7))}
        results[name] = {"max_forward_difference_nT": difference, "normalized_projected_kkt": kkt,
                         "production_validation_rms_nT": val_rms, "checks": checks}
    return {"schema": "m04-acquisition-audit-1", "design_sha256": report["design_sha256"],
            "report_sha256": mesh.oracle.sha((folder/"report.json").read_bytes()),
            "source_sha256": mesh.oracle.sha(Path(__file__).read_bytes()), "results": results,
            "passed": all(all(r["checks"].values()) for r in results.values()), "outer_scored": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--audit", type=Path, help="Audit an existing run and write a new receipt")
    args = parser.parse_args()
    target = args.output.resolve()
    if not target.is_relative_to(Path("E:/_Temp").resolve()) or target.is_relative_to(ROOT):
        parser.error("output must be under E:/_Temp")
    if args.audit:
        result = audit(args.audit)
        mesh.write_once(target, result)
        print(json.dumps(result, indent=2))
        if not result["passed"]:
            sys.exit(2)
    else:
        print(json.dumps(run(target)["results"], indent=2))
