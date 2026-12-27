"""Export an explicitly synthetic M04 intake example to a new external directory."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from run_magnetic_survey import _data_path, _write_new_file  # noqa: E402
from sources import local_data_root  # noqa: E402


def example():
    doc = json.loads((ROOT / "tests/fixtures/magnetic_survey/generated/requests/S2-A-linear_tmi_nT.json").read_bytes())
    def data(value):
        return value["data"]
    prior = dict(doc["prior"])
    for key in ("lower_si", "upper_si", "start_si", "reference_si", "lengths_m"):
        prior[key] = data(prior[key])
    metadata = dict(source={k: v for k, v in doc["source"].items() if k not in ("original_sha256", "original_bytes")},
        frame=dict(doc["frame"], origin=data(doc["frame"]["origin"])), inducing_field=doc["inducing_field"],
        quantity="linear_tmi_nT", timestamp_policy="unavailable_declared", geometry_basis="Authored S2 local ENU geometry",
        mesh={k: data(v) for k, v in doc["geometry"]["mesh"].items()},
        partition=dict(block_width_m=data(doc["geometry"]["partition"]["block_width_m"]),
                       buffer_m=doc["geometry"]["partition"]["buffer_m"]), prior=prior,
        noise={k: doc["noise"][k] for k in ("basis", "citation", "cross_partition_dependence")},
        policy={k: doc["policy"][k] for k in ("resource_profile", "optimizer_binding")})
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["row_id", "group_id", "easting_m", "northing_m", "up_m", "qc_reason", "value_nT", "sd_value_nT"])
    xyz = data(doc["geometry"]["receivers_m"])
    values, sd = data(doc["observations"]["values"]), data(doc["noise"]["values"])
    for i, row_id in enumerate(doc["acquisition"]["row_ids"]):
        writer.writerow([row_id, doc["acquisition"]["group_ids"][i], *xyz[3*i:3*i+3],
                         doc["geometry"]["qc_reason"][i], values[i], sd[i]])
    return json.dumps(metadata, indent=2, allow_nan=False).encode(), stream.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    output = _data_path(args.output_dir, local_data_root(), must_exist=False)
    output.mkdir(exist_ok=False)
    metadata, table = example()
    _write_new_file(output / "metadata.json", metadata)
    _write_new_file(output / "acquisition.csv", table)


if __name__ == "__main__":
    main()
