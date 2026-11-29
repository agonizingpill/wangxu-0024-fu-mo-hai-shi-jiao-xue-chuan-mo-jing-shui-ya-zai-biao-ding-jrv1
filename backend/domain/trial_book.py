"""Reserve a basin slot without overlapping another trial or sharing a teaching hull."""
from core.errors import DomainError
from domain.assets import hull


def reserve(conn, spec):
    model = hull(conn, spec.hull)
    conn.execute("SELECT 1 FROM model_hulls WHERE code=%s FOR UPDATE", (model["code"],)).fetchone()
    pool = conn.execute("SELECT code FROM basin_pools WHERE code=%s FOR UPDATE", (spec.pool,)).fetchone()
    if not pool:
        raise DomainError(404, "Teaching basin not found")
    conflict = conn.execute(
        """
        SELECT code FROM basin_trials WHERE (hull=%s OR pool=%s) AND opens_at<%s AND closes_at>%s LIMIT 1
        """, (spec.hull, spec.pool, spec.closes_at, spec.opens_at),
    ).fetchone()
    if conflict:
        raise DomainError(409, "Teaching hull or basin is already booked for this interval")
    return conn.execute(
        "INSERT INTO basin_trials(code,hull,pool,opens_at,closes_at) VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (spec.code, spec.hull, spec.pool, spec.opens_at, spec.closes_at),
    ).fetchone()


def get(conn, code, *, lock=False):
    query = "SELECT * FROM basin_trials WHERE code=%s"
    if lock:
        query += " FOR UPDATE"
    record = conn.execute(query, (code,)).fetchone()
    if not record:
        raise DomainError(404, "Basin trial not found")
    return record


def draft_trial(conn, code):
    trial = get(conn, code, lock=True)
    if conn.execute("SELECT 1 FROM pool_permits WHERE trial=%s", (code,)).fetchone():
        raise DomainError(409, "Teaching permit already sealed the basin record")
    return trial
