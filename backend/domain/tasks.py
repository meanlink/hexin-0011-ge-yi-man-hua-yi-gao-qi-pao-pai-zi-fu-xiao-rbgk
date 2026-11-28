"""Dispatch press work from the durable worker queue."""
from core.errors import DomainError
from domain.proof_scoring import grade


def run(conn, kind, payload):
    if kind == "score_page_proof":
        return grade(conn, payload["proof_id"])
    raise DomainError(422, f"unsupported press task {kind}")
