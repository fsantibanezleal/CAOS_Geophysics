"""Run deterministic MSW stride, source-count, edge-offset and noise studies.

The input is the app's provenance-bound analytic-signal CSV. JSON output must
be written below CAOS_TEMP_ROOT so large experiment outputs stay outside Git.
Field-data variation is descriptive sensitivity, not a measure of accuracy.
"""
from __future__ import annotations

import argparse
from itertools import permutations
import json
import math
import os
from pathlib import Path
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from magnetic_profile_msw import fit_analytic_signal_window, scan_analytic_signal_profile  # noqa: E402
from magnetic_profile_msw_cli import _read_export  # noqa: E402


def _scan(distance: np.ndarray, signal: np.ndarray, sources: int, stride: int, offset: int = 0) -> dict:
    usable: list[tuple[np.ndarray, np.ndarray]] = []
    min_span = 21 * stride + 1
    for segment_x, segment_signal in [(distance, signal)]:
        if len(segment_x) >= min_span:
            usable.append((segment_x, segment_signal))
    scans = [scan_analytic_signal_profile(
        x, values, sources, window_samples=22, sample_stride=stride,
        window_advance=stride, max_condition_number=1e10, max_relative_residual=0.25,
    ) for x, values in usable]
    if offset:
        # Offset sensitivity reindexes the same observations relative to the
        # segmentation origin while preserving the exact stride and solver.
        shifted_x = distance[offset:]
        shifted_signal = signal[offset:]
        scans = [scan_analytic_signal_profile(
            shifted_x, shifted_signal, sources, window_samples=22,
            sample_stride=stride, window_advance=stride,
            max_condition_number=1e10, max_relative_residual=0.25,
        )] if len(shifted_x) >= min_span else []
    attempts = sum(scan.attempted_windows for scan in scans)
    accepted = sum(scan.accepted_windows for scan in scans)
    rejected: dict[str, int] = {}
    roots = [root for scan in scans for root in scan.candidates]
    for scan in scans:
        for reason, count in scan.rejected_reasons.items():
            rejected[reason] = rejected.get(reason, 0) + count
    depths = np.asarray([root.depth_m for root in roots], dtype=np.float64)
    return {
        "sources": sources,
        "stride_and_window_advance": stride,
        "start_offset_samples": offset,
        "attempted_windows": attempts,
        "accepted_windows": accepted,
        "rejected_windows": attempts - accepted,
        "rejection_reasons": rejected,
        "candidate_roots_unclustered": len(roots),
        "depth_quantiles_m": ({
            "p05": float(np.quantile(depths, 0.05)),
            "median": float(np.median(depths)),
            "p95": float(np.quantile(depths, 0.95)),
        } if len(depths) else None),
        "maximum_accepted_forward_residual": max(
            (scan.maximum_forward_relative_l2_residual or 0.0 for scan in scans), default=None,
        ),
        "maximum_accepted_equation_residual": max(
            (scan.maximum_relative_l2_residual or 0.0 for scan in scans), default=None,
        ),
        "maximum_design_condition_number": max(
            (scan.maximum_design_condition_number or 0.0 for scan in scans), default=None,
        ),
    }


def _match_root_shift(reference, perturbed, scale: float) -> tuple[list[float], list[float]]:
    if len(reference) != len(perturbed) or not reference:
        return [], []
    best = min(
        permutations(range(len(perturbed))),
        key=lambda order: sum(
            (reference[i].distance_m - perturbed[j].distance_m) ** 2
            + (reference[i].depth_m - perturbed[j].depth_m) ** 2
            for i, j in enumerate(order)
        ),
    )
    dx = [abs(reference[i].distance_m - perturbed[j].distance_m) / scale for i, j in enumerate(best)]
    dz = [abs(reference[i].depth_m - perturbed[j].depth_m) / scale for i, j in enumerate(best)]
    return dx, dz


def _noise_study(x: np.ndarray, signal: np.ndarray) -> list[dict]:
    stride, sources, window_count = 16, 3, 64
    step = 21 * stride
    possible = max(0, (len(x) - step - 1) // stride + 1)
    if possible == 0:
        return []
    starts = np.unique(np.linspace(0, possible - 1, min(window_count, possible), dtype=int) * stride)
    noise_levels = (0.0, 0.005, 0.01, 0.02, 0.05)
    seed = 20261213
    rng = np.random.default_rng(seed)
    base_rms = float(np.sqrt(np.mean(np.abs(signal) ** 2)))
    noise_unit = (rng.normal(size=(len(starts), 22)) + 1j * rng.normal(size=(len(starts), 22))) / math.sqrt(2.0)
    truth_free_results: dict[float, dict] = {level: {"fits": [], "dx": [], "dz": []} for level in noise_levels}
    for index, start in enumerate(starts):
        indices = start + np.arange(22) * stride
        x_window = x[indices]
        clean = signal[indices]
        scale = float((x_window[-1] - x_window[0]) / 2.0)
        reference = fit_analytic_signal_window(x_window, clean, sources)
        for level in noise_levels:
            noisy = clean + noise_unit[index] * (level * base_rms)
            result = fit_analytic_signal_window(x_window, noisy, sources)
            entry = truth_free_results[level]
            entry["fits"].append(result)
            if level and reference.accepted and result.accepted:
                dx, dz = _match_root_shift(reference.roots, result.roots, scale)
                entry["dx"].extend(dx)
                entry["dz"].extend(dz)
    rows = []
    for level in noise_levels:
        results = truth_free_results[level]
        fits = results["fits"]
        rows.append({
            "complex_noise_rms_fraction": level,
            "seed": seed,
            "sampled_windows": len(starts),
            "clean_accepted_windows": sum(f.accepted for f in fits) if level == 0 else None,
            "accepted_fraction": float(np.mean([f.accepted for f in fits])) if fits else None,
            "rejection_counts": {
                reason: sum(f.rejection_reason == reason for f in fits)
                for reason in sorted({f.rejection_reason for f in fits if f.rejection_reason})
            },
            "median_forward_residual": float(np.median([
                f.forward_relative_l2_residual for f in fits
                if f.forward_relative_l2_residual is not None
            ])) if any(f.forward_relative_l2_residual is not None for f in fits) else None,
            "matched_root_shift_over_window_half_span": ({
                "median_horizontal": float(np.median(results["dx"])),
                "p95_horizontal": float(np.quantile(results["dx"], 0.95)),
                "median_depth": float(np.median(results["dz"])),
                "p95_depth": float(np.quantile(results["dz"], 0.95)),
                "matched_roots": len(results["dx"]),
            } if results["dx"] else None),
        })
    return rows


def run(input_csv: Path) -> dict:
    metadata, input_sha, segments = _read_export(input_csv)
    segments = [(np.asarray(x, dtype=np.float64), np.asarray(a, dtype=np.complex128))
                for x, a in segments if len(x) >= 337]
    if not segments:
        raise ValueError("No supported segment has at least 337 rows for stride-16 windows")
    # The selected USGS traverse has one eligible segment. Preserve segmented
    # support semantics and report each segment independently in scan matrices.
    stride_matrix = [
        {"segment_index": i, **_scan(x, signal, sources, stride)}
        for i, (x, signal) in enumerate(segments)
        for sources in (1, 2, 3)
        for stride in (4, 8, 16)
    ]
    edge_matrix = [
        {"segment_index": i, **_scan(x, signal, 3, 16, offset)}
        for i, (x, signal) in enumerate(segments)
        for offset in (0, 8)
    ]
    # Noise perturbations target 64 reproducibly spaced windows from the
    # longest segment, keeping the run small enough for routine reproduction.
    longest_x, longest_signal = max(segments, key=lambda item: len(item[0]))
    return {
        "schema": "caos-geophysics.msw-sensitivity/v1",
        "input_file_sha256": input_sha,
        "source_sha256": metadata["source_sha256"],
        "source_profile_line_id": metadata.get("source_profile_line_id", ""),
        "continuation_height_m": float(metadata["continuation_height_m"]),
        "source_channel": metadata["source_channel"],
        "acceptance": {"max_equation_residual": 0.25, "max_design_condition_number": 1e10},
        "study": {
            "source_count_and_stride_matrix": stride_matrix,
            "stride16_window_start_offset": edge_matrix,
            "seeded_complex_noise_on_64_spaced_windows": _noise_study(longest_x, longest_signal),
        },
        "interpretation": "Sensitivity on a measured traverse without depth truth; candidate stability is not accuracy or geological validation.",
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
        # Hard-link creation is atomic and fails if another run created the
        # requested destination in the meantime; the output is never replaced.
        os.link(temporary, path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", type=Path)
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
        result = run(arguments.input_csv)
        _write_once(output, json.dumps(result, indent=2, allow_nan=False) + "\n")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"output": str(output), "input_file_sha256": result["input_file_sha256"],
                      "matrix_rows": len(result["study"]["source_count_and_stride_matrix"]),
                      "noise_levels": len(result["study"]["seeded_complex_noise_on_64_spaced_windows"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
