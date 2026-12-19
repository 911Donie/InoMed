import uuid

from pydantic import BaseModel, Field


class Spoken(BaseModel):
    text: str = Field(min_length=2, max_length=600)


class TeachBackStart(BaseModel):
    prescription_item_id: uuid.UUID


class TeachBackAnswer(BaseModel):
    topic: str = Field(pattern="^(purpose|timing|food|duration|missed_dose|stopping)$")
    option_id: str = Field(min_length=1, max_length=64)


class RemedyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    how_taken: str | None = Field(default=None, max_length=255)


class SafetyCheckItem(BaseModel):
    medication_name: str = Field(min_length=1, max_length=255)
    dosage: str = Field(default="", max_length=100)


class SafetyCheckRequest(BaseModel):
    items: list[SafetyCheckItem] = Field(min_length=1, max_length=20)
    # The prescription being edited: its own medicines are about to be replaced, so they are not duplicates
    replaces_prescription_id: uuid.UUID | None = None


class AdvisoryCreate(BaseModel):
    district: str = Field(min_length=2, max_length=100)
    syndrome: str = Field(pattern="^(fever|stomach|respiratory)$")
