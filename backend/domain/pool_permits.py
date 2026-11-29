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
    if witness["layout_id"] != layout["id"]:
        raise DomainError(409, "A current passing fore and aft trim witness is required")
    if layout["installed_by"] == actor:
        raise DomainError(409, "Teaching sign-off requires a supervisor other than the pack installer")
    permit = conn.execute(
        """
        INSERT INTO pool_permits(trial,trim_check_id,signed_by) VALUES (%s,%s,%s) RETURNING *
        """, (code, witness["id"], actor),
    ).fetchone()
    return {**permit, "lock_ref": layout["lock_ref"], "layout_id": layout["id"]}


def for_trial(conn, code):
    return conn.execute(
        """
        SELECT p.*, l.lock_ref, l.id AS layout_id, t.status AS trim_status
        FROM pool_permits p
        JOIN trim_checks t ON t.id=p.trim_check_id
        JOIN ballast_layouts l ON l.id=t.layout_id
        WHERE p.trial=%s
        """, (code,),
    ).fetchone()
