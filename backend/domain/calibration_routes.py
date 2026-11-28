"""The calibration strips are independent of in-flight proofs."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import calibration
from domain.briefs import CalibrationInput
from domain.signals import SIGNALS
from domain.spill_model import ATTENTION_THRESHOLD, MODEL_SPEC

router = APIRouter(prefix="/calibration", tags=["Reference strip library"])


@router.get("/summary")
def population(_=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return {
            "model": MODEL_SPEC,
            "feature_inputs": SIGNALS,
            "priority_at": ATTENTION_THRESHOLD,
            "strips_by_contour": calibration.overview(conn),
        }


@router.post("/strips")
def register_strip(body: CalibrationInput, _=Depends(allow("admin"))):
    with transaction() as conn:
        return calibration.insert(conn, body.model_dump(mode="json"))
