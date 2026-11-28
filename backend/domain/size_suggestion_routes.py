"""Uniform point-size previews and whole-group adoption."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import size_suggestions
from domain.briefs import SizeAdoptionInput, SizeGroupInput

router = APIRouter(prefix="/editions/{edition_id}/size-suggestions",
                   tags=["Uniform point sizes"])
reader = allow("admin", "operator", "viewer")
letterer = allow("operator")


@router.post("")
def preview_group(edition_id: int, body: SizeGroupInput, actor=Depends(letterer)):
    with transaction() as conn:
        return size_suggestions.preview(
            conn, edition_id, body.balloon_ids, body.min_point_size, actor["username"]
        )


@router.get("")
def history(edition_id: int, _=Depends(reader)):
    with transaction() as conn:
        return size_suggestions.recent(conn, edition_id)


@router.get("/{suggestion_id}")
def detail(edition_id: int, suggestion_id: int, _=Depends(reader)):
    with transaction() as conn:
        return size_suggestions.detail(conn, suggestion_id, edition_id)


@router.post("/{suggestion_id}/adopt")
def adopt(edition_id: int, suggestion_id: int, body: SizeAdoptionInput,
          actor=Depends(letterer)):
    with transaction() as conn:
        return size_suggestions.adopt(
            conn, suggestion_id, body.reference, actor["username"], body.digest, edition_id
        )


@router.get("/{suggestion_id}/receipt")
def receipt(edition_id: int, suggestion_id: int, _=Depends(reader)):
    with transaction() as conn:
        return size_suggestions.receipt(conn, suggestion_id, edition_id)
