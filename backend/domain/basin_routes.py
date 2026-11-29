"""Reserve a static-water window and publish the evidence for each basin trial."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import ballast_swap, draft_readings, pack_installation, pool_permits, trial_book, trim_witness
from domain.contracts import DraftInput, TrialInput

router = APIRouter(tags=["静水排课与测量"])


@router.post("/basin-trials", status_code=201)
def reserve(body: TrialInput, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return trial_book.reserve(conn, body)


@router.get("/basin-trials/{code}")
def status(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        trial = trial_book.get(conn, code)
        layout = pack_installation.latest(conn, code)
        return {"trial": trial, "unloaded_draft": draft_readings.for_trial(conn, code), "layout": layout,
                "latest_trim_check": trim_witness.latest_check(conn, layout),
                "latest_swap": ballast_swap.latest_swap(conn, code),
                "permit": pool_permits.for_trial(conn, code)}


@router.post("/basin-trials/{code}/draft", status_code=201)
def draft(code: str, body: DraftInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return draft_readings.record(conn, code, body, actor["username"])
