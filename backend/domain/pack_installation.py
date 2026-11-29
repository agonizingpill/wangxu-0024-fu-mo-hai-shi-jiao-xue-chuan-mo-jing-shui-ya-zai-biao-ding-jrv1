"""Check and attach exact model-backed packs using lock seals and shared shelf reservations."""
from core.errors import DomainError
from domain.assets import hull
from domain.trial_book import draft_trial


def latest(conn, code):
    return conn.execute(
        "SELECT * FROM ballast_layouts WHERE trial=%s ORDER BY id DESC LIMIT 1", (code,),
    ).fetchone()


def claim_lock(conn, socket):
    """Serialize every pack claim (installation or swap) for one socket.

    Both paths take this advisory lock before touching individual pack rows, so
    overlapping claims cannot deadlock and can never both win the same serial.
    """
    conn.execute("SELECT pg_advisory_xact_lock(hashtext('ballast:' || %s))", (socket,))


def lock_packs(conn, code, placement, actor):
    trial = draft_trial(conn, code)
    model = hull(conn, trial["hull"])
    claim_lock(conn, model["socket"])
    pack_codes = [placement.fore_pack, placement.aft_pack]
    packs = conn.execute(
        "SELECT * FROM ballast_packs WHERE code=ANY(%s) ORDER BY code FOR UPDATE", (pack_codes,),
    ).fetchall()
    if len(packs) != 2 or any(p["socket"] != model["socket"] or p["mass_g"] > model["pocket_limit"] for p in packs):
        raise DomainError(409, "Use two distinct packs compatible with the hull pockets")
    job = conn.execute("SELECT kind,status,result FROM jobs WHERE id=%s", (placement.job_id,)).fetchone()
    if not job or job["kind"] != "estimate_ballast" or job["status"] != "succeeded" or job["result"]["trial"] != code:
        raise DomainError(409, "Placement requires a completed ballast plan belonging to this trial")
    if job["result"]["recommended"] != {"fore_pack": placement.fore_pack, "aft_pack": placement.aft_pack}:
        raise DomainError(409, "Pack serials and pockets must match the completed recommendation")
    other = conn.execute(
        """
        SELECT 1 FROM basin_trials t JOIN LATERAL (
            SELECT fore_pack,aft_pack FROM ballast_layouts WHERE trial=t.code ORDER BY id DESC LIMIT 1
        ) reserved ON true WHERE t.code<>%s AND t.opens_at<%s AND t.closes_at>%s
            AND (reserved.fore_pack=ANY(%s) OR reserved.aft_pack=ANY(%s)) LIMIT 1
        """, (code, trial["closes_at"], trial["opens_at"], pack_codes, pack_codes),
    ).fetchone()
    if other:
        raise DomainError(409, "A serialized ballast pack is already reserved in an overlapping slot")
    return conn.execute(
        """
        INSERT INTO ballast_layouts(trial,job_id,fore_pack,aft_pack,lock_ref,installed_by)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (code, placement.job_id, placement.fore_pack, placement.aft_pack, placement.lock_ref, actor),
    ).fetchone()
