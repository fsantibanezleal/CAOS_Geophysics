"""Generate new versioned ENU synthetic acquisitions. Never reads historical S2."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import struct
import sys
from decimal import Decimal, localcontext

import choclo
from choclo.constants import VACUUM_MAGNETIC_PERMEABILITY as MU0
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
VERSION = "m04-enu-acquisition-1"
SEED = 731942
SD = .3
FIELD = (51300., -28., 24.)
WRONG_FIELD = (51300., 19., -41.)
QUANTITIES = ("secondary_enu_nT", "linear_tmi_nT", "exact_total_anomaly_nT")
RELATIONS = ("secondary_field_declared", "projection_of_secondary_declared", "total_norm_minus_declared_uniform_F")
CASES = ("induced", "contrast", "deep", "remanent", "wrongfield", "null", "coverage")
ORIGIN = (-640., -840., -1600.)
WIDTHS = ((180.,)*8, (280.,)*6, (150., 250., 450., 750.))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def descriptor(dtype, shape, values):
    values = list(values)
    fmt = {"float64": "d", "int64": "q", "bool": "?"}[dtype]
    if dtype == "float64":
        values = [float(x) for x in values]
    raw = b"".join(struct.pack("<"+fmt, x) for x in values)
    return dict(dtype=dtype, shape=list(shape), data=values, sha256=sha(raw))


def direction(field):
    _, inc, dec = field
    i, d = np.deg2rad([inc, dec])
    return np.array([np.cos(i)*np.sin(d), np.cos(i)*np.cos(d), -np.sin(i)])


def bodies(case):
    shallow = {"bounds_enu_m": [-390., -100., -590., -130., -620., -240.], "chi_si": .016,
               "remanence_enu_a_per_m": [0., 0., 0.]}
    lower = {"bounds_enu_m": [80., 440., 140., 630., -1080., -570.], "chi_si": .027,
             "remanence_enu_a_per_m": [0., 0., 0.]}
    if case == "induced" or case == "wrongfield":
        return [shallow, lower]
    if case == "contrast":
        return [{**shallow, "chi_si": .035}, {**lower, "chi_si": .004}]
    if case == "deep":
        return [{**shallow, "bounds_enu_m": [-390., -100., -590., -130., -1120., -740.]}, lower]
    if case == "remanent":
        return [{**shallow, "remanence_enu_a_per_m": [1.4, -2.2, .7]}, lower]
    if case == "null":
        return []
    if case == "coverage":
        return [shallow, lower]
    raise ValueError("unknown acquisition case")


def geometry(case):
    if case not in CASES:
        raise ValueError("unknown acquisition case")
    count = 4 if case == "coverage" else 12
    ids, groups, points = [], [], []
    for line in range(count):
        for sample in range(24):
            ids.append(f"ENU1-L{line:02d}-P{sample:02d}")
            groups.append(f"ENU1-L{line:02d}")
            points.append([-730.+66.*sample, -770.+140.*line, 65.+8.*(sample % 4)])
    n = len(ids)
    acquisition = dict(row_ids=ids, group_ids=groups, timestamp_policy="unavailable_declared",
                       timestamps=None, geometry_basis="Authored ENU1 synthetic parallel flight lines")
    mesh = dict(origin_m=descriptor("float64", [3], ORIGIN),
                widths_x_m=descriptor("float64", [8], WIDTHS[0]),
                widths_y_m=descriptor("float64", [6], WIDTHS[1]),
                widths_z_m=descriptor("float64", [4], WIDTHS[2]),
                active=descriptor("bool", [192], [True]*192))
    geom = dict(receivers_m=descriptor("float64", [n, 3], np.asarray(points).ravel()),
                usable=descriptor("bool", [n], [True]*n), qc_reason=["accepted"]*n, mesh=mesh,
                partition=dict(name="magnetic-geometry-seal-1", block_width_m=descriptor("float64", [2], [300., 100.]),
                               buffer_m=55., seed=104729))
    return acquisition, geom, np.asarray(points, dtype=np.float64)


def components_enu(points, body_list, field=FIELD):
    """Direct Choclo prism truth in east, north, up throughout, in nT."""
    if importlib.metadata.version("choclo") != "0.3.2":
        raise RuntimeError("Choclo 0.3.2 required")
    b0_t = direction(field)*field[0]*1e-9
    result = np.zeros((len(points), 3), dtype=np.float64)
    for body in body_list:
        magnetization = body["chi_si"]*b0_t/MU0 + np.asarray(body["remanence_enu_a_per_m"])
        for row, point in enumerate(points):
            result[row] += np.asarray(choclo.prism.magnetic_field(
                *point, *body["bounds_enu_m"], *magnetization))*1e9
    return result


def observable(components, field, quantity):
    if quantity == QUANTITIES[0]:
        return components.ravel().copy()
    if quantity == QUANTITIES[1]:
        return components @ direction(field)
    if quantity != QUANTITIES[2]:
        raise ValueError("unknown observable")
    # Direct high precision norm, independent of the production formula.
    with localcontext() as ctx:
        ctx.prec = 80
        f = Decimal.from_float(field[0])
        b0 = [Decimal.from_float(float(x))*f for x in direction(field)]
        # The rounded direction is normalized in decimal to preserve the null.
        norm = sum((x*x for x in b0), Decimal(0)).sqrt()
        b0 = [x*f/norm for x in b0]
        return np.array([0. if not np.any(row) else float(sum(
            ((b+Decimal.from_float(float(v)))**2 for b, v in zip(b0, row)),
            Decimal(0)).sqrt()-f) for row in components])


def request(case, quantity):
    if case not in CASES or quantity not in QUANTITIES:
        raise ValueError("unknown case or quantity")
    if importlib.metadata.version("numpy") != "2.2.6":
        raise RuntimeError("NumPy 2.2.6 required")
    from magnetic_survey import plan_geometry
    from magnetic_survey_json import InputError, parse_request

    acquisition, geom, points = geometry(case)
    declared = WRONG_FIELD if case == "wrongfield" else FIELD
    source_id = f"M04ENU1-{case}-{quantity}"
    n = len(points)
    c = 3 if quantity == QUANTITIES[0] else 1
    identity = {"kind": "identity"}
    field_record = dict(kind="uniform_inducing_field", F_nT=declared[0], I_deg=declared[1], D_deg=declared[2],
                        reference_epoch="Authored ENU1 uniform field", provenance="Synthetic uniform field, no IGRF evaluation",
                        source_sha256=sha(canonical(declared)), spatial_policy="explicit_uniform_approximation")
    prior = dict(lower_si=descriptor("float64", [192], [0.]*192), upper_si=descriptor("float64", [192], [.1]*192),
                 start_si=descriptor("float64", [192], [0.]*192), reference_si=descriptor("float64", [192], [0.]*192),
                 chi_scale_si=.01, lengths_m=descriptor("float64", [3], [360., 560., 500.]),
                 reference_in_smooth=True, spatial_weights="none", basis="Declared ENU1 synthetic prior")
    policy = dict(name="magnetic-nested-l2-irls-1", betas=[.0001, .001, .01, .1, 1., 10., 100., 1000.],
                  penalties=["l2", "sparse_smallness"], optimizer_binding=dict(accepted_source=None, accepted_export=None, epoch=None),
                  resource_profile="local_bounded")

    def document(values, original):
        obs = descriptor("float64", [n, c], values)
        digest = sha(original)
        processing = dict(nodes=[dict(id="original", parents=[], operation="original", input_sha256=digest,
                                      output_sha256=obs["sha256"], parameters_sha256=sha(canonical(identity)),
                                      parameters=identity, citation="Authored ENU1 synthetic acquisition")],
                          final_node="original", quantity=quantity, background_relation=RELATIONS[QUANTITIES.index(quantity)],
                          eligibility="explicit_induced_assumption")
        return dict(schema="magnetic-survey-inversion-1", intent="local_calibrate",
                    source=dict(id=source_id, kind="authored_synthetic", original_sha256=digest,
                                original_bytes=len(original), provider_url=None, rights="private_user_supplied",
                                scope="declared_subset" if case == "coverage" else "complete_acquisition",
                                citation="Authored M04 ENU1 synthetic data, no field observations"),
                    frame=dict(axes="ENU", coordinate_unit="m", vertical_positive="up", crs="Authored local Cartesian ENU",
                               vertical_datum="Authored local origin", origin=descriptor("float64", [3], [0., 0., 0.]),
                               transform_sha256=sha(b"m04-enu1-local-origin")),
                    inducing_field=field_record, acquisition=acquisition, geometry=geom, processing=processing,
                    observations=dict(quantity=quantity, unit="nT", values=obs, values_sha256=obs["sha256"]),
                    noise=dict(kind="diagonal_sd", unit="nT", values=descriptor("float64", [n, c], [SD]*(n*c)),
                               basis="explicit_conditional_gaussian", citation="Authored independent Gaussian SD 0.3 nT",
                               cross_partition_dependence="declared_absent"), prior=prior, policy=policy)

    # Seal geometry before generating any measurements or noise.
    provisional = document([0.]*(n*c), b"geometry-only")
    try:
        plan = plan_geometry(parse_request(canonical(provisional)))
    except InputError as error:
        if case != "coverage" or error.code != "partition":
            raise
        plan = None
    else:
        if case == "coverage":
            raise AssertionError("coverage negative unexpectedly passed")

    body_list = bodies(case)
    components = components_enu(points, body_list)
    clean = observable(components, FIELD, quantity)
    spawn_key = [SEED, CASES.index(case), QUANTITIES.index(quantity)]
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(spawn_key)))
    values = clean + rng.normal(0., SD, len(clean))
    header = "row_id,E_nT,N_nT,U_nT" if c == 3 else "row_id,value_nT"
    lines = [header]
    for row, row_values in zip(acquisition["row_ids"], values.reshape(n, c)):
        lines.append(",".join([row, *(format(float(v), ".17g") for v in row_values)]))
    original = ("\n".join(lines)+"\n").encode("ascii")
    doc = document(values, original)
    parse_request(canonical(doc))
    truth = dict(schema="m04-enu-truth-1", generator=VERSION, source_id=source_id, case=case, quantity=quantity,
                 physical_field_F_I_D=FIELD, declared_field_F_I_D=declared, bodies=body_list,
                 clean_components_enu_nT=components.tolist(), clean_observable_nT=clean.tolist(),
                 noise_spawn_key=spawn_key, noise_sd_nT=SD, original_sha256=sha(original),
                 geometry_seal_sha256=plan["identity"]["seal_sha256"] if plan else None,
                 claims=dict(field_observation=False, field_accepted=False, method_accepted=False))
    return doc, original, truth


def products():
    files, entries = {}, []
    for case in CASES:
        for quantity in QUANTITIES:
            doc, original, truth = request(case, quantity)
            stem = f"ENU1-{case}-{quantity}"
            members = {f"requests/{stem}.json": canonical(doc), f"originals/{stem}.csv": original,
                       f"truth/{stem}.json": canonical(truth)}
            files.update(members)
            entries.append(dict(source_id=doc["source"]["id"], case=case, quantity=quantity,
                                geometry_expected_eligible=case != "coverage",
                                members={name: dict(bytes=len(raw), sha256=sha(raw)) for name, raw in members.items()}))
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    manifest = dict(schema="m04-enu-acquisitions-1", generator=VERSION, generator_sha256_lf=sha(source),
                    versions={p: importlib.metadata.version(p) for p in ("numpy", "choclo")},
                    seed=SEED, cases=entries, field_observations=False, field_accepted=False)
    files["manifest.json"] = canonical(manifest)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(Path("E:/_Temp").resolve()) or output.is_relative_to(ROOT):
        parser.error("output must be under E:/_Temp outside the checkout")
    files = products()
    if args.check:
        if not output.is_dir() or any(p.is_symlink() for p in output.rglob("*")):
            raise ValueError("missing or unsafe output directory")
        actual = {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()}
        if actual != set(files) or any((output/name).read_bytes() != raw for name, raw in files.items()):
            raise ValueError("generated bytes differ")
    else:
        output.mkdir(parents=True, exist_ok=False)
        for name, raw in files.items():
            path = output/name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
    print(json.dumps(dict(generator=VERSION, files=len(files), manifest_sha256=sha(files["manifest.json"]))))


if __name__ == "__main__":
    main()
