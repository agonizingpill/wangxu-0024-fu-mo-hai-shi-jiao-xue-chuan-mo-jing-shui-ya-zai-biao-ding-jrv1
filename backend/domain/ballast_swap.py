"""Plan and apply a single-pocket ballast swap on a locked, measured layout.

A swap only ever replaces one pocket's pack. It starts from the latest trim
witness of the current lock seal, refuses to act when the water was not still
or the hull already sits inside the trim tolerance, and picks the claimable
pack that most reduces the largest fore/aft deviation under the original
non-negative fit used to lock the layout. Claiming the new pack, returning the
old one and sealing the new lock happen in one transaction; replaying the same
lock seal returns the committed swap instead of claiming again.
"""
import numpy as np
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.assets import hull
from domain.draft_readings import MAX_RIPPLE_MM
from domain.pack_installation import claim_lock, latest
from domain.trial_book import draft_trial, get
from domain.trim_witness import TRIM_TOLERANCE_MM, latest_check

POCKETS = ("fore", "aft")
ALTERNATIVE_LIMIT = 5
REASONS = {
    "proposed": "A claimable single-pack change reduces the largest deviation",
    "no_measurement": "The current lock seal has no measured trim witness",
    "ripple_exceeded": f"Ripple exceeded {MAX_RIPPLE_MM} mm, retest the still water before changing ballast",
    "target_met": f"Current drafts are already within {TRIM_TOLERANCE_MM} mm of target",
    "no_claimable_pack": "No claimable replacement pack fits the pocket",
    "no_improvement": "No claimable single-pack change reduces the largest deviation",
}


def latest_swap(conn, code):
    return conn.execute(
        "SELECT * FROM ballast_swaps WHERE trial=%s ORDER BY id DESC LIMIT 1", (code,),
    ).fetchone()


def history(conn, code):
    get(conn, code)
    return {
        "trial": code,
        "swaps": conn.execute(
            "SELECT * FROM ballast_swaps WHERE trial=%s ORDER BY id DESC", (code,),
        ).fetchall(),
    }


def detail(conn, code, swap_id):
    get(conn, code)
    row = conn.execute(
        "SELECT * FROM ballast_swaps WHERE trial=%s AND id=%s", (code, swap_id),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Ballast swap not found")
    row["movements"] = conn.execute(
        "SELECT * FROM pack_movements WHERE layout_id=%s ORDER BY id", (row["new_layout_id"],),
    ).fetchall()
    return row


def original_fit(conn, layout):
    """Return the fit that produced the locked layout, never a fresh refit."""
    job = conn.execute("SELECT id,status,result FROM jobs WHERE id=%s", (layout["job_id"],)).fetchone()
    if job is None or job["status"] != "succeeded" or not job["result"]:
        raise DomainError(409, "The original ballast fit of the locked layout is unavailable")
    result = job["result"]
    coefficients = result.get("response_mm_per_kg")
    if (not isinstance(coefficients, list) or len(coefficients) != 2
            or any(not isinstance(row, list) or len(row) != 2 for row in coefficients)):
        raise DomainError(409, "The original ballast fit of the locked layout is incomplete")
    return {
        "job_id": job["id"],
        "source": "locked_layout_plan",
        "calibration_rows": result.get("calibration_rows"),
        "calibration_sha256": result.get("calibration_sha256"),
        "response_mm_per_kg": [[float(value) for value in row] for row in coefficients],
    }


def claimable_packs(conn, model, trial):
    return conn.execute(
        """
        SELECT p.* FROM ballast_packs p
        WHERE p.socket=%s AND p.mass_g<=%s AND NOT EXISTS(
            SELECT 1 FROM basin_trials t JOIN LATERAL (
                SELECT fore_pack,aft_pack FROM ballast_layouts
                WHERE trial=t.code ORDER BY id DESC LIMIT 1
            ) chosen ON true
            WHERE t.code<>%s AND t.opens_at<%s AND t.closes_at>%s
              AND p.code IN (chosen.fore_pack,chosen.aft_pack)
        ) ORDER BY p.mass_g, p.code
        """, (model["socket"], model["pocket_limit"], trial["code"], trial["closes_at"], trial["opens_at"]),
    ).fetchall()


def _lock_catalog(conn, model):
    """Serialize swaps and installations that could claim the same packs.

    The socket advisory lock is taken first (matching ``lock_packs``) and every
    pack of the hull's socket is then row-locked. A concurrent installation in
    an overlapping slot therefore either commits first and is excluded from the
    claimable set, or waits and re-reads the committed swap.
    """
    claim_lock(conn, model["socket"])
    conn.execute(
        "SELECT 1 FROM ballast_packs WHERE socket=%s ORDER BY code FOR UPDATE", (model["socket"],),
    ).fetchall()


def _measurement(check):
    if check is None:
        return None
    return {
        "trim_check_id": check["id"],
        "layout_id": check["layout_id"],
        "fore_mm": float(check["fore_mm"]),
        "aft_mm": float(check["aft_mm"]),
        "ripple_mm": float(check["ripple_mm"]),
        "status": check["status"],
    }


def _advice_shell(trial, layout, check, model):
    return {
        "trial": trial["code"],
        "base_layout_id": layout["id"],
        "base_lock_ref": layout["lock_ref"],
        "base_trim_check_id": check["id"] if check else None,
        "base_measurement": _measurement(check),
        "target_mm": {"fore_mm": float(model["target_fore_mm"]), "aft_mm": float(model["target_aft_mm"])},
        "thresholds_mm": {"ripple_max_mm": MAX_RIPPLE_MM, "trim_tolerance_mm": TRIM_TOLERANCE_MM},
        "policy": "single_pocket_only",
    }


def rank_swaps(*, response, measured, target, layout, catalog, packs, pocket=None):
    """Rank every claimable single-pocket change by largest fore/aft deviation.

    ``response`` is the original fitted coefficient matrix with one column per
    pocket (sklearn stores targets x features). ``layout`` and ``catalog`` map
    pack codes to their installed pocket and mass. Returns candidates sorted
    best-first with their mass delta versus the pack being returned.
    """
    response = np.asarray(response, dtype=float)
    measured = np.asarray(measured, dtype=float)
    target = np.asarray(target, dtype=float)
    evaluated = []
    for side in POCKETS:
        if pocket is not None and side != pocket:
            continue
        effect = response[:, 0 if side == "fore" else 1]
        old_pack = layout[f"{side}_pack"]
        other_pack = layout["aft_pack" if side == "fore" else "fore_pack"]
        for pack in packs:
            if pack in (old_pack, other_pack):
                continue
            delta = (catalog[pack] - catalog[old_pack]) / 1000.0
            estimate = measured + effect * delta
            if float(estimate[0]) <= 0 or float(estimate[1]) <= 0:
                continue
            error = float(np.max(np.abs(estimate - target)))
            evaluated.append({
                "pocket": side,
                "returned_pack": old_pack,
                "returned_mass_g": catalog[old_pack],
                "claimed_pack": pack,
                "claimed_mass_g": catalog[pack],
                "mass_change_g": catalog[pack] - catalog[old_pack],
                "estimated_fore_mm": round(float(estimate[0]), 3),
                "estimated_aft_mm": round(float(estimate[1]), 3),
                "maximum_deviation_mm": round(error, 4),
                "improvement_mm": round(float(np.max(np.abs(measured - target))) - error, 4),
            })
    evaluated.sort(key=lambda row: (
        row["maximum_deviation_mm"], row["claimed_mass_g"], row["claimed_pack"], row["pocket"],
    ))
    return evaluated


def evaluate(conn, trial, layout, check, model, *, pocket=None, lock=False):
    if lock:
        _lock_catalog(conn, model)
    advice = _advice_shell(trial, layout, check, model)
    packs = claimable_packs(conn, model, trial)
    fit = original_fit(conn, layout)
    advice["original_fit"] = fit
    advice["claimable_packs"] = [pack["code"] for pack in packs]

    if check is None:
        return _finish(advice, [], None, "no_measurement")
    if float(check["ripple_mm"]) > MAX_RIPPLE_MM:
        return _finish(advice, [], None, "ripple_exceeded")

    measured = [float(check["fore_mm"]), float(check["aft_mm"])]
    target = [float(model["target_fore_mm"]), float(model["target_aft_mm"])]
    current_error = float(np.max(np.abs(np.array(measured) - np.array(target))))
    advice["current_max_deviation_mm"] = round(current_error, 4)
    if current_error <= TRIM_TOLERANCE_MM:
        return _finish(advice, [], None, "target_met")

    catalog = {
        row["code"]: int(row["mass_g"])
        for row in conn.execute("SELECT code,mass_g FROM ballast_packs").fetchall()
    }
    evaluated = rank_swaps(
        response=fit["response_mm_per_kg"], measured=measured, target=target,
        layout=layout, catalog=catalog, packs=[pack["code"] for pack in packs], pocket=pocket,
    )
    best = evaluated[0] if evaluated and evaluated[0]["improvement_mm"] > 0 else None
    reason = "proposed" if best else ("no_claimable_pack" if not evaluated else "no_improvement")
    return _finish(advice, evaluated, best, reason)


def _finish(advice, evaluated, best, reason):
    advice["evaluated_count"] = len(evaluated)
    advice["alternatives"] = evaluated[1:1 + ALTERNATIVE_LIMIT]
    advice["proposal"] = best
    advice["needed"] = best is not None
    advice["reason"] = reason
    advice["reason_detail"] = REASONS[reason]
    return advice


def advise(conn, code, *, pocket=None):
    trial = get(conn, code)
    layout = latest(conn, code)
    if layout is None:
        raise DomainError(409, "A locked ballast layout is required before swapping")
    model = hull(conn, trial["hull"])
    return evaluate(conn, trial, layout, latest_check(conn, layout), model, pocket=pocket)


def _replay(conn, code, spec):
    """Return the committed swap for a repeated lock seal, claiming nothing again."""
    layout = conn.execute("SELECT * FROM ballast_layouts WHERE lock_ref=%s", (spec.lock_ref,)).fetchone()
    if layout is None:
        return None
    if layout["trial"] != code:
        raise DomainError(409, "Lock seal is already used by another basin trial")
    swap = conn.execute("SELECT * FROM ballast_swaps WHERE new_layout_id=%s", (layout["id"],)).fetchone()
    if swap is None:
        raise DomainError(409, "Lock seal is already used by a layout that is not a swap")
    if spec.pocket is not None and swap["pocket"] != spec.pocket:
        raise DomainError(409, "Lock seal already sealed a different ballast swap")
    if spec.claimed_pack is not None and swap["claimed_pack"] != spec.claimed_pack:
        raise DomainError(409, "Lock seal already sealed a different ballast swap")
    movements = conn.execute(
        "SELECT * FROM pack_movements WHERE layout_id=%s ORDER BY id", (layout["id"],),
    ).fetchall()
    return {"swap": swap, "layout": layout, "movements": movements, "advice": swap["basis"], "replayed": True}


def apply(conn, code, spec, actor):
    get(conn, code)
    replayed = _replay(conn, code, spec)
    if replayed is not None:
        return replayed

    trial = draft_trial(conn, code)
    replayed = _replay(conn, code, spec)
    if replayed is not None:
        return replayed

    layout = latest(conn, code)
    if layout is None:
        raise DomainError(409, "A locked ballast layout is required before swapping")
    check = latest_check(conn, layout)
    model = hull(conn, trial["hull"])

    stale = (
        (spec.base_layout_id is not None and layout["id"] != spec.base_layout_id)
        or (spec.base_trim_check_id is not None
            and (check is None or check["id"] != spec.base_trim_check_id))
    )
    if stale:
        fresh = evaluate(conn, trial, layout, check, model, pocket=spec.pocket)
        raise DomainError(
            409,
            "The starting lock seal or trim witness changed; the earlier swap suggestion is withdrawn and recomputed",
            {"advice": fresh, "withdrawn_suggestion": True},
        )

    advice = evaluate(conn, trial, layout, check, model, pocket=spec.pocket, lock=True)
    if not advice["needed"]:
        raise DomainError(409, f"Ballast swap is not required: {advice['reason_detail']}", {"advice": advice})
    proposal = advice["proposal"]
    if spec.claimed_pack is not None and spec.claimed_pack != proposal["claimed_pack"]:
        raise DomainError(
            409, "Requested pack is not the claimable pack with the greatest deviation reduction",
            {"advice": advice, "withdrawn_suggestion": True},
        )

    fore_pack = proposal["claimed_pack"] if proposal["pocket"] == "fore" else layout["fore_pack"]
    aft_pack = proposal["claimed_pack"] if proposal["pocket"] == "aft" else layout["aft_pack"]
    advice["applied_lock_ref"] = spec.lock_ref
    advice["decided_by"] = actor

    new_layout = conn.execute(
        """
        INSERT INTO ballast_layouts(trial,job_id,fore_pack,aft_pack,lock_ref,installed_by)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (code, layout["job_id"], fore_pack, aft_pack, spec.lock_ref, actor),
    ).fetchone()
    for direction, pack in (("return", proposal["returned_pack"]), ("claim", proposal["claimed_pack"])):
        conn.execute(
            """
            INSERT INTO pack_movements(trial,pack,layout_id,direction) VALUES (%s,%s,%s,%s)
            ON CONFLICT (layout_id,pack,direction) DO NOTHING
            """, (code, pack, new_layout["id"], direction),
        )
    swap = conn.execute(
        """
        INSERT INTO ballast_swaps(
            trial,base_trim_check_id,old_layout_id,new_layout_id,pocket,
            returned_pack,claimed_pack,basis,decided_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """, (code, check["id"], layout["id"], new_layout["id"], proposal["pocket"],
              proposal["returned_pack"], proposal["claimed_pack"], Jsonb(advice), actor),
    ).fetchone()
    movements = conn.execute(
        "SELECT * FROM pack_movements WHERE layout_id=%s ORDER BY id", (new_layout["id"],),
    ).fetchall()
    return {"swap": swap, "layout": new_layout, "movements": movements, "advice": advice, "replayed": False}
