"""Prepare a canonical acoustic input from an explicitly calibrated SEG-Y line."""
import argparse
import math
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from fwi_user_data import (SCHEMA, SHAPE, SOURCES, admit, canonical, digest, exclusive,
                           external, read_regular, receiver_coordinates, validate_request)
from segy_fwi_conversion import convert


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("segy", type=Path)
    p.add_argument("--sha256", required=True)
    p.add_argument("--initial", type=Path, required=True, help="Independent float32-le [96,128] m/s")
    p.add_argument("--output", type=Path, required=True, help="Fresh external directory")
    p.add_argument("--id", required=True)
    p.add_argument("--citation", required=True)
    p.add_argument("--rights", choices=("owner-permitted", "CC0", "CC-BY"), required=True)
    p.add_argument("--scope", choices=("owner-provided", "synthetic-control"), required=True)
    p.add_argument("--receivers", type=int, choices=(20, 40), required=True)
    p.add_argument("--samples", type=int, required=True)
    p.add_argument("--coordinate-scalar", type=int, required=True)
    p.add_argument("--confirm-depth-75m", action="store_true", required=True)
    p.add_argument("--confirm-deepwave-amplitude", action="store_true", required=True)
    p.add_argument("--confirm-ricker-wavelet", action="store_true", required=True)
    p.add_argument("--frequency-hz", type=float, required=True)
    p.add_argument("--beta", type=float, required=True)
    p.add_argument("--iterations-per-stage", type=int, required=True)
    args = p.parse_args(argv)
    try:
        output = external(args.output)
        original = external(args.segy)
        if output.exists() or not output.parent.is_dir():
            raise ValueError()
        if len(args.sha256) != 64 or any(c not in "0123456789abcdef" for c in args.sha256):
            raise ValueError()
        initial = read_regular(args.initial, 4 * 96 * 128)
        if len(initial) != 4 * 96 * 128 or any(
            not math.isfinite(value) or not 1400 < value < 4400
            for (value,) in struct.iter_unpack("<f", initial)
        ):
            raise ValueError()
        observed, receipt = convert(original, sha256=args.sha256, receivers=args.receivers,
            samples=args.samples, coordinate_scalar=args.coordinate_scalar,
            confirmed_depth=args.confirm_depth_75m, confirmed_amplitude=args.confirm_deepwave_amplitude,
            confirmed_wavelet=args.confirm_ricker_wavelet)
        def descriptor(raw, shape, units):
            return {"shape": shape, "dtype": "float32-le", "units": units,
                    "bytes": len(raw), "sha256": digest(raw)}
        request = {
            "schema": SCHEMA, "id": args.id,
            "source": {"citation": args.citation, "rights": args.rights, "scope": args.scope},
            "acquisition": {"frame": "local-x-z-down", "spacing_m": 12.5, "dt_s": .0005,
                "sources_m": SOURCES, "receivers_m": receiver_coordinates(args.receivers),
                "wavelet": "Ricker-peak-at-1.5-over-f", "amplitude_convention": "Deepwave-scalar-point-source"},
            "observed": descriptor(observed, [3, args.receivers, args.samples], "point-source-amplitude"),
            "initial": descriptor(initial, SHAPE, "m/s"),
            "parameters": {"frequency_hz": args.frequency_hz, "beta": args.beta,
                           "iterations_per_stage": args.iterations_per_stage}}
        raw = canonical(request)
        validate_request(raw)
        receipt["request_sha256"] = digest(raw)
        receipt["initial_sha256"] = digest(initial)
        receipt["conversion_source_sha256"] = digest((Path(__file__).resolve().parents[1] /
                                                     "data-pipeline/segy_fwi_conversion.py").read_bytes())
        output.mkdir()
        folder = output / "input"
        folder.mkdir()
        for name, content in (("observed.f32", observed), ("initial.f32", initial), ("request.json", raw)):
            exclusive(folder / name, content)
        admit(folder)
        exclusive(output / "conversion.json", canonical(receipt))
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        p.exit(1, "SEG-Y preparation refused. Check source, declarations and fresh external output. An incomplete new output may remain.\n")
    print("Prepared and reopened input; conversion receipt written. No inversion performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
