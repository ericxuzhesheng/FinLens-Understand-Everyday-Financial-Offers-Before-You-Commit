import re
from typing import Any, Dict, List

from llm.ollama_client import analyze_with_llm
from tools.costs import estimate_total_cost
from tools.extract import extract_financial_terms
from tools.risk import risk_flag_rules
from utils.glossary import get_relevant_glossary_entries


RULES_ONLY_REASON = {
    "disabled": "",
    "ollama_offline": "FinLens could not reach local Ollama.",
    "model_unavailable": "Ollama has no supported local Gemma model.",
    "timeout": "The local model took too long to respond.",
    "request_failed": "The local model could not finish this request.",
    "json_parse_failed": "The local model did not return a usable report.",
}
SEVERITIES = ("critical", "high", "medium", "low")
REVIEW_NOTE = "For information only. Verify the final terms with the offer provider."


def _decision_brief(source, cost, risks):
    # Preserve punctuation inside prices and rates when selecting a source sentence.
    clauses = re.split(r"(?<=[.!?])\s+|\n+", source)
    top_risk = risks[0] if risks else {}
    evidence = top_risk.get("evidence", "")
    condition = next((line for line in clauses if evidence and evidence in line), evidence)
    question = "What is the full amount payable, including all required charges?"
    basis = "Request the final price and payment schedule in writing."
    label, amount = "Total payable", "To confirm"
    price_detail = "The available terms do not establish the full amount payable."
    price_evidence = ""

    if cost["status"] == "success":
        label, amount = "Advertised payment subtotal", f"${cost['estimated_total']:,.2f}"
        price_detail = cost["description"] + ". " + " ".join(cost["limitations"])
        price_evidence = cost["evidence"]
        basis = next((line for line in clauses if re.search(r"\b(?:fee|taxes)\b", line, re.I)), basis)
    elif top_risk.get("code") == "auto-renewal":
        charges = list(re.finditer(
            r"\b(?:will be charged|(?:auto[- ]?)?renews? at)\s+"
            r"(\$(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)"
            r"(?:\s+for (?:the |an? )?|\s+per\s+|\s*/\s*)(annual|monthly|year|month)\b(?: plan\b)?",
            source, re.I,
        ))
        if len(charges) == 1:
            charge = charges[0]
            period = "annual" if charge[2].lower() in ("annual", "year") else "monthly"
            label, amount = f"Stated {period} plan charge", charge[1]
            price_evidence = charge[0]
            price_detail = "Confirm the price for subsequent renewals with the provider."
        condition = next((line for line in clauses if re.search(r"cancel", line, re.I)
                          and re.search(r"\b(?:before|by|within)\b", line, re.I)), condition)
        question = "By what date and time must I cancel to avoid the charge?"
        basis = next((line for line in clauses if re.search(r"\btrial ends\b", line, re.I)), condition)
    elif top_risk.get("code") == "high-apr":
        question = "How much will I repay if the loan rolls over?"
        basis = next((line for line in clauses if re.search(r"roll(?:ed)? over|rollover", line, re.I)), condition)
        if not re.search(r"roll(?:ed)? over|rollover", basis, re.I):
            question = "What is the total repayment at this APR?"
    elif top_risk.get("code") == "intro-rate-cliff":
        question = "Which rate will apply to my balance after the promotion?"
        basis = condition

    return {
        "price_label": label, "price": amount, "price_basis": price_detail,
        "price_evidence": price_evidence,
        "condition": top_risk.get("title", "No specific condition identified"),
        "severity": top_risk.get("severity", ""), "condition_evidence": condition,
        "question": question, "question_basis": basis,
    }


def _rules_report(extracted: Dict[str, Any], cost: Dict[str, Any], risks: List[Dict[str, str]]) -> Dict[str, Any]:
    facts = [
        {"fact": label, "evidence": item["raw"]}
        for key, label in (
            ("currency_amounts", "Amount stated"),
            ("percentages", "Percentage stated"),
            ("durations", "Time period stated"),
        )
        for item in extracted[key][:5]
    ]
    unclear = [
        {
            "item": "Full amount payable",
            "why_it_matters": "Confirm the amount that includes every required payment and charge.",
        }
    ]
    if cost["status"] != "success":
        unclear[0]["why_it_matters"] = cost["description"]
    return {
        "offer_type": "Highlights from the offer",
        "plain_language_summary": "Review the terms found in the offer and confirm the missing details with the provider.",
        "known_facts": facts,
        "missing_or_unclear": unclear,
        "risk_flags": risks,
        "next_checks": [
            {"question": "What is the full amount I will pay, including taxes and fees?"},
            {"question": "When can the price or terms change, and how will I be notified?"},
            {"question": "What happens if I miss a payment or cancel?"},
        ],
        "confidence_and_limitations": {
            "limitations": ["Rule checks recognize common wording and may miss conditions or exceptions."],
        },
    }


def review_offer(source: str, profile: str, use_gemma: bool) -> Dict[str, Any]:
    extracted = extract_financial_terms(source)
    cost = estimate_total_cost(extracted)
    risks = risk_flag_rules(extracted, source)
    result = analyze_with_llm(source, extracted, cost, risks, profile) if use_gemma else {}
    reason = result.get("error_code") if use_gemma else "disabled"
    if not use_gemma or "error" in result:
        result = _rules_report(extracted, cost, risks)
        result["mode_note"] = RULES_ONLY_REASON.get(reason, "The local model could not complete the analysis.")

    for risk in result["risk_flags"]:
        severity = risk["severity"].strip().lower()
        risk["severity"] = severity if severity in SEVERITIES else "medium"
    result["risk_flags"].sort(key=lambda risk: SEVERITIES.index(risk["severity"]))
    rule_priority = sorted(risks, key=lambda risk: SEVERITIES.index(risk["severity"]))
    result["decision_brief"] = _decision_brief(source, cost, rule_priority or result["risk_flags"])
    # A quoted fee in one clause doesn't settle an unspecified charge elsewhere.
    open_fee = re.search(r"\b(?:fees? may apply|additional fees? may apply|with additional fees)\b", source, re.I)
    if open_fee or not re.search(r"\b(?:fees?|charges?|no[- ]cost)\b", source, re.I):
        result["missing_or_unclear"].append({
            "item": "Required fees to confirm",
            "why_it_matters": "Ask the provider to identify any mandatory charges and give the amount of each.",
            "evidence": open_fee[0] if open_fee else "",
        })
    result["cost"] = cost
    result["estimated_costs"] = []
    if cost["status"] == "success":
        result["estimated_costs"].append(
            {
                "name": "Advertised payment subtotal",
                "amount": f"${cost['estimated_total']:,.2f}",
                "basis": cost["description"],
            }
        )
    result["glossary"] = get_relevant_glossary_entries(source)
    result["extracted_terms"] = extracted
    return result
