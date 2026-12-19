from pydantic import BaseModel, Field, field_validator

from app.ai.service import FEATURES
from app.schemas.clinical import PrescriptionItemIn


class EngineUpdate(BaseModel):
    active_provider: str | None = Field(default=None, pattern="^(anthropic|openai|gemini)$")
    daily_limit: int = Field(ge=1, le=100_000)
    features: dict[str, bool]

    @field_validator("features")
    @classmethod
    def _known(cls, v: dict[str, bool]) -> dict[str, bool]:
        if set(v) - set(FEATURES):
            raise ValueError("Unknown feature.")
        return v


class ProviderUpdate(BaseModel):
    api_key: str | None = Field(default=None, min_length=8, max_length=400, pattern=r"^[\x21-\x7e]+$")
    model: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][\w.:/-]{1,118}$")


class MyAIChoice(BaseModel):
    allowed: bool


class DayDescription(BaseModel):
    text: str = Field(min_length=10, max_length=1500)


class RehearsalRequest(BaseModel):
    items: list[PrescriptionItemIn] = Field(min_length=1, max_length=20)


class PractiseRequest(BaseModel):
    item: PrescriptionItemIn
    said: str = Field(min_length=3, max_length=1500)


class StripCheck(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    ingredients: list[str] = Field(default_factory=list, max_length=8)
    strength: str | None = Field(default=None, max_length=80)
    expiry_month: int | None = Field(default=None, ge=1, le=12)
    expiry_year: int | None = Field(default=None, ge=2000, le=2100)
