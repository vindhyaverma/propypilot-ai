from __future__ import annotations

import json
import re
from textwrap import dedent

import requests

from config import get_settings
from deal_analyzer import analyze_deal, extract_property_details
from schemas import DealResult


settings = get_settings()


def format_rs(amount: float | None) -> str:
    if amount is None:
        return "Not provided"
    rounded = int(round(amount))
    value = str(rounded)
    if len(value) <= 3:
        return f"Rs {value}"
    last_three = value[-3:]
    rest = value[:-3]
    parts = []
    while len(rest) > 2:
        parts.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.insert(0, rest)
    return f"Rs {','.join(parts)},{last_three}"


def lakh_to_rs(amount_lakh: float | None) -> str:
    return format_rs(amount_lakh * 100000) if amount_lakh is not None else "Not provided"


def extract_timeline(message: str) -> str | None:
    text = message.lower()
    if any(word in text for word in ["immediate", "urgent", "asap", "this week"]):
        return "Immediate"
    if any(word in text for word in ["1 month", "one month", "30 days"]):
        return "Within 1 month"
    if any(word in text for word in ["3 month", "three month", "quarter"]):
        return "Within 3 months"
    if any(word in text for word in ["6 month", "six month"]):
        return "Within 6 months"
    if any(word in text for word in ["just exploring", "browsing", "not urgent"]):
        return "Exploring"
    return None


def extract_budget_range(message: str) -> tuple[float | None, float | None]:
    text = message.lower()
    under = re.search(r"(?:under|below|max|maximum|upto|up to)\s*(\d+(?:\.\d+)?)\s*(cr|crore|l|lac|lakh|lakhs)?", text)
    if under:
        amount = float(under.group(1))
        unit = under.group(2) or "lakh"
        return None, amount * 100 if unit.startswith(("cr", "crore")) else amount

    between = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*(cr|crore|l|lac|lakh|lakhs)?", text)
    if between:
        low = float(between.group(1))
        high = float(between.group(2))
        unit = between.group(3) or "lakh"
        multiplier = 100 if unit.startswith(("cr", "crore")) else 1
        return low * multiplier, high * multiplier

    return None, None


def qualification_score(fields: dict[str, object]) -> int:
    score = 20
    for key, points in {
        "intent": 15,
        "preferred_location": 15,
        "budget_text": 15,
        "property_type": 10,
        "timeline": 10,
        "phone": 10,
    }.items():
        if fields.get(key):
            score += points
    if fields.get("intent") in {"buy", "invest"} and fields.get("max_budget_lakh"):
        score += 10
    return max(10, min(100, score))


def infer_intent(message: str, has_price: bool = False, has_expected_rent: bool = False, has_property_type: bool = False) -> str | None:
    text = message.lower()
    if any(word in text for word in ["invest", "investment", "roi", "yield"]):
        return "invest"
    if has_price and has_expected_rent:
        return "invest"
    if has_price and has_property_type:
        return "buy"
    if any(word in text for word in ["rent", "rental", "lease"]):
        return "rent"
    if any(word in text for word in ["buy", "purchase", "2bhk", "3bhk", "flat", "apartment"]):
        return "buy"
    if any(word in text for word in ["sell", "resale"]):
        return "sell"
    return None


def is_requirement_message(message: str) -> bool:
    text = message.lower()
    has_budget_phrase = any(word in text for word in ["under", "below", "budget", "max", "maximum", "upto", "up to"])
    has_listing_signal = any(word in text for word in ["found", "listing", "quoted", "quote", "cost sheet", "seller", "builder asking", "asking"])
    has_area = bool(re.search(r"\d{3,5}\s*(?:sq\.?\s*ft|sqft|square feet|sft)", text))
    has_rent = any(word in text for word in ["expected rent", "rental", "rent is"])
    return has_budget_phrase and not (has_listing_signal or has_area or has_rent)


def format_requirement_reply(message: str) -> str:
    fields = extract_lead_fields(message)
    city = fields.get("preferred_location") or "your preferred location"
    max_budget_lakh = fields.get("max_budget_lakh")
    budget = lakh_to_rs(max_budget_lakh) if max_budget_lakh else "your budget"
    property_type = fields.get("property_type") or "property"
    intent = fields.get("intent") or "buy"

    lines = [
        f"Got it. You are looking to {intent} in a {property_type} in {city} with budget up to {budget}."
        if intent == "invest"
        else f"Got it. You are looking to {intent} a {property_type} in {city} with budget up to {budget}.",
        "",
    ]

    if str(city).lower() == "mumbai" and fields.get("property_type") == "3BHK" and (max_budget_lakh or 0) <= 100:
        lines.append(
            "Smart note: A 3BHK under Rs 1,00,00,000 in core Mumbai is usually tight. Better-fit zones may be Thane, Navi Mumbai, Mira Road, Kalyan, Dombivli, or outer suburban pockets."
        )
    else:
        lines.append("I can shortlist options, but I should not give a deal score until we have one specific property or listing.")

    lines.extend(
        [
            "",
            "To qualify this accurately, send me:",
            "1. Preferred micro-location",
            "2. Carpet area needed",
            "3. Expected rent if this is for investment",
            "4. Timeline to buy",
            "",
            "If you already have a listing, send: price, carpet area, location, and expected rent. Then I will calculate price per sqft, EMI, rental yield, and deal score.",
        ]
    )
    return "\n".join(lines)


def format_whatsapp_reply(result: DealResult) -> str:
    lines = [
        f"Propy Pilot Deal Score: {result.deal_score}/100",
        "",
        result.verdict,
        "",
    ]
    if result.price_per_sqft:
        lines.append(f"Price per sqft: {format_rs(result.price_per_sqft)}")
    if result.price_lakh:
        lines.append(f"Quoted price: {lakh_to_rs(result.price_lakh)}")
    if result.rental_yield:
        lines.append(f"Estimated rental yield: {result.rental_yield:.2f}%")
    if result.expected_rent:
        lines.append(f"Expected rent: {format_rs(result.expected_rent)}/month")
    if result.estimated_emi:
        lines.append(f"Estimated EMI on 80% loan: {format_rs(result.estimated_emi)}/month")
    if result.red_flags:
        lines.extend(["", "Watch-outs:"])
        lines.extend([f"- {flag}" for flag in result.red_flags])
    lines.extend(["", f"Negotiation move: {result.negotiation_tip}", "", "Next, tell me: carpet area or saleable area, possession status, and maintenance charges."])
    return "\n".join(lines)


def maybe_gemini_enhance(message: str, result: DealResult, context: str = "") -> str | None:
    if not settings.gemini_api_key:
        return None

    try:
        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        prompt = dedent(
            f"""
            You are Propy Pilot, a concise WhatsApp real estate deal intelligence agent for India.
            Use the structured analysis below. Do not invent missing numbers.
            Reply in under 150 words with score, verdict, key numbers, watch-outs, and next questions.

            User message:
            {message}

            Recent conversation context:
            {context or "No prior turns."}

            Structured analysis JSON:
            {json.dumps(result.model_dump(), indent=2)}
            """
        )
        response = model.generate_content(prompt)
        return response.text.strip() if response.text else None
    except Exception:
        return None


def maybe_groq_enhance(message: str, result: DealResult, context: str = "") -> str | None:
    if not settings.groq_api_key:
        return None

    prompt = dedent(
        f"""
        You are Propy Pilot, a concise WhatsApp-native real estate lead and deal intelligence agent for India.
        Use only the structured analysis below. Do not invent missing numbers, maintenance, rent, location, area, or fees.
        If a number is null, say "not provided" or ask for it.
        Format every rupee amount using Rs, for example Rs 1,00,00,000.
        Reply in under 150 words with:
        - direct answer
        - deal score
        - key financial numbers
        - watch-outs
        - one next question that improves CRM qualification

        User message:
        {message}

        Recent conversation context:
        {context or "No prior turns."}

        Structured analysis JSON:
        {json.dumps(result.model_dump(), indent=2)}
        """
    )

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.groq_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.groq_model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are Propy Pilot. Be practical, concise, and CRM-aware. Never invent facts. Never mention internal JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.35,
                "max_tokens": 350,
            },
            timeout=12,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def generate_reply(message: str, context: str = "") -> tuple[DealResult, str]:
    if is_requirement_message(message):
        result = analyze_deal(message)
        return result, format_requirement_reply(message)

    analysis_text = f"{context}\nUser: {message}" if context else message
    result = analyze_deal(analysis_text)
    enhanced = maybe_groq_enhance(message, result, context) or maybe_gemini_enhance(message, result, context)
    return result, enhanced or format_whatsapp_reply(result)


def extract_lead_fields(message: str) -> dict[str, object]:
    details = extract_property_details(message)
    min_budget_lakh, max_budget_lakh = extract_budget_range(message)
    if details.price_lakh and not max_budget_lakh:
        max_budget_lakh = details.price_lakh
    intent = infer_intent(
        message,
        has_price=bool(details.price_lakh),
        has_expected_rent=bool(details.expected_rent),
        has_property_type=bool(details.property_type),
    )
    budget_source = details.price_lakh or max_budget_lakh
    budget = lakh_to_rs(budget_source) if budget_source else None
    timeline = extract_timeline(message)
    fields = {
        "intent": intent,
        "preferred_location": details.location,
        "budget_text": budget,
        "property_type": details.property_type,
        "timeline": timeline,
        "min_budget_lakh": min_budget_lakh,
        "max_budget_lakh": max_budget_lakh,
    }
    score = qualification_score({**fields, "phone": True})
    if score >= 80:
        lead_score = "High"
    elif score >= 55:
        lead_score = "Medium"
    else:
        lead_score = "Low"
    return {**fields, "lead_score": lead_score, "qualification_score": score}
