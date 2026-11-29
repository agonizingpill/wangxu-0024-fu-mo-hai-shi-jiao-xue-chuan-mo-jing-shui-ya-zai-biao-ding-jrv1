"""Store paired fore and aft pocket experiments with their actual measured gains."""
from core.errors import DomainError
from domain.assets import hull


def add(conn, code, reading):
    model = hull(conn, code)
    if not 0 < max(reading.fore_g, reading.aft_g) <= model["pocket_limit"]:
        raise DomainError(409, "Reference weights must fit the hull pockets")
    return conn.execute(
        """
        INSERT INTO calibration_pairs(reference,hull,fore_g,aft_g,fore_gain_mm,aft_gain_mm)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """,
        (reading.reference, code, reading.fore_g, reading.aft_g, reading.fore_gain_mm, reading.aft_gain_mm),
    ).fetchone()


def for_hull(conn, code):
    return conn.execute(
        "SELECT reference,fore_g,aft_g,fore_gain_mm,aft_gain_mm FROM calibration_pairs "
        "WHERE hull=%s ORDER BY reference LIMIT 300", (code,),
    ).fetchall()
