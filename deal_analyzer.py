import re
from dataclasses import dataclass

from schemas import DealResult


LOCATION_BASELINES = {
    "andheri": 28000,
    "bandra": 45000,
    "boring road": 8500,
    "wakad": 10500,
    "hinjewadi": 9800,
    "baner": 13500,
    "balewadi": 12800,
    "kharadi": 11800,
    "viman nagar": 13200,
    "hadapsar": 9300,
    "magarpatta": 12200,
    "mumbai": 30000,
    "navi mumbai": 15500,
    "patna": 7800,
    "pune": 10500,
    "thane": 17500,
}


@dataclass
class ExtractedProperty:
    property_type: str | None = None
    location: str | None = None
    area_sqft: float | None = None
    price_lakh: float | None = None
    expected_rent: float | None = None


def extract_property_details(message: str) -> ExtractedProperty:
    text = message.lower()
    details = ExtractedProperty()

    bhk = re.search(r"\b([1-6])\s*bhk\b", text)
    if bhk:
        details.property_type = f"{bhk.group(1)}BHK"
    elif "plot" in text:
        details.property_type = "Plot"
    elif "villa" in text:
        details.property_type = "Villa"

    for location in sorted(LOCATION_BASELINES, key=len, reverse=True):
        if location in text:
            details.location = location.title()
            break

    area = re.search(r"(\d{3,5})\s*(?:sq\.?\s*ft|sqft|square feet|sft)", text)
    if area:
        details.area_sqft = float(area.group(1))

    price = re.search(r"(\d+(?:\.\d+)?)\s*(cr|crore|crores|l|lac|lakh|lakhs)\b", text)
    if price:
        prefix = text[max(0, price.start() - 16) : price.start()]
        is_budget_phrase = any(word in prefix for word in ["under", "below", "max", "maximum", "upto", "up to", "budget"])
        if not is_budget_phrase:
            amount = float(price.group(1))
            unit = price.group(2)
            details.price_lakh = amount * 100 if unit.startswith(("cr", "crore")) else amount

    rent = re.search(r"(?:rent|rental|lease|expected rent)[^\d]*(\d+(?:,\d+)?)(?:\s*k)?", text)
    if rent:
        rent_text = rent.group(1).replace(",", "")
        rent_value = float(rent_text)
        details.expected_rent = rent_value * 1000 if rent_value < 500 else rent_value

    return details


def calculate_emi(principal_lakh: float, annual_rate: float = 8.6, years: int = 20) -> float:
    principal = principal_lakh * 100000
    monthly_rate = annual_rate / 12 / 100
    months = years * 12
    emi = principal * monthly_rate * ((1 + monthly_rate) ** months) / (((1 + monthly_rate) ** months) - 1)
    return round(emi, 0)


def analyze_deal(message: str) -> DealResult:
    details = extract_property_details(message)
    price_per_sqft = None
    rental_yield = None
    estimated_emi = None
    red_flags: list[str] = []
    score = 55

    if details.price_lakh and details.area_sqft:
        price_per_sqft = round((details.price_lakh * 100000) / details.area_sqft, 0)
        baseline = LOCATION_BASELINES.get((details.location or "pune").lower(), LOCATION_BASELINES["pune"])
        variance = (price_per_sqft - baseline) / baseline
        if variance <= -0.08:
            score += 18
        elif variance <= 0.05:
            score += 10
        elif variance <= 0.15:
            score += 2
            red_flags.append("Price is slightly above the local benchmark.")
        else:
            score -= 12
            red_flags.append("Price looks meaningfully higher than the local benchmark.")

    if details.expected_rent and details.price_lakh:
        rental_yield = round((details.expected_rent * 12) / (details.price_lakh * 100000) * 100, 2)
        if rental_yield >= 4:
            score += 12
        elif rental_yield >= 3:
            score += 5
        else:
            score -= 6
            red_flags.append("Rental yield is weak for a pure investment case.")

    if details.price_lakh:
        estimated_emi = calculate_emi(details.price_lakh * 0.8)

    missing = []
    if not details.location:
        missing.append("location")
    if not details.area_sqft:
        missing.append("area")
    if not details.price_lakh:
        missing.append("price")
    if missing:
        score -= len(missing) * 5
        red_flags.append(f"Missing key data: {', '.join(missing)}.")

    score = max(20, min(95, score))

    if score >= 80:
        verdict = "Strong deal. Worth shortlisting, especially if documents and site visit checks are clean."
    elif score >= 65:
        verdict = "Decent deal. It can work, but negotiate and verify the assumptions before committing."
    else:
        verdict = "Proceed carefully. The deal needs more validation before it deserves serious consideration."

    negotiation_tip = "Ask for the all-inclusive cost sheet, parking details, maintenance estimate, carpet area proof, and recent comparable transactions. Start negotiation 5-8% below the quoted price."

    next_questions = [
        "Is the quoted area carpet area or saleable area?",
        "What is the possession status and monthly maintenance?",
        "Is parking included in the quoted price?",
    ]

    return DealResult(
        property_type=details.property_type,
        location=details.location,
        area_sqft=details.area_sqft,
        price_lakh=details.price_lakh,
        expected_rent=details.expected_rent,
        price_per_sqft=price_per_sqft,
        rental_yield=rental_yield,
        estimated_emi=estimated_emi,
        deal_score=score,
        verdict=verdict,
        negotiation_tip=negotiation_tip,
        red_flags=red_flags,
        next_questions=next_questions,
    )
