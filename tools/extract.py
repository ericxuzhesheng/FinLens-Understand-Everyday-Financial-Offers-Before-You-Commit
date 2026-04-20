import re
from typing import Any, Dict, List, Optional


_CURRENCY_PATTERN = re.compile(r"\$\s?\d+(?:,\d{3})*(?:\.\d{1,2})?")
_PERCENT_PATTERN = re.compile(r"\d+(?:\.\d+)?%")
_DURATION_PATTERN = re.compile(
    r"(?P<value>\d+)\s+(?P<unit>months?|month|years?|year|weeks?|week|days?|day)",
    re.IGNORECASE,
)


def _parse_currency(raw: str) -> Optional[float]:
    cleaned = raw.replace("$", "").replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _window(text: str, start: int, end: int, radius: int = 28) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    return text[left:right].replace("\n", " ").strip()


def _classify_percentage_context(context: str) -> str:
    lower = context.lower()
    if "apr" in lower:
        if "intro" in lower:
            return "intro_apr"
        if "penalty" in lower:
            return "penalty_apr"
        if "variable" in lower:
            return "variable_apr"
        return "apr"
    if "interest" in lower:
        return "interest_rate"
    return "percentage"


def extract_financial_terms(text: str) -> Dict[str, Any]:
    """Extract key financial primitives from raw text.

    Returns a structured dictionary designed for deterministic tools and LLM context.
    """
    source = text or ""
    lowered = source.lower()

    currency_amounts: List[Dict[str, Any]] = []
    percentages: List[Dict[str, Any]] = []
    durations: List[Dict[str, Any]] = []
    fees: List[Dict[str, Any]] = []
    detected_terms: List[str] = []

    for match in _CURRENCY_PATTERN.finditer(source):
        raw = match.group(0).replace(" ", "")
        value = _parse_currency(raw)
        context = _window(source, match.start(), match.end())
        currency_amounts.append(
            {
                "raw": raw,
                "value": value,
                "context": context,
            }
        )

    for match in _PERCENT_PATTERN.finditer(source):
        raw = match.group(0)
        value = float(raw.replace("%", ""))
        context = _window(source, match.start(), match.end())
        label = _classify_percentage_context(context)
        percentages.append(
            {
                "raw": raw,
                "value": value,
                "label": label,
                "context": context,
            }
        )

    for match in _DURATION_PATTERN.finditer(source):
        value = int(match.group("value"))
        unit = match.group("unit").lower()
        raw = match.group(0)
        durations.append(
            {
                "raw": raw,
                "value": value,
                "unit": unit,
            }
        )

    fee_keywords = [
        "fee",
        "activation fee",
        "late fee",
        "origination fee",
        "processing fee",
        "penalty",
        "service charge",
    ]

    for keyword in fee_keywords:
        if keyword in lowered:
            detected_terms.append(keyword)

    for item in currency_amounts:
        context = item["context"].lower()
        if any(term in context for term in ["fee", "penalty", "activation", "origination", "charge"]):
            fees.append(
                {
                    "raw": item["raw"],
                    "amount": item["value"],
                    "context": item["context"],
                }
            )

    return {
        "currency_amounts": currency_amounts,
        "percentages": percentages,
        "durations": durations,
        "fees": fees,
        "detected_terms": sorted(set(detected_terms)),
        "raw_text_length": len(source),
        # Backward-compatible aliases used by older app logic.
        "found_numbers": [item["raw"] for item in currency_amounts],
        "potential_apr": [item["raw"] for item in percentages if "apr" in item.get("label", "")],
        "potential_fees": [f"Detected {entry}" for entry in sorted(set(detected_terms)) if "fee" in entry or "penalty" in entry],
        "durations_legacy": [item["raw"] for item in durations],
    }
