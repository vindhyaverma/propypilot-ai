from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from config import get_settings
from models import ConversationMessage, Lead


settings = get_settings()


def add_message(
    db: Session,
    lead: Lead,
    role: str,
    body: str,
    channel: str = "whatsapp",
    message_sid: str | None = None,
) -> ConversationMessage:
    message = ConversationMessage(
        lead=lead,
        role=role,
        body=body,
        channel=channel,
        message_sid=message_sid,
    )
    db.add(message)
    return message


def recent_context(db: Session, lead: Lead, limit: int = 8) -> str:
    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.lead_id == lead.id)
        .order_by(ConversationMessage.created_at.desc())
        .limit(limit)
        .all()
    )
    return "\n".join(f"{message.role.title()}: {message.body}" for message in reversed(messages))


def schedule_next_follow_up(lead: Lead) -> None:
    lead.next_follow_up_at = datetime.utcnow() + timedelta(minutes=settings.follow_up_delay_minutes)


def update_stage(lead: Lead) -> None:
    if lead.qualification_score >= 85:
        lead.stage = "ready_for_handoff"
    elif lead.qualification_score >= 65:
        lead.stage = "qualified"
    elif lead.intent:
        lead.stage = "qualifying"
    else:
        lead.stage = "new"
