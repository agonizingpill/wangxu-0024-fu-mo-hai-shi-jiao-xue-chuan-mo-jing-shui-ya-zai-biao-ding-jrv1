"""Expose the pool, hull, ballast and calibration asset registers."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import assets, calibration_book
from domain.contracts import HullInput, PackInput, Reference

router = APIRouter(tags=["教学设备与压载校样"])


@router.get("/equipment")
def equipment(_actor=Depends(allow())):
    with transaction() as conn:
        return {
            "hulls": conn.execute("SELECT * FROM model_hulls ORDER BY code LIMIT 100").fetchall(),
            "pools": conn.execute("SELECT * FROM basin_pools ORDER BY code LIMIT 100").fetchall(),
            "packs": conn.execute("SELECT * FROM ballast_packs ORDER BY code LIMIT 100").fetchall(),
        }


@router.post("/hulls", status_code=201)
def hull(body: HullInput, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return assets.register_hull(conn, body)


@router.post("/ballast-packs", status_code=201)
def pack(body: PackInput, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return assets.register_pack(conn, body)


@router.get("/hulls/{code}/calibration")
def references(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        assets.hull(conn, code)
        return {"pairs": calibration_book.for_hull(conn, code)}


@router.post("/hulls/{code}/calibration", status_code=201)
def reference(code: str, body: Reference, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return calibration_book.add(conn, code, body)
