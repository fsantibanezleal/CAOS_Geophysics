"""Inspect two existing native archives; emit verified development-only JSON."""
from pathlib import Path
import argparse
import json
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from gravity_survey_view import project_noise_refits
from gravity_workflow_io import read_archive, verify_calibration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--calibration", required=True)
    parser.add_argument("--refits", required=True)
    args = parser.parse_args()
    calibration = verify_calibration(read_archive(args.data_root, args.calibration))
    refits = read_archive(args.data_root, args.refits)
    packet = project_noise_refits(refits, calibration["request"], calibration["result"])
    print(json.dumps(packet, ensure_ascii=False, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
