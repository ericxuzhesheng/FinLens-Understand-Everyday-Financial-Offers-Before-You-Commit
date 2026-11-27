from typing import Any, Dict, List

from llm.ollama_client import analyze_with_llm
from tools.costs import estimate_total_cost
from tools.extract import extract_financial_terms
from tools.risk import risk_flag_rules
from utils.glossary import get_relevant_glossary_entries


RULES_ONLY_REASON = {
    "disabled": "You selected rules-only analysis.",
    "ollama_offline": "FinLens could not reach local Ollama.",
    "model_unavailable": "Ollama has no supported local Gemma model.",
    "timeout": "The local model took too long to respond.",
    "request_failed": "The local model could not finish this request.",
    "json_parse_failed": "The local model did not return a usable report.",
}
SEVERITIES = ("critical", "high", "medium", "low")
REVIEW_NOTE = "For information only. Verify the final terms with the offer provider."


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
