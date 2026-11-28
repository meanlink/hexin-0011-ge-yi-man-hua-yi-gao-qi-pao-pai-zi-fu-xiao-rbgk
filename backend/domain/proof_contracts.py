"""Physical print review inputs."""
from pydantic import Field

from domain.briefs import Contract


class InkInput(Contract):
    ink_width_mm: float = Field(ge=0.1, le=300)
    ink_height_mm: float = Field(ge=0.1, le=300)
    proof_scale: float = Field(ge=0.5, le=2)
    corner_spill: bool
    review_note: str = Field(min_length=1, max_length=280)


class CloseInput(Contract):
    note: str = Field(min_length=1, max_length=280)
