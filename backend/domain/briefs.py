"""Input contracts for print edition setup and lettered artwork."""
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Locale(StrEnum):
    CHINESE = "zh-CN"
    ENGLISH = "en"
    JAPANESE = "ja"
    SPANISH = "es"


class BalloonShape(StrEnum):
    ELLIPSE = "ellipse"
    BOX = "box"
    BURST = "burst"


class ProofState(StrEnum):
    QUEUED = "queued"
    SCORED = "scored"
    SEALED = "sealed"
    RETURNED = "returned"
    SUPERSEDED = "superseded"


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class EditionInput(Contract):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,40}$")
    title: str = Field(min_length=1, max_length=160)
    locale: Locale
    page_count: int = Field(ge=1, le=200)
    source_reference: str = Field(min_length=1, max_length=140)


class GeometryInput(Contract):
    width_mm: float = Field(ge=4, le=220)
    height_mm: float = Field(ge=4, le=220)
    inset_mm: float = Field(ge=0, lt=110)
    shape: BalloonShape

    @model_validator(mode="after")
    def ensure_print_area(self):
        if min(self.width_mm, self.height_mm) - 2 * self.inset_mm < 1:
            raise ValueError("the inset must leave at least 1 mm of printable area on both axes")
        return self


class BalloonInput(GeometryInput):
    page_no: int = Field(ge=1, le=200)
    panel_no: int = Field(ge=1, le=99)
    slot_no: int = Field(ge=1, le=99)


class SettingInput(Contract):
    phrase: str = Field(min_length=1, max_length=500)
    point_size: float = Field(ge=6, le=36)
    line_height: float = Field(ge=1, le=2)


class CopyInput(SettingInput):
    based_on: int = Field(ge=0)
    note: str = Field(min_length=1, max_length=280)


class CalibrationInput(GeometryInput, SettingInput):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,44}$")
    observed_spill: bool
    origin: str = Field(min_length=3, max_length=120)
