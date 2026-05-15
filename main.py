import csv
import io
from datetime import datetime

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from agent import extract_lead_fields, generate_reply
from config import get_settings
from conversation import add_message, recent_context, schedule_next_follow_up, update_stage
from database import get_db, init_db
from follow_up import start_scheduler, stop_scheduler
from models import ConversationMessage, Lead, PropertyAnalysis, WebhookLog
from schemas import AnalyzeRequest, ConversationMessageOut, LeadOut, PropertyOut
from whatsapp import twiml


settings = get_settings()
app = FastAPI(title="Propy Pilot", version="0.1.0")
app.mount("/dashboard-assets", StaticFiles(directory="dashboard"), name="dashboard-assets")


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if x_api_key != settings.api_auth_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def upsert_lead(db: Session, phone: str, name: str | None, message: str) -> Lead:
    lead = db.query(Lead).filter(Lead.phone == phone).first()
    fields = extract_lead_fields(message)
    now = datetime.utcnow()
    if not lead:
        lead = Lead(phone=phone, name=name)
        db.add(lead)
    if name:
        lead.name = name
    lead.intent = fields["intent"] or lead.intent
    lead.preferred_location = fields["preferred_location"] or lead.preferred_location
    lead.budget_text = fields["budget_text"] or lead.budget_text
    lead.property_type = fields["property_type"] or lead.property_type
    lead.timeline = fields["timeline"] or lead.timeline
    lead.min_budget_lakh = fields["min_budget_lakh"] or lead.min_budget_lakh
    lead.max_budget_lakh = fields["max_budget_lakh"] or lead.max_budget_lakh
    lead.qualification_score = max(lead.qualification_score or 0, int(fields["qualification_score"]))
    if lead.qualification_score >= 80:
        lead.lead_score = "High"
    elif lead.qualification_score >= 55:
        lead.lead_score = "Medium"
    else:
        lead.lead_score = "Low"
    lead.last_message_at = now
    lead.updated_at = now
    lead.status = "active"
    lead.follow_up_count = 0
    schedule_next_follow_up(lead)
    update_stage(lead)
    return lead


def save_property_analysis(db: Session, lead: Lead | None, message: str, result) -> PropertyAnalysis:
    analysis = PropertyAnalysis(
        lead=lead,
        raw_message=message,
        property_type=result.property_type,
        location=result.location,
        area_sqft=result.area_sqft,
        price_lakh=result.price_lakh,
        expected_rent=result.expected_rent,
        price_per_sqft=result.price_per_sqft,
        rental_yield=result.rental_yield,
        estimated_emi=result.estimated_emi,
        deal_score=result.deal_score,
        verdict=result.verdict,
        negotiation_tip=result.negotiation_tip,
        red_flags="; ".join(result.red_flags),
    )
    db.add(analysis)
    return analysis


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    start_scheduler()


@app.on_event("shutdown")
def on_shutdown() -> None:
    stop_scheduler()


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "app": settings.app_name}


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    with open("dashboard/index.html", "r", encoding="utf-8") as file:
        return file.read()


@app.post("/api/v1/analyze", dependencies=[Depends(require_api_key)])
def analyze(payload: AnalyzeRequest, db: Session = Depends(get_db)):
    lead = upsert_lead(db, payload.phone, payload.name, payload.message)
    add_message(db, lead, "user", payload.message, channel="dashboard")
    db.flush()
    context = recent_context(db, lead)
    result, reply = generate_reply(payload.message, context=context)
    save_property_analysis(db, lead, payload.message, result)
    lead.last_ai_reply = reply
    add_message(db, lead, "assistant", reply, channel="dashboard")
    db.commit()
    return {"reply": reply, "analysis": result}


@app.post("/api/v1/whatsapp")
async def whatsapp_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    form = await request.form()
    from_number = str(form.get("From") or form.get("WaId") or "")
    body = str(form.get("Body") or "")
    message_sid = str(form.get("MessageSid") or form.get("SmsMessageSid") or form.get("SmsSid") or "")
    profile_name = str(form.get("ProfileName") or "") or None

    if not from_number or not body:
        return Response(
            content=twiml("Propy Pilot received your WhatsApp ping, but the message payload was incomplete. Please try again."),
            media_type="application/xml",
        )
    if not message_sid:
        message_sid = f"{from_number}:{datetime.utcnow().isoformat()}"

    existing = db.query(WebhookLog).filter(WebhookLog.message_sid == message_sid).first()
    if existing:
        return Response(content=twiml("Already received. Propy Pilot is on it."), media_type="application/xml")

    db.add(WebhookLog(message_sid=message_sid, from_number=from_number, body=body))
    lead = upsert_lead(db, from_number, profile_name, body)
    add_message(db, lead, "user", body, message_sid=message_sid)
    db.flush()
    context = recent_context(db, lead)
    result, reply = generate_reply(body, context=context)
    save_property_analysis(db, lead, body, result)
    lead.last_ai_reply = reply
    add_message(db, lead, "assistant", reply)
    db.commit()
    return Response(content=twiml(reply), media_type="application/xml")


@app.get("/api/v1/leads", response_model=list[LeadOut], dependencies=[Depends(require_api_key)])
def list_leads(intent: str | None = None, score: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Lead).order_by(Lead.updated_at.desc())
    if intent:
        query = query.filter(Lead.intent == intent)
    if score:
        query = query.filter(Lead.lead_score == score)
    return query.all()


@app.get("/api/v1/properties", response_model=list[PropertyOut], dependencies=[Depends(require_api_key)])
def list_properties(db: Session = Depends(get_db)):
    return db.query(PropertyAnalysis).order_by(PropertyAnalysis.created_at.desc()).all()


@app.get("/api/v1/leads/{lead_id}/messages", response_model=list[ConversationMessageOut], dependencies=[Depends(require_api_key)])
def list_messages(lead_id: int, db: Session = Depends(get_db)):
    return (
        db.query(ConversationMessage)
        .filter(ConversationMessage.lead_id == lead_id)
        .order_by(ConversationMessage.created_at.asc())
        .all()
    )


@app.get("/api/v1/analytics", dependencies=[Depends(require_api_key)])
def analytics(db: Session = Depends(get_db)):
    leads = db.query(Lead).count()
    properties = db.query(PropertyAnalysis).count()
    hot = db.query(Lead).filter(Lead.lead_score == "High").count()
    handoff = db.query(Lead).filter(Lead.stage == "ready_for_handoff").count()
    active = db.query(Lead).filter(Lead.status == "active").count()
    avg_score = db.query(PropertyAnalysis).all()
    score = round(sum(item.deal_score for item in avg_score) / len(avg_score), 1) if avg_score else 0
    return {
        "leads": leads,
        "properties_analyzed": properties,
        "high_intent_leads": hot,
        "ready_for_handoff": handoff,
        "active_sessions": active,
        "average_deal_score": score,
        "follow_up_delay_minutes": settings.follow_up_delay_minutes,
    }


@app.get("/api/v1/leads/export", dependencies=[Depends(require_api_key)])
def export_leads(db: Session = Depends(get_db)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["name", "phone", "intent", "location", "budget", "property_type", "timeline", "qualification_score", "score", "stage", "status", "next_follow_up_at", "updated_at"])
    for lead in db.query(Lead).order_by(Lead.updated_at.desc()).all():
        writer.writerow([
            lead.name,
            lead.phone,
            lead.intent,
            lead.preferred_location,
            lead.budget_text,
            lead.property_type,
            lead.timeline,
            lead.qualification_score,
            lead.lead_score,
            lead.stage,
            lead.status,
            lead.next_follow_up_at,
            lead.updated_at,
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=propy-pilot-leads.csv"},
    )
