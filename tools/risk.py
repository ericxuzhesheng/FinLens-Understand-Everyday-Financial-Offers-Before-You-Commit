from typing import Any, Dict, List


def risk_flag_rules(extracted_terms: Dict[str, Any], original_text: str) -> List[Dict[str, str]]:
    """Run deterministic risk checks and return structured risk objects."""
    flags: List[Dict[str, str]] = []
    seen = set()

    text_lower = (original_text or "").lower()
    percentages = extracted_terms.get("percentages", [])

    def add_flag(code: str, severity: str, title: str, detail: str) -> None:
        key = (code, title)
        if key in seen:
            return
        seen.add(key)
        flags.append(
            {
                "code": code,
                "severity": severity,
                "title": title,
                "detail": detail,
            }
        )

    # Intro APR / deferred rate cliff
    if any(term in text_lower for term in ["intro apr", "introductory", "after that", "then"]):
        add_flag(
            code="intro-rate-cliff",
            severity="high",
            title="Low intro rate may jump later",
            detail="The offer appears to include a temporary rate that can increase after a short period.",
        )

    # Very high APR
    for apr_item in percentages:
        label = apr_item.get("label", "")
        value = apr_item.get("value")
        raw = apr_item.get("raw", "")

        if not isinstance(value, (int, float)):
            continue

        if "apr" in label and value >= 36:
            add_flag(
                code="high-apr",
                severity="critical" if value >= 100 else "high",
                title=f"Extremely high APR detected ({raw})",
                detail="APR levels above 36% are commonly associated with expensive or predatory lending.",
            )

    # Auto-renewal traps
    if any(term in text_lower for term in ["auto-renew", "automatically charged", "free trial", "renews annually"]):
        add_flag(
            code="auto-renewal",
            severity="medium",
            title="Auto-renewal billing risk",
            detail="The text suggests recurring billing unless canceled before a deadline.",
        )

    # Rollover / debt trap language
    if any(term in text_lower for term in ["roll over", "rollover", "extend your loan"]):
        add_flag(
            code="rollover-risk",
            severity="high",
            title="Loan rollover/debt trap risk",
            detail="Rollovers generally add fees and increase long-term repayment burden.",
        )

    # Hidden charges/fees mention
    if any(term in text_lower for term in ["fee", "penalty", "service charge", "activation fee", "late fee"]):
        add_flag(
            code="fees-mentioned",
            severity="medium",
            title="Additional fees or penalties mentioned",
            detail="The offer includes extra charges beyond the headline price.",
        )

    # Aggressive urgency language
    if any(term in text_lower for term in ["today only", "limited time", "act now", "pre-approved"]):
        add_flag(
            code="urgency-marketing",
            severity="low",
            title="Urgency marketing language",
            detail="Urgency phrasing can pressure quick decisions before careful review.",
        )

    return flags
