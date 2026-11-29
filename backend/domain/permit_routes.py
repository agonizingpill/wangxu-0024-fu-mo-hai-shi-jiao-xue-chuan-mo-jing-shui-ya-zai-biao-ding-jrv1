"""Coordinate ballast planning, locked installation, trim measurements and permits."""
from typing import Literal

from fastapi import APIRouter, Depends, Query

from core.access import allow
from core.db import transaction
from domain import ballast_swap, pack_installation, planning_jobs, pool_permits, trim_witness
from domain.contracts import LayoutInput, PermitInput, SwapInput, TrimInput

router = APIRouter(tags=["压载实装与开放许可"])


@router.post("/basin-trials/{code}/ballast-plans", status_code=202)
def plan(code: str, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return planning_jobs.schedule(conn, code)


@router.post("/basin-trials/{code}/locked-layouts", status_code=201)
def layout(code: str, body: LayoutInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return pack_installation.lock_packs(conn, code, body, actor["username"])


@router.post("/basin-trials/{code}/trim-checks", status_code=201)
def measure(code: str, body: TrimInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return trim_witness.check(conn, code, body, actor["username"])


@router.get("/basin-trials/{code}/swap-advice")
def swap_advice(code: str, pocket: Literal["fore", "aft"] | None = Query(None),
                _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return ballast_swap.advise(conn, code, pocket=pocket)


@router.get("/basin-trials/{code}/swap-history")
def swap_history(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return ballast_swap.history(conn, code)


@router.get("/basin-trials/{code}/swaps/{swap_id}")
def swap_detail(code: str, swap_id: int, _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return ballast_swap.detail(conn, code, swap_id)


@router.post("/basin-trials/{code}/ballast-swaps", status_code=201)
def swap(code: str, body: SwapInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return ballast_swap.apply(conn, code, body, actor["username"])


@router.post("/basin-trials/{code}/permits", status_code=201)
def permit(code: str, body: PermitInput, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return pool_permits.issue(conn, code, body, actor["username"])
