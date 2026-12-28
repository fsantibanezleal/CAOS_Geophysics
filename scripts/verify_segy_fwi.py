"""Replay a SEG-Y conversion and optionally bind a completed FWI generation."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from fwi_user_data import admit, canonical, decode, digest, external, import_generation, read_regular
from segy_fwi_conversion import bind_receipt, convert


def verify(segy, prepared, generation=None):
    """Recompute from original bytes and compare all prepared members."""
    segy = external(segy)
    prepared = external(prepared)
    request, members = admit(prepared / "input")
    receipt = decode(read_regular(prepared / "conversion.json", 1024 * 1024), 1024 * 1024)
    scalar = receipt["coordinate_scalar"]
    shape = request["observed"]["shape"]
    observed, expected = convert(segy, sha256=receipt["source_sha256"], receivers=shape[1],
        samples=shape[2], coordinate_scalar=scalar, confirmed_depth=True,
        confirmed_amplitude=True, confirmed_wavelet=True)
    expected = bind_receipt(expected, request=members["request.json"], initial=members["initial.f32"])
    if canonical(receipt) != canonical(expected) or observed != members["observed.f32"]:
        raise ValueError("Conversion receipt or samples differ from original")
    if generation is not None:
        manifest, _ = import_generation(generation)
        for name, raw in members.items():
            if manifest["originals"][name] != {"bytes": len(raw), "sha256": digest(raw)}:
                raise ValueError("FWI generation was not produced from this input")
    return expected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("segy", type=Path)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("--generation", type=Path)
    args = parser.parse_args(argv)
    try:
        verify(args.segy, args.prepared, args.generation)
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        parser.exit(1, "SEG-Y replay refused; original, prepared input or generation differs.\n")
    print("SEG-Y conversion replay matches all original input bytes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
