"""Operator-matched M12 baseline and feasible learned correction.

The quadrature matrix is known only in the authored synthetic experiment.
This module makes no claim about unknown field ray paths.
"""
import numpy as np

import velocity_bounded_nullspace as bounded
import velocity_nullspace_refinement_v11 as previous
import velocity_validation as physics
import velocity_residual_learning as learned
import velocity_physics_refinement as features


def matched_operators(ops):
    return {name: {**op, "cell": op["oracle"]} for name, op in ops.items()}


def estimate(data, ops, lam, model):
    """Use observed picks and geometry only. No velocity labels enter inference."""
    base = physics.classical_predict(data, matched_operators(ops), lam)
    inputs = {"observed": data["observed"], "acquisition": data["acquisition"],
              "velocity": np.empty_like(base),
              "features": np.stack([features.input_features(t, ops[l]["cell"])
                  for t, l in zip(data["observed"], data["acquisition"], strict=True)])}
    previous._attach_model_features(inputs, base)
    prediction, _ = learned.predict(model, inputs, "cpu")
    return base, prediction


def refine(data, base, prediction, ops, alpha, bases):
    return bounded.refine(data, base, prediction, matched_operators(ops), alpha, bases)
