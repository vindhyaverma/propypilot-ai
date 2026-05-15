# Propy Pilot

**WhatsApp-native AI real estate lead and deal intelligence agent.**

Propy Pilot qualifies real estate leads, maintains contextual conversations, extracts structured CRM data, scores property deals, estimates rental yield and EMI, and automates follow-ups so most real-world customer interactions can be handled without human intervention.

Built with **FastAPI**, **Groq/Gemini**, **Twilio WhatsApp**, **SQLite**, **APScheduler**, and a lightweight CRM dashboard.

## Why It Is Different

Most real estate chatbots only ask, "What are you looking for?"

Propy Pilot goes further:

> "Is this lead qualified, is this property a good deal, what is the next best question, and when should we follow up?"

## What It Does

A user messages your WhatsApp number with a property requirement or listing details. Propy Pilot:

- Understands buyer intent: buy, rent, invest, or sell
- Maintains conversation memory across turns
- Extracts structured lead and property data into CRM fields
- Calculates price per sqft, rental yield, EMI, and affordability signals
- Generates a deal score out of 100 with red flags and negotiation guidance
- Scores lead readiness and moves the lead through a pipeline
- Saves leads and analyzed properties into SQLite
- Records all inbound, outbound, and automated follow-up messages
- Serves a lightweight CRM dashboard
- Supports Twilio WhatsApp webhook integration
- Uses Gemini when configured, with a deterministic local fallback

## Example WhatsApp Flow

User:

```text
Hey, I want to invest in a 3BHK in Mumbai under 1Cr.
```

Propy Pilot:

```text
Got it. You are looking to invest in a 3BHK in Mumbai with budget up to Rs 1,00,00,000.

Smart note: A 3BHK under Rs 1,00,00,000 in core Mumbai is usually tight. Better-fit zones may be Thane, Navi Mumbai, Mira Road, Kalyan, Dombivli, or outer suburban pockets.

To qualify this accurately, send me:
1. Preferred micro-location
2. Carpet area needed
3. Expected rent if this is for investment
4. Timeline to buy
```

User:

```text
I found a 3BHK in Thane, 1100 sqft, 1.05Cr, expected rent 42k. Is it good?
```

Propy Pilot calculates price per sqft, EMI, rental yield, deal score, watch-outs, and the next CRM question.

## Production Behaviors

- Duplicate WhatsApp webhook protection using `MessageSid`
- Context-aware replies using recent conversation turns
- Progressive CRM enrichment: intent, location, budget, property type, timeline, lead score, and stage
- Follow-up scheduler with `next_follow_up_at`, maximum follow-up count, and automatic close
- CSV export for CRM handoff
- Local deterministic fallback when AI keys are missing or unavailable
- SQLite schema migration for iterative local development

## Architecture

```text
WhatsApp User
    |
    v
Twilio WhatsApp Sandbox
    |
    v
POST /api/v1/whatsapp
    |
    +-- Duplicate MessageSid check
    +-- Conversation memory update
    +-- Lead CRM enrichment
    +-- Deal intelligence engine
    +-- Groq/Gemini response enhancement
    |
    v
TwiML WhatsApp reply

APScheduler
    |
    +-- Finds inactive leads
    +-- Sends follow-up message
    +-- Closes after max follow-ups
```

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Open:

- Health: http://localhost:8000/health
- Dashboard: http://localhost:8000/dashboard
- Analytics: http://localhost:8000/api/v1/analytics

## Environment

```env
API_AUTH_KEY=change-me
GEMINI_API_KEY=
GROQ_API_KEY=
GROQ_MODEL=llama-3.3-70b-versatile
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=whatsapp:+14155238886
DATABASE_URL=sqlite:///./propy_pilot.db
```

Never commit your real `.env` file. Use `.env.example` as the template.

## API

Protected endpoints require:

```http
X-API-Key: change-me
```

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api/v1/analyze` | Analyze a property from JSON |
| POST | `/api/v1/whatsapp` | Twilio WhatsApp webhook |
| GET | `/api/v1/leads` | List leads |
| GET | `/api/v1/leads/{lead_id}/messages` | List a lead's conversation history |
| GET | `/api/v1/properties` | List analyzed properties |
| GET | `/api/v1/analytics` | CRM analytics |
| GET | `/api/v1/leads/export` | Export leads as CSV |
| GET | `/dashboard` | CRM dashboard |

## Twilio WhatsApp Setup

1. Start the app locally:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000
```

2. Expose it with a tunnel:

```bash
npx localtunnel --port 8000
```

3. In Twilio WhatsApp Sandbox settings, set:

```text
When a message comes in:
https://your-public-url/api/v1/whatsapp

Method:
POST
```

4. Join the sandbox from WhatsApp and send a real estate query.

## Example Analyze Request

```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me" \
  -d '{
    "name": "Aarav",
    "phone": "+919999999999",
    "message": "I found a 2BHK in Wakad, 850 sqft, 92L. Rent expected 30k. Is it good?"
  }'
```

## Project Structure

```text
.
├── main.py
├── agent.py
├── conversation.py
├── config.py
├── database.py
├── deal_analyzer.py
├── follow_up.py
├── models.py
├── schemas.py
├── whatsapp.py
├── dashboard/
│   ├── index.html
│   ├── script.js
│   └── styles.css
├── requirements.txt
├── Procfile
└── .env.example
```

## Deployment

This project is Render-ready through the included `Procfile`:

```text
web: uvicorn main:app --host 0.0.0.0 --port $PORT
```

For production, use Postgres instead of SQLite and set all secrets in the hosting dashboard.

## Author

Vindhya Verma

Built as a portfolio-grade AI engineering project for real estate automation.
