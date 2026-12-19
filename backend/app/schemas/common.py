from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

Plan = Literal["Premium", "Business", "Free"]
BillingCycle = Literal["Monthly", "Annual"]
CustomerStatus = Literal["active", "past_due", "cancelled"]
RiskBand = Literal["low", "medium", "high", "critical"]
DateRange = Literal["7d", "30d", "90d", "12m"]
MetricFormat = Literal["number", "percent", "currency", "decimal"]
SegmentId = Literal["premium", "business", "free", "high-value", "at-risk", "power-users", "steady", "drifting", "dormant"]


class CamelModel(BaseModel):
    """Sends and accepts camelCase keys, as frontend/src/types/index.ts expects."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
