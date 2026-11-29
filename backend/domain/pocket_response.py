"""Fit nonnegative millimetre gains based on ballast mass in both pockets."""
from hashlib import sha256
import json

import numpy as np
from sklearn.linear_model import LinearRegression

from core.errors import DomainError


def learn(samples):
    design = np.array([[row["fore_g"], row["aft_g"]] for row in samples], dtype=float) / 1000.0
    if len(samples) < 6 or np.linalg.matrix_rank(design) < 2:
        raise DomainError(409, "Pocket calibration needs 6 readings across independent fore and aft loads")
    observed = np.array([[float(row["fore_gain_mm"]), float(row["aft_gain_mm"])] for row in samples])
    fit = LinearRegression(fit_intercept=False, positive=True).fit(design, observed)
    response = fit.coef_
    residual = float(np.linalg.norm(observed - fit.predict(design)))
    digest = sha256(json.dumps(samples, default=str, sort_keys=True).encode()).hexdigest()
    return response, {
        "method": "nonnegative_least_squares",
        "calibration_rows": len(samples), "calibration_sha256": digest,
        "response_mm_per_kg": response.round(5).tolist(),
        "combined_residual_mm": round(residual, 5),
    }
