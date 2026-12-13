"""Compare polynomial-root MSW with physical-pole variable projection.

Only controlled synthetic contacts are used because the measured Frenchman
traverse has no independent depth truth. All results are written below the
configured CAOS_TEMP_ROOT and are not geological claims.
"""
from __future__ import annotations

import argparse
import hashlib
from itertools import permutations
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import numpy as np
import scipy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from magnetic_profile_msw import fit_analytic_signal_window, synthesize_contact_analytic_signal  # noqa: E402
from magnetic_profile_msw_direct import fit_contacts_variable_projection  # noqa: E402


CASES = (
    ((-180.0, 90.0, 2.0 + 1.0j),),
    ((-280.0, 110.0, 2.0 + 1.0j), (260.0, 230.0, -1.0 + 2.0j)),
    ((-420.0, 130.0, 2.0 + 1.0j), (30.0, 260.0, -1.0 + 2.0j),
     (510.0, 390.0, 1.5 - 0.5j)),
)


def _errors(roots, contacts) -> dict:
    if len(roots) != len(contacts):
        return {"root_count_matches_truth": False}
    best = min(
        permutations(range(len(roots))),
        key=lambda order: sum(
            (roots[j]["distance_m"] - contacts[i][0]) ** 2
            + (roots[j]["depth_m"] - contacts[i][1]) ** 2
            for i, j in enumerate(order)
        ),
    )
    dx = [roots[j]["distance_m"] - contacts[i][0] for i, j in enumerate(best)]
    dz = [roots[j]["depth_m"] - contacts[i][1] for i, j in enumerate(best)]
    dr = [roots[j]["residue_real"] - contacts[i][2].real for i, j in enumerate(best)]
    di = [roots[j]["residue_imag"] - contacts[i][2].imag for i, j in enumerate(best)]
    return {
        "root_count_matches_truth": True,
        "horizontal_errors_m": dx,
        "depth_errors_m": dz,
        "residue_real_errors": dr,
        "residue_imag_errors": di,
        "maximum_absolute_horizontal_error_m": max(map(abs, dx), default=0.0),
        "maximum_absolute_depth_error_m": max(map(abs, dz), default=0.0),
        "maximum_absolute_residue_real_error": max(map(abs, dr), default=0.0),
        "maximum_absolute_residue_imag_error": max(map(abs, di), default=0.0),
    }


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run() -> dict:
    x = np.linspace(-1_000.0, 1_000.0, 41)
    noise_seed = 20261213
    rows = []
    for case_index, contacts in enumerate(CASES, start=1):
        clean = synthesize_contact_analytic_signal(x, contacts)
        rms = float(np.sqrt(np.mean(np.abs(clean) ** 2)))
        trials = [(0.0, 0, clean)]
        for replicate in range(5):
            replicate_seed = noise_seed + 100 * case_index + replicate
            replicate_rng = np.random.default_rng(replicate_seed)
            noise = (replicate_rng.normal(size=x.size) + 1j * replicate_rng.normal(size=x.size)) * (
                0.02 * rms / np.sqrt(2.0)
            )
            trials.append((0.02, replicate + 1, clean + noise))
        for noise_level, replicate, signal in trials:
            count = len(contacts)
            run_seed = noise_seed + 1_000 * case_index + replicate
            msw = fit_analytic_signal_window(x, signal, count)
            direct = fit_contacts_variable_projection(
                x, signal, count, seed=run_seed, starts=12, max_nfev=600,
            )
            msw_roots = [{
                "distance_m": root.distance_m,
                "depth_m": root.depth_m,
                "residue_real": root.residue_real,
                "residue_imag": root.residue_imag,
            } for root in msw.roots]
            rows.append({
                "case": f"{count}-contact-{int(noise_level * 100)}pct-noise-replicate-{replicate}",
                "source_count": count,
                "noise_rms_fraction": noise_level,
                "noise_seed": noise_seed + 100 * case_index + max(0, replicate - 1) if replicate else None,
                "optimizer_seed": run_seed,
                "truth": [{"distance_m": cx, "depth_m": cz,
                           "residue_real": residue.real, "residue_imag": residue.imag}
                          for cx, cz, residue in contacts],
                "polynomial_root_msw": {
                    "accepted": msw.accepted,
                    "rejection_reason": msw.rejection_reason,
                    "forward_relative_l2_residual": msw.forward_relative_l2_residual,
                    "truth_errors": _errors(msw_roots, contacts),
                },
                "physical_pole_variable_projection": {
                    "converged": direct.converged,
                    "forward_relative_l2_residual": direct.forward_relative_l2_residual,
                    "linear_design_condition_number": direct.linear_design_condition_number,
                    "best_cost": direct.best_cost,
                    "truth_errors": _errors([{
                        "distance_m": root["distance_m"],
                        "depth_m": root["depth_positive_down_m"],
                        "residue_real": root["residue_real"],
                        "residue_imag": root["residue_imag"],
                    } for root in direct.roots], contacts),
                    "roots": list(direct.roots),
                    "starts": list(direct.starts),
                },
            })
    return {
        "schema": "caos-geophysics.msw-independent-synthetic-comparison/v2",
        "runtime": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "platform": platform.platform(),
        },
        "git_head_before_run": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
            text=True, check=True,
        ).stdout.strip(),
        "source_sha256": {
            "canonical_polynomial_solver": _sha256(ROOT / "data-pipeline/magnetic_profile_msw.py"),
            "independent_physical_pole_solver": _sha256(ROOT / "data-pipeline/magnetic_profile_msw_direct.py"),
            "comparison_runner": _sha256(Path(__file__).resolve()),
        },
        "coordinate_units": "m; depth positive down",
        "profile_samples": len(x),
        "profile_extent_m": [float(x[0]), float(x[-1])],
        "noise": "independent complex Gaussian perturbation with stated RMS fraction of each case signal",
        "method_1": "complex linear least squares, denominator polynomial coefficients, companion roots, analytic residues",
        "method_2": "bounded physical pole coordinates with variable-projection complex residue solves and SciPy trust-region least_squares",
        "noise_seed_base": noise_seed,
        "noise_replicates_per_source_count": 5,
        "runs": rows,
        "interpretation": "Controlled synthetic cross-method comparison only; both share the same ideal contact forward model. No measured-field accuracy or geological truth is implied.",
    }


def _write_once(path: Path, content: str) -> None:
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = stream.name
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_json", type=Path)
    arguments = parser.parse_args()
    temp_root_value = os.environ.get("CAOS_TEMP_ROOT")
    if not temp_root_value:
        parser.error("set CAOS_TEMP_ROOT to the configured external temporary-data root")
    temp_root = Path(temp_root_value).resolve(strict=True)
    output = arguments.output_json.resolve()
    if output == temp_root or temp_root not in output.parents:
        parser.error("output_json must be below CAOS_TEMP_ROOT")
    if output.exists():
        parser.error("output already exists; select a new evidence path")
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = run()
        _write_once(output, json.dumps(result, indent=2, allow_nan=False) + "\n")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"output": str(output), "runs": len(result["runs"]),
                      "all_optimizer_starts": sum(len(row["physical_pole_variable_projection"]["starts"])
                                                   for row in result["runs"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
