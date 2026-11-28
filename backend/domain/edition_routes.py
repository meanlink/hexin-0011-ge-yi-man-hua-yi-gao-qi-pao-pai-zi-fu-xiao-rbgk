"""Imposition, copy amendments and press release API."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import balloons, copybook, editions, page_index, press_handoff
from domain.briefs import BalloonInput, CopyInput, EditionInput

router = APIRouter(prefix="/editions", tags=["Imposition and press release"])
staff = allow("admin", "operator")
reader = allow("admin", "operator", "viewer")
reviewer = allow("admin")


@router.get("")
def list_editions(_=Depends(reader)):
    with transaction() as conn:
        return editions.recent(conn)


@router.post("")
def add_edition(body: EditionInput, actor=Depends(staff)):
    with transaction() as conn:
        return editions.create(conn, body.model_dump(mode="json"), actor["username"])


@router.get("/{edition_id}")
def readiness(edition_id: int, _=Depends(reader)):
    with transaction() as conn:
        return page_index.checklist(conn, edition_id)


@router.get("/{edition_id}/pages/{page_no}/balloons")
def artboard(edition_id: int, page_no: int, _=Depends(reader)):
    with transaction() as conn:
        return balloons.page_with_copy(conn, edition_id, page_no)


@router.post("/{edition_id}/balloons")
def add_slot(edition_id: int, body: BalloonInput, _=Depends(staff)):
    with transaction() as conn:
        return balloons.add(conn, edition_id, body.model_dump(mode="json"))


@router.get("/{edition_id}/balloons/{balloon_id}/copy")
def get_copy(edition_id: int, balloon_id: int, _=Depends(reader)):
    with transaction() as conn:
        return copybook.revisions(conn, edition_id, balloon_id)


@router.post("/{edition_id}/balloons/{balloon_id}/copy")
def append_copy(edition_id: int, balloon_id: int, body: CopyInput, actor=Depends(staff)):
    with transaction() as conn:
        return copybook.append(conn, edition_id, balloon_id, body.model_dump(), actor["username"])


@router.post("/{edition_id}/handoff")
def release(edition_id: int, actor=Depends(reviewer)):
    with transaction() as conn:
        return press_handoff.publish(conn, edition_id, actor["username"])


@router.get("/{edition_id}/handoff")
def handoff(edition_id: int, _=Depends(reader)):
    with transaction() as conn:
        return press_handoff.manifest(conn, edition_id)
