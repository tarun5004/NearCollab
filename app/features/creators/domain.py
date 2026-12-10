from datetime import date
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator

from app.localities import DEFAULT_LOCALITY, LOCALITIES

Format = Literal["either", "create", "post"]
RADIUS_OPTIONS = (10, 25, 50)
BUDGET_OPTIONS = (1000, 2000, 3000, 5000, 10000, 25000)
PAGE_SIZE = 12


def public_https_url(value: str) -> str:
    url = urlsplit(value)
    if (
        len(value) > 1024 or any(char.isspace() for char in value)
        or url.scheme != "https" or not url.hostname or url.username or url.password
    ):
        raise ValueError("Use a public HTTPS link.")
    return value


class Profile(BaseModel):
    display_name: str = Field(min_length=2, max_length=80)
    locality: str
    avatar_url: str | None = None
    travel_km: int = Field(ge=1, le=50)
    niches: str = Field(min_length=2, max_length=200)
    languages: str = Field(min_length=2, max_length=100)
    video_rate: int = Field(ge=1, le=1_000_000)
    post_rate: int | None = Field(default=None, ge=1, le=1_000_000)
    available_from: date
    available_until: date
    portfolio: list[str] = Field(max_length=5)
    published: bool = False

    @field_validator("display_name", "niches", "languages", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("locality")
    @classmethod
    def supported_locality(cls, value: str) -> str:
        if value not in LOCALITIES:
            raise ValueError("Choose a supported locality.")
        return value

    @field_validator("avatar_url")
    @classmethod
    def valid_avatar(cls, value: str | None) -> str | None:
        return public_https_url(value) if value else None

    @field_validator("portfolio")
    @classmethod
    def valid_portfolio(cls, values: list[str]) -> list[str]:
        unique = []
        for value in values:
            public_https_url(value)
            if value not in unique:
                unique.append(value)
        return unique

    @model_validator(mode="after")
    def validate_profile(self):
        if self.available_until < self.available_from:
            raise ValueError("Availability end must be on or after the start.")
        if self.post_rate is not None and self.post_rate < self.video_rate:
            raise ValueError("Create + post must cost at least as much as Create only.")
        return self


class Search(BaseModel):
    locality: str = DEFAULT_LOCALITY
    q: str = Field(default="", max_length=100)
    radius: int = Field(default=10, ge=1, le=50)
    budget: int | None = Field(default=None, ge=1, le=1_000_000)
    format: Format = "either"
    shoot_date: date | None = None

    after: str = Field(default="", max_length=100, exclude=True)

    @field_validator("budget", "shoot_date", mode="before")
    @classmethod
    def empty_filter(cls, value):
        return None if value == "" else value
