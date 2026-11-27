from decimal import Decimal
from typing import Any, Dict


def estimate_total_cost(extracted_terms: Dict[str, Any]) -> Dict[str, Any]:
    """Compute an advertised payment subtotal when one schedule is stated."""
    schedules = extracted_terms.get("monthly_schedules", [])
    terms = {(Decimal(item["amount"]), item["months"]) for item in schedules}
    payment_schedule = next((item for item in schedules if item["is_payment"]), None)
    if payment_schedule is None or len(terms) != 1:
        explanation = (
            "Multiple monthly payment schedules are stated. Ask which applies."
            if len(terms) > 1
            else "A monthly payment and its matching term must be stated together."
        )
        return {
            "status": "failed",
            "estimated_total": None,
            "assumptions": [],
            "limitations": [explanation],
            "description": explanation,
        }

    payment, months = terms.pop()
    return {
        "status": "success",
        "estimated_total": float(payment * months),
        "monthly_payment": float(payment),
        "duration_months": months,
        "assumptions": ["The advertised payment stays fixed for the stated term."],
        "limitations": ["Excludes fees, taxes, down payments, and later rate changes."],
        "description": f"{months} payments × ${payment:,.2f}",
        "evidence": payment_schedule["evidence"],
    }
