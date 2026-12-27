import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

Diet = Literal["veg", "nonveg", "jain", "eggetarian"]


def normalize_mobile(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    compact = re.sub(r"[ ()-]", "", value.strip())
    if not re.fullmatch(r"(?:\+91|91)?[6-9][0-9]{9}", compact):
        raise ValueError("Enter a valid 10-digit Indian mobile number (optional +91 prefix).")
    return "+91" + compact[-10:]


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=100)
    address: str = Field(default="", max_length=300)
    city: str = Field(min_length=2, max_length=60)
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list, max_length=30)
    default_budget: int = Field(default=500, ge=0, le=100000)
    # Optional for backward-compatible REST clients and evaluation profiles.
    # The web registration form requires a mobile number.
    mobile_number: str | None = Field(default=None, max_length=30)
    sms_opt_in: bool = False
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, value: str | None) -> str | None:
        return normalize_mobile(value)

    @model_validator(mode="after")
    def check_sms_consent(self):
        if self.sms_opt_in and not self.mobile_number:
            raise ValueError("A mobile number is required to opt in to SMS updates.")
        return self

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip().lower() for value in values if value.strip()]
        return sorted(set(cleaned))

    @field_validator("city")
    @classmethod
    def normalize_city(cls, value: str) -> str:
        return value.strip().title()


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    profile: ProfileInput


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diet: Diet
    allergens: list[str] = Field(default_factory=list, max_length=30)
    city: str = Field(min_length=2, max_length=60)
    budget: int = Field(default=500, ge=0, le=100000)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return sorted({v.strip().lower() for v in values if v.strip()})

    @field_validator("city")
    @classmethod
    def normalize_city(cls, value: str) -> str:
        return value.strip().title()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EvalTokenResponse(BaseModel):
    token: str


class DemoWalletTopUp(BaseModel):
    """Fictional INR credits only; never accept real payment information."""
    model_config = ConfigDict(extra="forbid")
    amount: int = Field(strict=True, ge=1, le=100000)
