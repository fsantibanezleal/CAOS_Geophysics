"""Run the browser's guarded MSW contact scan on an exported signal CSV.

The input must be the app's provenance-bearing 1D analytic-signal export. The
CLI preserves unsupported gaps, verifies source digests, enforces the browser
sample/window limits, and refuses to overwrite outputs without ``--force``.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import tempfile

from magnetic_profile_msw import WernerError, WernerProfileScan, cluster_werner_roots, scan_analytic_signal_profile


MAX_INPUT_BYTES = 64 * 1024 * 1024
MAX_INPUT_ROWS = 131_072
MAX_SUPPORTED_SAMPLES = 50_000
MAX_WINDOWS = 10_000
ALLOWED_WINDOW_SAMPLES = (22, 175)
ALLOWED_STRIDES = (1, 2, 4, 8, 16)
EXPECTED_COLUMNS = (
    "distance_m",
    "analytic_signal_amplitude_nT_per_m",
    "horizontal_derivative_nT_per_m",
    "vertical_derivative_nT_per_m",
)
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class ProfileExportError(ValueError):
    """The selected file is not a valid, bounded app profile export."""


def _read_export(path: Path) -> tuple[dict[str, str], str, list[tuple[list[float], list[complex]]]]:
    if not path.is_file():
        raise ProfileExportError("Input file does not exist or is not a regular file")
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise ProfileExportError(f"Input exceeds the {MAX_INPUT_BYTES}-byte limit")
    raw = path.read_bytes()
    file_sha256 = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise ProfileExportError("Input must be UTF-8 CSV") from exc

    metadata: dict[str, str] = {}
    csv_lines: list[str] = []
    for line in text.splitlines():
        if line.startswith("# "):
            key, separator, value = line[2:].partition(":")
            if not separator or not key or key in metadata:
                raise ProfileExportError("Malformed or duplicate metadata comment")
            metadata[key.strip()] = value.strip()
        else:
            csv_lines.append(line)

    if metadata.get("schema") != "inverse-earth.frenchman-flat-1d-analytic-signal/v1":
        raise ProfileExportError("Input schema is not the supported app analytic-signal export")
    for key in ("source_sha256", "source_profile_gzip_sha256", "source_profile_decoded_sha256"):
        if not SHA256.fullmatch(metadata.get(key, "")):
            raise ProfileExportError(f"Missing or malformed {key} provenance")
    if metadata.get("source_channel") != "Diurnal_nT (provider-defined observed minus base anomaly)":
        raise ProfileExportError("Unsupported source channel declaration")
    try:
        height = float(metadata["continuation_height_m"])
    except (KeyError, ValueError) as exc:
        raise ProfileExportError("Missing or malformed continuation_height_m") from exc
    if not math.isfinite(height) or height < 0:
        raise ProfileExportError("continuation_height_m must be finite and nonnegative")

    reader = csv.reader(io.StringIO("\n".join(csv_lines), newline=""), strict=True)
    try:
        header = next(reader)
    except (StopIteration, csv.Error) as exc:
        raise ProfileExportError("CSV data header is missing or malformed") from exc
    if tuple(header) != EXPECTED_COLUMNS:
        raise ProfileExportError(f"CSV columns must be exactly {', '.join(EXPECTED_COLUMNS)}")

    segments: list[tuple[list[float], list[complex]]] = []
    distances: list[float] = []
    signal: list[complex] = []
    row_count = supported_count = 0

    def flush() -> None:
        nonlocal distances, signal
        if distances:
            segments.append((distances, signal))
        distances, signal = [], []

    previous_distance: float | None = None
    try:
        for row in reader:
            if not row or all(not value.strip() for value in row):
                continue
            row_count += 1
            if row_count > MAX_INPUT_ROWS:
                raise ProfileExportError(f"Input exceeds the {MAX_INPUT_ROWS}-row limit")
            if len(row) != len(EXPECTED_COLUMNS):
                raise ProfileExportError(f"CSV row {row_count + 1} has {len(row)} fields; expected 4")
            try:
                distance = float(row[0])
                values = [None if not value.strip() else float(value) for value in row[1:]]
            except ValueError as exc:
                raise ProfileExportError(f"CSV row {row_count + 1} contains a nonnumeric value") from exc
            if not math.isfinite(distance):
                raise ProfileExportError(f"CSV row {row_count + 1} has a nonfinite distance")
            if any(value is not None and not math.isfinite(value) for value in values):
                raise ProfileExportError(f"CSV row {row_count + 1} uses a nonfinite marker instead of a blank")
            if previous_distance is not None and distance < previous_distance:
                raise ProfileExportError("Distance must be nondecreasing in exported row order")
            duplicate = previous_distance is not None and distance == previous_distance
            previous_distance = distance
            supported = all(value is not None for value in values)
            if duplicate:
                # The prior row is also part of this repeated station. Remove
                # it before splitting support, matching the browser contract.
                if distances and distances[-1] == distance:
                    distances.pop()
                    signal.pop()
                    supported_count -= 1
                flush()
                continue
            if not supported:
                flush()
                continue
            distances.append(distance)
            # The browser Fourier derivative uses positive-up z. Hansen-Simmonds
            # source depth is positive down, hence the sign change here.
            signal.append(complex(-values[2], values[1]))
            supported_count += 1
    except csv.Error as exc:
        raise ProfileExportError("Malformed CSV quoting or record structure") from exc
    flush()

    if not row_count:
        raise ProfileExportError("CSV contains no profile rows")
    if supported_count > MAX_SUPPORTED_SAMPLES:
        raise ProfileExportError(f"Supported rows exceed the {MAX_SUPPORTED_SAMPLES}-sample limit")
    if supported_count < min(ALLOWED_WINDOW_SAMPLES):
        raise ProfileExportError("Fewer than 22 supported rows remain for a solver window")
    return metadata, file_sha256, segments


def _atomic_write(path: Path, text: str, *, force: bool) -> None:
    if not path.parent.is_dir():
        raise ProfileExportError("Output directory must already exist")
    if path.exists() and not force:
        raise ProfileExportError("Output exists; pass --force to replace it")
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent,
                                         prefix=f".{path.name}.", suffix=".tmp", delete=False) as stream:
            temporary = stream.name
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists() and not force:
            raise ProfileExportError("Output appeared during the run; refusing to overwrite it")
        os.replace(temporary, path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def run(input_path: Path, output_path: Path, *, source_count: int, stride: int,
        window_samples: int = 22, clusters_output_path: Path | None = None, force: bool = False) -> dict:
    if source_count not in (1, 2, 3):
        raise ProfileExportError("source_count must be 1, 2, or 3")
    if stride not in ALLOWED_STRIDES:
        raise ProfileExportError(f"stride must be one of {', '.join(map(str, ALLOWED_STRIDES))}")
    if window_samples not in ALLOWED_WINDOW_SAMPLES:
        raise ProfileExportError("window_samples must be 22 or 175")
    if clusters_output_path is not None and clusters_output_path.resolve() == output_path.resolve():
        raise ProfileExportError("Candidate and cluster outputs must use different paths")
    targets = (output_path, clusters_output_path) if clusters_output_path is not None else (output_path,)
    if any(not target.parent.is_dir() for target in targets):
        raise ProfileExportError("Every output parent directory must already exist")
    if not force and any(target.exists() for target in targets):
        raise ProfileExportError("Output exists; refusing to write a partial output set")
    metadata, input_sha256, segments = _read_export(input_path)
    predicted_windows = sum(
        max(0, math.ceil((len(distance) - (window_samples - 1) * stride) / stride))
        for distance, _ in segments
    )
    if predicted_windows > MAX_WINDOWS:
        raise ProfileExportError(
            f"Selected settings create {predicted_windows} windows; increase stride to stay within {MAX_WINDOWS}"
        )

    minimum_segment_length = (window_samples - 1) * stride + 1
    scans: list[WernerProfileScan] = []
    skipped_short_segments = 0
    for distance, analytic_signal in segments:
        if len(distance) < minimum_segment_length:
            skipped_short_segments += 1
            continue
        scans.append(scan_analytic_signal_profile(
            distance, analytic_signal, source_count,
            window_samples=window_samples,
            sample_stride=stride,
            window_advance=stride,
            max_condition_number=1e10,
            max_relative_residual=0.25,
        ))

    if not scans:
        raise ProfileExportError("No contiguous supported segment is long enough for the selected stride")
    attempted = sum(scan.attempted_windows for scan in scans)
    accepted = sum(scan.accepted_windows for scan in scans)
    rejection_reasons: dict[str, int] = {}
    roots = []
    for scan in scans:
        roots.extend(scan.candidates)
        for reason, count in scan.rejected_reasons.items():
            rejection_reasons[reason] = rejection_reasons.get(reason, 0) + count
    residuals = [scan.maximum_relative_l2_residual for scan in scans if scan.maximum_relative_l2_residual is not None]
    forward_residuals = [scan.maximum_forward_relative_l2_residual for scan in scans
                         if scan.maximum_forward_relative_l2_residual is not None]
    conditions = [scan.maximum_design_condition_number for scan in scans if scan.maximum_design_condition_number is not None]
    roots.sort(key=lambda root: (root.distance_m, root.depth_m))
    clusters = cluster_werner_roots(roots, radius_fraction=0.15, minimum_population=5)
    summary = {
        "schema": "inverse-earth.frenchman-flat-msw-contact-candidates/v1",
        "input_file_sha256": input_sha256,
        "source_sha256": metadata["source_sha256"],
        "source_profile_line_id": metadata.get("source_profile_line_id", ""),
        "source_profile_gzip_sha256": metadata["source_profile_gzip_sha256"],
        "source_profile_decoded_sha256": metadata["source_profile_decoded_sha256"],
        "source_channel": metadata["source_channel"],
        "continuation_height_m": float(metadata["continuation_height_m"]),
        "source_count_per_window": source_count,
        "sample_count_per_window": window_samples,
        "sample_stride_and_window_advance": stride,
        "supported_input_samples": sum(len(distance) for distance, _ in segments),
        "short_segments_skipped": skipped_short_segments,
        "acceptance_max_linear_equation_relative_l2_residual": 0.25,
        "acceptance_max_design_condition_number": 1e10,
        "attempted_windows": attempted,
        "accepted_windows": accepted,
        "rejected_windows": sum(rejection_reasons.values()),
        "rejection_reasons": rejection_reasons,
        "positive_depth_candidate_roots": len(roots),
        "cluster_rule": "connected components; Euclidean x-depth separation <= 0.15 * min(pair depths)",
        "cluster_radius_fraction": 0.15,
        "cluster_minimum_population": 5,
        "cluster_count_all_populations": len(clusters),
        "cluster_count_meeting_minimum": sum(cluster.retained_by_minimum for cluster in clusters),
        "clusters_are_interpretive_support_summaries_only": True,
        "maximum_accepted_relative_equation_residual": max(residuals, default=None),
        "maximum_accepted_forward_relative_l2_residual": max(forward_residuals, default=None),
        "maximum_accepted_design_condition_number": max(conditions, default=None),
        "candidate_roots_are_unclustered": True,
        "interpretation": "Independent 2D contact candidates only; not PDEPTH parity, sheet solutions, or geology.",
    }
    buffer = io.StringIO(newline="")
    for key, value in summary.items():
        if key == "schema":
            buffer.write(f"# schema: {value}\n")
        else:
            buffer.write(f"# {key}: {json.dumps(value, ensure_ascii=False, separators=(',', ':'))}\n")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("distance_m", "depth_positive_down_m", "residue_real", "residue_imag"))
    for root in roots:
        writer.writerow(tuple(format(value, ".17g") for value in (
            root.distance_m, root.depth_m, root.residue_real, root.residue_imag,
        )))
    _atomic_write(output_path, buffer.getvalue(), force=force)
    if clusters_output_path is not None:
        cluster_buffer = io.StringIO(newline="")
        cluster_buffer.write("# schema: inverse-earth.frenchman-flat-msw-clusters/v1\n")
        cluster_buffer.write(f"# source_sha256: {metadata['source_sha256']}\n")
        cluster_buffer.write(f"# source_profile_line_id: {metadata.get('source_profile_line_id', '')}\n")
        cluster_buffer.write(f"# source_profile_gzip_sha256: {metadata['source_profile_gzip_sha256']}\n")
        cluster_buffer.write(f"# source_profile_decoded_sha256: {metadata['source_profile_decoded_sha256']}\n")
        cluster_buffer.write("# repeated-window roots are grouped by connected components in x-depth Euclidean distance <= 0.15 * min(depth_i, depth_j)\n")
        cluster_buffer.write("# minimum_population: 5; all groups are retained with an explicit support flag\n")
        cluster_buffer.write("# clusters are support summaries only, not PDEPTH parity or geological picks\n")
        cluster_writer = csv.writer(cluster_buffer, lineterminator="\n")
        cluster_writer.writerow(("distance_centroid_m", "depth_centroid_positive_down_m", "candidate_count",
                                 "distance_range_m", "depth_range_m", "retained_by_minimum"))
        for cluster in clusters:
            cluster_writer.writerow(tuple(format(value, ".17g") for value in (
                cluster.distance_m, cluster.depth_m, cluster.candidate_count,
                cluster.distance_spread_m, cluster.depth_spread_m,
            )) + (str(cluster.retained_by_minimum).lower(),))
        _atomic_write(clusters_output_path, cluster_buffer.getvalue(), force=force)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", type=Path, help="source-bound analytic-signal CSV downloaded from the app")
    parser.add_argument("output_csv", type=Path, help="candidate CSV path; existing files require --force")
    parser.add_argument("--source-count", type=int, choices=(1, 2, 3), default=3)
    parser.add_argument("--stride", type=int, choices=ALLOWED_STRIDES, default=16,
                        help="sample stride within each window and start advance")
    parser.add_argument("--window-samples", type=int, choices=ALLOWED_WINDOW_SAMPLES, default=22,
                        help="selected observations per moving window; 175 is the Frenchman report parameter")
    parser.add_argument("--clusters-output", type=Path,
                        help="optional companion CSV with all depth-scaled cluster support summaries")
    parser.add_argument("--force", action="store_true", help="atomically replace an existing output file")
    arguments = parser.parse_args()
    try:
        result = run(arguments.input_csv, arguments.output_csv, source_count=arguments.source_count,
                     stride=arguments.stride, window_samples=arguments.window_samples,
                     clusters_output_path=arguments.clusters_output, force=arguments.force)
    except (OSError, WernerError, ProfileExportError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
