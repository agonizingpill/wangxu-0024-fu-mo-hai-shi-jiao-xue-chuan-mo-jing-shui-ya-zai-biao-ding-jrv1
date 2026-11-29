"""Measure installed fore and aft drafts and classify evidence independently."""
from core.errors import DomainError
from domain.assets import hull
from domain.contracts import TrimStatus
from domain.draft_readings import MAX_RIPPLE_MM
from domain.pack_installation import latest
from domain.trial_book import draft_trial

TRIM_TOLERANCE_MM = 0.9


def check(conn, code, measurement, actor):
    trial = draft_trial(conn, code)
    layout = latest(conn, code)
    if layout is None or layout["id"] != measurement.layout_id:
        raise DomainError(
            409,
            "Trim witness must inspect the current locked pack layout; a layout replaced by a swap is rejected",
        )
    model = hull(conn, trial["hull"])
    max_error = max(abs(measurement.fore_mm - float(model["target_fore_mm"])),
                    abs(measurement.aft_mm - float(model["target_aft_mm"])))
    status = TrimStatus.PASSED if max_error <= TRIM_TOLERANCE_MM and measurement.ripple_mm <= MAX_RIPPLE_MM else TrimStatus.REDO
    return conn.execute(
        """
        INSERT INTO trim_checks(layout_id,witness_ref,fore_mm,aft_mm,ripple_mm,status,checked_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """, (layout["id"], measurement.witness_ref, measurement.fore_mm,
              measurement.aft_mm, measurement.ripple_mm, status, actor),
    ).fetchone()


def latest_check(conn, layout):
    if not layout:
        return None
    return conn.execute(
        "SELECT * FROM trim_checks WHERE layout_id=%s ORDER BY id DESC LIMIT 1", (layout["id"],),
    ).fetchone()
