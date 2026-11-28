"""Asynchronous proof generation, physical review and seal operations."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import editions, press_inspection, proof_actions, proof_reads, proof_requests
from domain.proof_contracts import CloseInput, InkInput

router = APIRouter(tags=["Page proof and print review"])
reader = allow("admin", "operator", "viewer")
submitter = allow("operator")
reviewer = allow("admin")


@router.get("/editions/{edition_id}/pages/{page_no}/proofs")
def proof_history(edition_id: int, page_no: int, _=Depends(reader)):
    with transaction() as conn:
        editions.legal_page(editions.edition(conn, edition_id), page_no)
        return proof_reads.page_proofs(conn, edition_id, page_no)


@router.post("/editions/{edition_id}/pages/{page_no}/proofs")
def submit_page(edition_id: int, page_no: int, actor=Depends(submitter)):
    with transaction() as conn:
        return proof_requests.request_page(conn, edition_id, page_no, actor["username"])


@router.get("/proofs/{proof_id}")
def detail(proof_id: int, _=Depends(reader)):
    with transaction() as conn:
        return press_inspection.read_with_verdicts(conn, proof_id)


@router.post("/proofs/{proof_id}/balloons/{balloon_id}/measurement")
def add_ink(proof_id: int, balloon_id: int, body: InkInput, actor=Depends(reviewer)):
    with transaction() as conn:
        return press_inspection.measure(conn, proof_id, balloon_id, body.model_dump(), actor["username"])


@router.post("/proofs/{proof_id}/seal")
def seal(proof_id: int, body: CloseInput, actor=Depends(reviewer)):
    with transaction() as conn:
        return proof_actions.seal_page(conn, proof_id, body.note, actor["username"])


@router.post("/proofs/{proof_id}/return")
def send_back(proof_id: int, body: CloseInput, actor=Depends(reviewer)):
    with transaction() as conn:
        return proof_actions.return_page(conn, proof_id, body.note, actor["username"])
