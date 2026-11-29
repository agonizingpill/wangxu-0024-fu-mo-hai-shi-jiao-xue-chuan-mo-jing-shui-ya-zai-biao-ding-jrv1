"""Generate a trim recommendation from trial evidence and compatible physical packs."""
from core.errors import DomainError
from core.jobs import enqueue
from domain.assets import compatible_packs, hull
from domain.calibration_book import for_hull
from domain.draft_readings import for_trial
from domain.pair_selection import suggest
from domain.pocket_response import learn
from domain.trial_book import draft_trial


def schedule(conn, code):
    draft_trial(conn, code)
    if for_trial(conn, code) is None:
        raise DomainError(409, "Record the unloaded hull's still-water draft before planning")
    return enqueue(conn, "estimate_ballast", {"trial": code})


def analyze(conn, code):
    trial = draft_trial(conn, code)
    baseline = for_trial(conn, code)
    model = hull(conn, trial["hull"])
    coefficients, report = learn(for_hull(conn, model["code"]))
    return {"trial": code, **report, **suggest(model, coefficients, baseline, compatible_packs(conn, model, trial))}
