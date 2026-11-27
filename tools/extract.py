import re
from typing import Any, Dict, List, Optional


_DOLLAR_AMOUNT = r"(?:\d{1,3}(?:,\d{3}){1,2}|\d{1,9})(?:\.\d{1,2})?(?!\d|[.,]\d)"
_CURRENCY_PATTERN = re.compile(r"(?<![-−$])\$[ \t]?" + _DOLLAR_AMOUNT)
_PERCENT_PATTERN = re.compile(r"(?<![\d.])\d{1,6}(?:\.\d{1,6})?%")
_DURATION_PATTERN = re.compile(
    r"(?<![\d.,])(?P<value>\d{1,6})[ -]+(?P<unit>months?|years?|weeks?|days?)\b",
    re.IGNORECASE,
)
_MONTHLY_SCHEDULE_PATTERN = re.compile(
    r"(?<![\w$−-])\$[ \t]?(?P<amount>" + _DOLLAR_AMOUNT + r")"
    r"(?:\s*/\s*month|\s+(?:per month|each month|monthly))"
    r"\s+for\s+(?P<months>[1-9]\d{0,3})\s+months?\b"
    r"(?![ \t]+(?:off|(?:in |\()?\s*(?:savings|discounts?|fees?|rebates?|cashback))\b)",
    re.IGNORECASE,
)
_PAYMENT_PREFIX = re.compile(
    r"(?:^[ \t]*|[.!?;][ \t]*|\b(?:pay(?: only)?|payments? (?:of|is)|price is|for only)\s+)\Z",
    re.IGNORECASE | re.MULTILINE,
)
_CHINESE_MONTHLY_SCHEDULE = re.compile(
    r"(?:^|(?<=[。；：\n]))\s*每月(?:支付|还款)?\s*\$\s?(?P<amount>" + _DOLLAR_AMOUNT + r")"
    r"\s*[，,]\s*共\s*(?P<months>[1-9]\d{0,3})\s*个月(?=$|[。；，,\s])"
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


def _classify_percentage_context(before: str, after: str) -> str:
    prefix = re.search(
        r"\b(?:(?P<kind>intro(?:ductory)?|penalty|variable)\s+)?apr"
        r"(?:\s+(?:is|of|will be|up to|variable)){0,3}\s*[:=]?\s*"
        r"(?:\d+(?:\.\d+)?%\s*(?:to|[–-])\s*)?$",
        before,
        re.IGNORECASE,
    )
    suffix = re.match(
        r"\s*(?:(?P<kind>intro(?:ductory)?|penalty|variable)\s+)?apr\b",
        after,
        re.IGNORECASE,
    )
    apr = prefix or suffix
    if apr:
        kind = (apr["kind"] or "").lower()
        if kind.startswith("intro"):
            return "intro_apr"
        if kind == "penalty":
            return "penalty_apr"
        if kind == "variable":
            return "variable_apr"
        return "apr"
    if re.search(r"\binterest(?: rate)?\s*[:=]?\s*$", before, re.IGNORECASE) or re.match(
        r"\s*interest\b", after, re.IGNORECASE
    ):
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
        raw = match.group(0)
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
        label = _classify_percentage_context(
            source[max(0, match.start() - 64):match.start()],
            source[match.end():match.end() + 24],
        )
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
        "monthly_schedules": [
            {
                "amount": match["amount"].replace(",", ""),
                "months": int(match["months"]),
                "evidence": match[0],
                "is_payment": bool(_PAYMENT_PREFIX.search(source, max(0, match.start() - 80), match.start())),
            }
            for match in _MONTHLY_SCHEDULE_PATTERN.finditer(source)
        ] + [
            {
                "amount": match["amount"].replace(",", ""),
                "months": int(match["months"]),
                "evidence": match[0].strip(),
                "is_payment": True,
            }
            for match in _CHINESE_MONTHLY_SCHEDULE.finditer(source)
        ],
        "detected_terms": sorted(set(detected_terms)),
        "raw_text_length": len(source),
        # Backward-compatible aliases used by older app logic.
        "found_numbers": [item["raw"] for item in currency_amounts],
        "potential_apr": [item["raw"] for item in percentages if "apr" in item.get("label", "")],
        "potential_fees": [f"Detected {entry}" for entry in sorted(set(detected_terms)) if "fee" in entry or "penalty" in entry],
        "durations_legacy": [item["raw"] for item in durations],
    }
