"""Public JSON API surface of the lettering service."""
from fastapi import APIRouter

from domain import (
    calibration_routes,
    edition_routes,
    proof_routes,
    size_suggestion_routes,
)

router = APIRouter()
router.include_router(edition_routes.router)
router.include_router(proof_routes.router)
router.include_router(calibration_routes.router)
router.include_router(size_suggestion_routes.router)
