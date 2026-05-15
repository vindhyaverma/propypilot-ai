from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    phone: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    intent: Mapped[str | None] = mapped_column(String(30), nullable=True)
    preferred_location: Mapped[str | None] = mapped_column(String(120), nullable=True)
    budget_text: Mapped[str | None] = mapped_column(String(80), nullable=True)
    property_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    timeline: Mapped[str | None] = mapped_column(String(80), nullable=True)
    stage: Mapped[str] = mapped_column(String(40), default="new")
    qualification_score: Mapped[int] = mapped_column(Integer, default=35)
    min_budget_lakh: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_budget_lakh: Mapped[float | None] = mapped_column(Float, nullable=True)
    lead_score: Mapped[str] = mapped_column(String(20), default="Medium")
    follow_up_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(40), default="active")
    last_ai_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_follow_up_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_message_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    properties: Mapped[list["PropertyAnalysis"]] = relationship(back_populates="lead")
    messages: Mapped[list["ConversationMessage"]] = relationship(back_populates="lead")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    body: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(String(30), default="whatsapp")
    message_sid: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    lead: Mapped[Lead] = relationship(back_populates="messages")


class PropertyAnalysis(Base):
    __tablename__ = "property_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id"), nullable=True)
    raw_message: Mapped[str] = mapped_column(Text)
    property_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    location: Mapped[str | None] = mapped_column(String(120), nullable=True)
    area_sqft: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_lakh: Mapped[float | None] = mapped_column(Float, nullable=True)
    expected_rent: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_per_sqft: Mapped[float | None] = mapped_column(Float, nullable=True)
    rental_yield: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_emi: Mapped[float | None] = mapped_column(Float, nullable=True)
    deal_score: Mapped[int] = mapped_column(Integer, default=50)
    verdict: Mapped[str] = mapped_column(Text)
    negotiation_tip: Mapped[str] = mapped_column(Text)
    red_flags: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    lead: Mapped[Lead | None] = relationship(back_populates="properties")


class WebhookLog(Base):
    __tablename__ = "webhook_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    message_sid: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    from_number: Mapped[str] = mapped_column(String(40), index=True)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
