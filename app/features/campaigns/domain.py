from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.localities import LOCALITIES

GOALS = ("Store launch", "Product demo", "Food & café", "Reels & short video", "Offers & promotions")
TIMEZONE = ZoneInfo("Asia/Kolkata")
PAYMENT_CONDITION = "After approval and delivery"


class CampaignError(ValueError):
    pass


class CampaignDraft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    business_name: str = Field(min_length=2, max_length=80)
    goal: str
    locality: str
    shoot_date: date
    budget: int = Field(ge=1, le=1_000_000)

    @field_validator("goal")
    @classmethod
    def supported_goal(cls, value: str) -> str:
        if value not in GOALS:
            raise ValueError("Choose a campaign goal.")
        return value

    @field_validator("locality")
    @classmethod
    def supported_locality(cls, value: str) -> str:
        if value not in LOCALITIES:
            raise ValueError("Choose a supported locality.")
        return value

    @field_validator("shoot_date")
    @classmethod
    def future_shoot(cls, value: date) -> date:
        if value < datetime.now(TIMEZONE).date():
            raise ValueError("Choose today or a future date.")
        return value


class InviteTerms(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    posting: Literal["create", "post"]
    deliverables: str = Field(min_length=3, max_length=500)
    payout: int = Field(ge=1, le=1_000_000)
    revisions: int = Field(ge=0, le=5)
    usage_rights: str = Field(min_length=3, max_length=500)
    review_days: int = Field(ge=1, le=14)
