"""Compare physical ballast pack pairs against the target draft and one another."""
import numpy as np

from core.errors import DomainError


def suggest(model, response, baseline, packs):
    gauges = np.array([float(baseline["fore_mm"]), float(baseline["aft_mm"])])
    target = np.array([float(model["target_fore_mm"]), float(model["target_aft_mm"])])
    by_mass = {}
    for pack in packs:
        by_mass.setdefault(pack["mass_g"], []).append(pack["code"])
    candidates = []
    for fore_g, a in by_mass.items():
        for aft_g, b in by_mass.items():
            if a[0] == b[0] and len(b) < 2:
                continue
            estimate = gauges + response @ np.array([fore_g, aft_g]) / 1000
            error = float(np.max(np.abs(estimate - target)))
            candidates.append((error, fore_g + aft_g, a[0], b[int(a[0] == b[0])], estimate))
    if not candidates:
        raise DomainError(409, "Two distinct compatible ballast packs are required")
    error, _, fore, aft, estimate = min(candidates, key=lambda row: row[:4])
    return {
        "recommended": {"fore_pack": fore, "aft_pack": aft},
        "estimated_fore_mm": round(float(estimate[0]), 3),
        "estimated_aft_mm": round(float(estimate[1]), 3),
        "maximum_error_mm": round(error, 4),
    }
