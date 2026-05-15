from datetime import datetime

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    message: str = Field(min_length=2)
    phone: str = "+910000000000"
    name: str | None = None


class DealResult(BaseModel):
    property_type: str | None
    location: str | None
    area_sqft: float | None
    price_lakh: float | None
    expected_rent: float | None
    price_per_sqft: float | None
    rental_yield: float | None
    estimated_emi: float | None
    deal_score: int
    verdict: str
    negotiation_tip: str
    red_flags: list[str]
    next_questions: list[str]


class LeadOut(BaseModel):
    id: int
    name: str | None
    phone: str
    intent: str | None
    preferred_location: str | None
    budget_text: str | None
    property_type: str | None
    timeline: str | None
    stage: str
    qualification_score: int
    min_budget_lakh: float | None
    max_budget_lakh: float | None
    lead_score: str
    status: str
    follow_up_count: int
    next_follow_up_at: datetime | None
    updated_at: datetime

    model_config = {"from_attributes": True}


class PropertyOut(BaseModel):
    id: int
    lead_id: int | None
    property_type: str | None
    location: str | None
    area_sqft: float | None
    price_lakh: float | None
    expected_rent: float | None
    price_per_sqft: float | None
    rental_yield: float | None
    estimated_emi: float | None
    deal_score: int
    verdict: str
    negotiation_tip: str
    red_flags: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationMessageOut(BaseModel):
    id: int
    lead_id: int
    role: str
    body: str
    channel: str
    message_sid: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
