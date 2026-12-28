"""Shared strict, solver-free profile screening for local and browser use."""


def screen_profile(raw: bytes, fmt: str) -> dict:
    """Return all parsed observations and flag-only QC under the declared format."""
    if fmt == "pygimli-ert-ohm":
        import ert

        survey = ert.parse_ohm_bytes(raw)
        arrays = {"sensor_xz_m": survey.sensors_xz_m.tolist(), "abmn_zero_based": survey.abmn.tolist(),
                  "resistance_ohm": survey.resistance_ohm.tolist()}
        frame = "local x/z metres; z positive upward, vertical datum unknown"
        quantity = "signed electrode resistance in ohms"
        qc = ert.qc(survey)
    elif fmt == "pygimli-traveltime-sgt":
        import traveltime

        survey = traveltime.parse_sgt_bytes(raw)
        arrays = {"sensor_xy_m": survey.sensor_xy_m.tolist(), "shot_geophone_zero_based": survey.shot_geophone.tolist(),
                  "time_s": survey.time_s.tolist()}
        frame = "local x/y in metres under the declared convention; vertical sign and datum not file-declared"
        quantity = "first-arrival time in seconds under the declared convention"
        qc = traveltime.qc(survey)
    else:
        raise ValueError(f"unsupported profile format {fmt}")
    return {"coordinate_frame": frame, "quantity": quantity, "arrays": arrays, "qc": qc,
            "uncertainty": {"status": "not_supplied", "values": None},
            "inversion_performed": False, "model_eligible": False}
