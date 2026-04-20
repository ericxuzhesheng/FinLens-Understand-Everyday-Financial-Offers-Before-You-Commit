from typing import Any, Dict, List, Optional


def _pick_month_duration(durations: List[Dict[str, Any]]) -> Optional[int]:
    for item in durations:
        unit = item.get("unit", "").lower()
        value = item.get("value")
        if isinstance(value, int) and "month" in unit:
            return value
    return None


def _pick_likely_monthly_payment(currency_amounts: List[Dict[str, Any]], durations: List[Dict[str, Any]]) -> Optional[float]:
    if not currency_amounts:
        return None

    # Prefer amounts mentioned near month-related context.
    for amount in currency_amounts:
        context = (amount.get("context") or "").lower()
        value = amount.get("value")
        if not isinstance(value, (int, float)):
            continue

        if "month" in context or "/month" in context or "monthly" in context:
            return float(value)

    # Fallback: smallest positive amount is often the installment amount.
    numeric_values = [item.get("value") for item in currency_amounts if isinstance(item.get("value"), (int, float)) and item.get("value") > 0]
    return float(min(numeric_values)) if numeric_values else None


def _sum_known_fees(fees: List[Dict[str, Any]]) -> float:
    return float(sum(item.get("amount", 0.0) for item in fees if isinstance(item.get("amount"), (int, float))))


def estimate_total_cost(extracted_terms: Dict[str, Any]) -> Dict[str, Any]:
    """Estimate likely total cost using deterministic signals.

    Output is intentionally structured for UI and LLM prompting.
    """
    currency_amounts = extracted_terms.get("currency_amounts", [])
    durations = extracted_terms.get("durations", [])
    fees = extracted_terms.get("fees", [])

    estimate: Dict[str, Any] = {
        "status": "failed",
        "estimated_total": None,
        "monthly_payment": None,
        "duration_months": None,
        "known_fees_total": 0.0,
        "assumptions": [],
        "limitations": [],
        "description": "Could not compute a deterministic total from available text.",
    }

    duration_months = _pick_month_duration(durations)
    monthly_payment = _pick_likely_monthly_payment(currency_amounts, durations)
    known_fees_total = _sum_known_fees(fees)

    estimate["duration_months"] = duration_months
    estimate["monthly_payment"] = monthly_payment
    estimate["known_fees_total"] = known_fees_total

    if duration_months and monthly_payment is not None:
        installment_total = duration_months * monthly_payment
        total = installment_total + known_fees_total

        estimate["status"] = "success"
        estimate["estimated_total"] = round(total, 2)
        estimate["description"] = (
            f"Estimated as {duration_months} monthly payments of ${monthly_payment:,.2f}"
            + (f" plus known fees ${known_fees_total:,.2f}." if known_fees_total else ".")
        )
        estimate["assumptions"] = [
            "Treats identified monthly amount as constant for the full term.",
            "Adds only fees explicitly detected in text.",
        ]
        estimate["limitations"] = [
            "Does not include taxes unless explicitly captured as a fee.",
            "Does not model changing APR impact over time.",
            "May misclassify amounts when offers contain multiple products.",
        ]
        return estimate

    estimate["limitations"] = [
        "Needs both a recognizable monthly payment and month-based duration.",
        "Offer may use non-monthly schedule (e.g., bi-weekly) requiring custom math.",
    ]
    return estimate
