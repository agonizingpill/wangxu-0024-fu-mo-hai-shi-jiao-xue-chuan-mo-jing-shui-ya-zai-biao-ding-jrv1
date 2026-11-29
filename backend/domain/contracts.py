"""Typed inputs for model-boat assets, ballast evidence and trim witnesses."""
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Code = Annotated[str, Field(min_length=2, max_length=48, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]+$")]
Draft = Annotated[float, Field(gt=0, lt=1000)]


class Socket(StrEnum):
    ROUND = "round"
    SLOT = "slot"


class TrimStatus(StrEnum):
    PASSED = "passed"
    REDO = "redo"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class HullInput(Input):
    code: Code
    model_name: str = Field(min_length=2, max_length=90)
    socket: Socket
    pocket_limit: int = Field(ge=200, le=3000)
    target_fore_mm: Draft
    target_aft_mm: Draft


class PackInput(Input):
    code: Code
    socket: Socket
    mass_g: int = Field(ge=50, le=3000)


class TrialInput(Input):
    code: Code
    hull: Code
    pool: Code
    opens_at: AwareDatetime
    closes_at: AwareDatetime

    @model_validator(mode="after")
    def valid_span(self):
        seconds = (self.closes_at - self.opens_at).total_seconds()
        if not 900 <= seconds <= 10800:
            raise ValueError("Teaching pool slot must span 15 minutes to 3 hours")
        return self


class DraftInput(Input):
    tide_ref: Code
    fore_mm: Draft
    aft_mm: Draft
    ripple_mm: float = Field(ge=0, le=100)


class Reference(Input):
    reference: Code
    fore_g: int = Field(ge=0, le=3000)
    aft_g: int = Field(ge=0, le=3000)
    fore_gain_mm: float = Field(ge=0, le=300)
    aft_gain_mm: float = Field(ge=0, le=300)


class LayoutInput(Input):
    job_id: int = Field(gt=0)
    fore_pack: Code
    aft_pack: Code
    lock_ref: Code


class TrimInput(Input):
    layout_id: int = Field(gt=0)
    witness_ref: Code
    fore_mm: Draft
    aft_mm: Draft
    ripple_mm: float = Field(ge=0, le=100)


class PermitInput(Input):
    trim_check_id: int = Field(gt=0)


class SwapInput(Input):
    lock_ref: Code
    base_layout_id: int = Field(gt=0)
    base_trim_check_id: int = Field(gt=0)
    pocket: Literal["fore", "aft"] | None = None
    claimed_pack: Code | None = None
