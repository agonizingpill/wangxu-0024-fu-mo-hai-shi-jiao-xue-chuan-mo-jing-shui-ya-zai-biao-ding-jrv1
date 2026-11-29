"""Coordinate ballast planning, locked installation, trim measurements and permits."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import pack_installation, planning_jobs, pool_permits, trim_witness
from domain.contracts import LayoutInput, PermitInput, TrimInput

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


@router.post("/basin-trials/{code}/permits", status_code=201)
def permit(code: str, body: PermitInput, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return pool_permits.issue(conn, code, body, actor["username"])
