"""Approve a teaching permit only for the latest passing installed trim witness."""
from core.errors import DomainError
from domain.contracts import TrimStatus
from domain.pack_installation import latest
from domain.trial_book import draft_trial
from domain.trim_witness import latest_check


def issue(conn, code, proof, actor):
    draft_trial(conn, code)
    layout = latest(conn, code)
    witness = latest_check(conn, layout)
    if not witness or witness["id"] != proof.trim_check_id or witness["status"] != TrimStatus.PASSED:
        raise DomainError(409, "A current passing fore and aft trim witness is required")
    if layout["installed_by"] == actor:
        raise DomainError(409, "Teaching sign-off requires a supervisor other than the pack installer")
    return conn.execute(
        """
        INSERT INTO pool_permits(trial,trim_check_id,signed_by) VALUES (%s,%s,%s) RETURNING *
        """, (code, witness["id"], actor),
    ).fetchone()


def for_trial(conn, code):
    return conn.execute("SELECT * FROM pool_permits WHERE trial=%s", (code,)).fetchone()
