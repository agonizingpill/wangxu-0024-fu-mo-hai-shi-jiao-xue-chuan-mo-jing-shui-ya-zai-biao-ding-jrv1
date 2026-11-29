"""Record reference drafts of an unloaded hull in suitable static water."""
from core.errors import DomainError
from domain.trial_book import draft_trial

MAX_RIPPLE_MM = 0.7


def record(conn, trial, sample, actor):
    draft_trial(conn, trial)
    if sample.ripple_mm > MAX_RIPPLE_MM:
        raise DomainError(409, "Initial draft requires still water with ripple at most 0.7 mm")
    return conn.execute(
        """
        INSERT INTO dry_drafts(trial,tide_ref,fore_mm,aft_mm,ripple_mm,signed_by)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (trial, sample.tide_ref, sample.fore_mm, sample.aft_mm, sample.ripple_mm, actor),
    ).fetchone()


def for_trial(conn, trial):
    return conn.execute("SELECT * FROM dry_drafts WHERE trial=%s", (trial,)).fetchone()
