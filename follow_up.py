from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from config import get_settings
from conversation import add_message, schedule_next_follow_up
from database import SessionLocal
from models import Lead


settings = get_settings()
scheduler = BackgroundScheduler()


def send_follow_up(phone: str, message: str) -> bool:
    if not (settings.twilio_account_sid and settings.twilio_auth_token):
        return False
    try:
        from twilio.rest import Client

        client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
        client.messages.create(from_=settings.twilio_phone_number, to=phone, body=message)
        return True
    except Exception:
        return False


def check_inactive_sessions() -> None:
    db: Session = SessionLocal()
    try:
        now = datetime.utcnow()
        fallback_threshold = now - timedelta(minutes=settings.follow_up_delay_minutes)
        leads = (
            db.query(Lead)
            .filter(Lead.status == "active")
            .filter(Lead.follow_up_count < settings.max_follow_ups)
            .all()
        )
        for lead in leads:
            due = lead.next_follow_up_at and lead.next_follow_up_at <= now
            legacy_due = not lead.next_follow_up_at and lead.last_message_at < fallback_threshold
            if not (due or legacy_due):
                continue

            if lead.follow_up_count == 0:
                body = "Still interested in this property? Send the carpet area, possession status, or maintenance cost and I will complete the deal score."
            else:
                body = "I will close this for now. Reply anytime with a listing, brochure, budget, or location and Propy Pilot will reopen the analysis."
            send_follow_up(lead.phone, body)
            add_message(db, lead, "assistant", body, channel="follow_up")
            lead.last_ai_reply = body
            lead.follow_up_count += 1
            if lead.follow_up_count >= settings.max_follow_ups:
                lead.status = "closed"
                lead.next_follow_up_at = None
            else:
                schedule_next_follow_up(lead)
            lead.updated_at = datetime.utcnow()
        db.commit()
    finally:
        db.close()


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(check_inactive_sessions, "interval", seconds=60, id="follow-up-check", replace_existing=True)
        scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown()
