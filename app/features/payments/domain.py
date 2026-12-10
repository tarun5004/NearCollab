from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PaymentError(ValueError):
    pass


class ProviderEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID
    type: Literal["payment.captured", "payment.failed", "payout.processing", "payout.settled", "payout.failed", "refund.processed"]
    order: str = Field(min_length=8, max_length=128)
    reference: str = Field(min_length=8, max_length=128)
    amount: int = Field(strict=True, gt=0)
    currency: Literal["INR"] = "INR"
