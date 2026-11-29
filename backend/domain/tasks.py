"""Dispatch durable ballast-estimation jobs."""
from core.errors import DomainError
from domain.planning_jobs import analyze


def run(conn, kind, payload):
    if kind != "estimate_ballast":
        raise DomainError(422, "Unknown ballast planning task")
    return analyze(conn, payload["trial"])
