"""Manage teaching hull tolerances and serialized ballast packs."""
from core.errors import DomainError


def hull(conn, code):
    row = conn.execute("SELECT * FROM model_hulls WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Teaching hull not found")
    return row


def register_hull(conn, spec):
    return conn.execute(
        """
        INSERT INTO model_hulls(code,model_name,socket,pocket_limit,target_fore_mm,target_aft_mm)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (spec.code, spec.model_name, spec.socket, spec.pocket_limit, spec.target_fore_mm, spec.target_aft_mm),
    ).fetchone()


def register_pack(conn, spec):
    return conn.execute(
        "INSERT INTO ballast_packs(code,socket,mass_g) VALUES (%s,%s,%s) RETURNING *",
        (spec.code, spec.socket, spec.mass_g),
    ).fetchone()


def compatible_packs(conn, model, trial):
    return conn.execute(
        """
        SELECT p.* FROM ballast_packs p WHERE p.socket=%s AND p.mass_g<=%s AND NOT EXISTS(
            SELECT 1 FROM basin_trials t JOIN LATERAL (
                SELECT fore_pack,aft_pack FROM ballast_layouts
                WHERE trial=t.code ORDER BY id DESC LIMIT 1
            ) chosen ON true WHERE t.code<>%s AND t.opens_at<%s AND t.closes_at>%s
              AND p.code IN (chosen.fore_pack,chosen.aft_pack)
        ) ORDER BY p.code LIMIT 200
        """, (model["socket"], model["pocket_limit"], trial["code"], trial["closes_at"], trial["opens_at"]),
    ).fetchall()
