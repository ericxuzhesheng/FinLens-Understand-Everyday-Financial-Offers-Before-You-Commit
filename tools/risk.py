import re
from typing import Any, Dict, List


def risk_flag_rules(extracted_terms: Dict[str, Any], original_text: str) -> List[Dict[str, str]]:
    """Run deterministic risk checks and return structured risk objects."""
    flags: List[Dict[str, str]] = []
    seen = set()

    source = original_text or ""
    percentages = extracted_terms.get("percentages", [])

    def add_flag(code: str, severity: str, title: str, detail: str, evidence: str = "") -> None:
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
                "evidence": evidence,
            }
        )

    # Intro APR / deferred rate cliff
    intro_rate = re.search(
        r"\b(?:intro(?:ductory)?|promo(?:tional)?) (?:purchase )?(?:apr|interest rate)"
        r"|\b(?:after (?:the )?(?:promo(?:tional)?|intro(?:ductory)?) period|then variable apr)\b",
        source,
        re.IGNORECASE,
    )
    if intro_rate:
        add_flag(
            code="intro-rate-cliff",
            severity="high",
            title="Low intro rate may jump later",
            detail="The offer appears to include a temporary rate that can increase after a short period.",
            evidence=intro_rate[0],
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
                title=f"High APR stated ({raw})",
                detail="Confirm the stated APR and the full repayment amount with the provider.",
                evidence=raw,
            )

    # Auto-renewal traps
    renewal = re.search(
        r"\b(?:auto[- ]renew\w*|automatically (?:renew\w*|charg\w*)|renews annually|unless cancell?ed)\b",
        source,
        re.IGNORECASE,
    )
    if renewal:
        add_flag(
            code="auto-renewal",
            severity="medium",
            title="Auto-renewal billing risk",
            detail="The text suggests recurring billing unless canceled before a deadline.",
            evidence=renewal[0],
        )

    # Rollover / debt trap language
    rollover = re.search(r"\b(?:roll(?:ed)? over|rollovers?|extend your loan)\b", source, re.IGNORECASE)
    if rollover:
        add_flag(
            code="rollover-risk",
            severity="high",
            title="Loan rollover/debt trap risk",
            detail="Rollovers generally add fees and increase long-term repayment burden.",
            evidence=rollover[0],
        )

    # Hidden charges/fees mention
    fee = re.search(r"\b(?:fees?|penalt(?:y|ies)|service charges?)\b", source, re.IGNORECASE)
    if fee:
        add_flag(
            code="fees-mentioned",
            severity="medium",
            title="Fees or penalties mentioned",
            detail="Check which charges are mandatory, optional, or triggered by a missed payment.",
            evidence=fee[0],
        )

    # Aggressive urgency language
    urgency = re.search(r"\b(?:today only|limited time|act now|pre-approved)\b", source, re.IGNORECASE)
    if urgency:
        add_flag(
            code="urgency-marketing",
            severity="low",
            title="Urgency marketing language",
            detail="Urgency phrasing can pressure quick decisions before careful review.",
            evidence=urgency[0],
        )

    return flags
