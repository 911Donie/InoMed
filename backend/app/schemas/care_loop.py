import uuid

from pydantic import BaseModel, Field


class Spoken(BaseModel):
    text: str = Field(min_length=2, max_length=600)


class SafetyCheckItem(BaseModel):
    medication_name: str = Field(min_length=1, max_length=255)
    dosage: str = Field(default="", max_length=100)


class SafetyCheckRequest(BaseModel):
    items: list[SafetyCheckItem] = Field(min_length=1, max_length=20)
    # The prescription being edited: its own medicines are about to be replaced, so they are not duplicates
    replaces_prescription_id: uuid.UUID | None = None
