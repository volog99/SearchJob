"""Contatti per le candidature: facoltativi, con ripiego su quelli della scheda."""

import re
from typing import Any

from pydantic import BaseModel, EmailStr, field_validator


def normalize_phone(raw: str | None) -> str | None:
    if raw is None:
        return None
    digits = re.sub(r"[\s.\-/()]", "", raw)
    if re.fullmatch(r"(\+|00)?\d{6,15}", digits):
        if digits.startswith("00"):
            digits = "+" + digits[2:]
        if not digits.startswith("+"):
            digits = "+39" + digits
        return digits
    return raw.strip() or None


class Contacts(BaseModel):
    email: EmailStr | None = None
    phone: str | None = None

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return normalize_phone(value)

    @field_validator("email", mode="before")
    @classmethod
    def _empty_email(cls, value: Any) -> Any:
        return value or None


def effective_contacts(profile: Any) -> Contacts:
    own = Contacts.model_validate(profile.contacts or {})
    basics = ((profile.sheet or {}).get("basics") or {})
    try:
        sheet = Contacts(email=basics.get("email"), phone=basics.get("phone"))
    except ValueError:
        sheet = Contacts(phone=basics.get("phone"))
    return Contacts(email=own.email or sheet.email, phone=own.phone or sheet.phone)
