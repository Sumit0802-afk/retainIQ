from datetime import date
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import CamelModel, SegmentId

CampaignStatus = Literal["draft", "scheduled", "active", "paused", "completed"]
CampaignChannel = Literal["Email", "In-app", "WhatsApp", "Account manager call"]
OfferType = Literal["Discount", "Plan upgrade trial", "Onboarding session", "No offer"]


class WeeklyResult(CamelModel):
    label: str
    contacted: int
    accepted: int


class CampaignResults(CamelModel):
    contacted: int
    opened: int
    accepted: int
    retained: int
    treated_retention: float
    holdout_retention: float
    revenue_retained: float
    spend: float
    weekly: list[WeeklyResult]


class CampaignInput(CamelModel):
    """The same limits as the campaign form and the database."""

    name: str = Field(min_length=3, max_length=80)
    segment: SegmentId
    channel: CampaignChannel
    offer: OfferType
    discount_percent: int = Field(ge=0, le=50)
    message: str = Field(min_length=20, max_length=600)
    status: CampaignStatus = "draft"
    start_date: date
    end_date: date
    holdout_percent: int = Field(ge=0, le=30)

    @model_validator(mode="after")
    def check_rules(self):
        self.name = self.name.strip()
        self.message = self.message.strip()
        if self.end_date <= self.start_date:
            raise ValueError("The end date must be after the start date.")
        if self.offer == "Discount" and not 5 <= self.discount_percent <= 50:
            raise ValueError("A discount must be from 5 to 50 percent.")
        if self.offer != "Discount" and self.discount_percent != 0:
            raise ValueError("Only a Discount offer can have a discount percent.")
        return self


class CampaignStatusUpdate(CamelModel):
    status: CampaignStatus


class CampaignOut(CamelModel):
    id: str
    name: str
    segment: SegmentId
    channel: CampaignChannel
    offer: OfferType
    discount_percent: int
    message: str
    status: CampaignStatus
    start_date: str
    end_date: str
    audience: int
    holdout_percent: int
    owner: str
    results: CampaignResults | None


class OfferInput(CamelModel):
    customer_id: str = Field(min_length=1, max_length=64)
    offer: str = Field(min_length=1, max_length=120)
    message: str = Field(max_length=600)
