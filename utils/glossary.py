import re
from typing import Dict, List

GLOSSARY: Dict[str, Dict[str, str]] = {
    "apr": {
        "term": "APR (Annual Percentage Rate)",
        "definition": "The yearly cost of borrowing, including interest and many mandatory fees.",
        "why_it_matters": "A higher APR usually means paying far more over time.",
    },
    "intro apr": {
        "term": "Intro APR",
        "definition": "A temporary promotional interest rate that later increases.",
        "why_it_matters": "Low starter rates can hide much higher long-term costs.",
    },
    "variable apr": {
        "term": "Variable APR",
        "definition": "An interest rate that can rise or fall over time.",
        "why_it_matters": "Your payment cost can increase without changing your spending.",
    },
    "penalty apr": {
        "term": "Penalty APR",
        "definition": "A higher interest rate triggered by late or missed payments.",
        "why_it_matters": "One missed payment can make remaining debt significantly more expensive.",
    },
    "activation fee": {
        "term": "Activation fee",
        "definition": "A one-time charge to start a service or financing plan.",
        "why_it_matters": "Even small one-time fees increase your true total cost.",
    },
    "origination fee": {
        "term": "Origination fee",
        "definition": "An upfront fee charged for processing a new loan.",
        "why_it_matters": "It reduces the actual cash you receive while keeping repayment high.",
    },
    "auto-renew": {
        "term": "Auto-renewal",
        "definition": "A subscription renews automatically unless you cancel before the cutoff.",
        "why_it_matters": "Missing the deadline can trigger an unwanted charge.",
    },
    "free trial": {
        "term": "Free trial",
        "definition": "Short free access period before paid billing begins.",
        "why_it_matters": "If cancellation steps are difficult, many users are charged unexpectedly.",
    },
    "roll over": {
        "term": "Loan rollover",
        "definition": "Extending a short-term loan by paying additional fees.",
        "why_it_matters": "Repeated rollovers are a common debt-trap pattern.",
    },
    "no credit check": {
        "term": "No credit check",
        "definition": "Loan marketing claim indicating minimal screening.",
        "why_it_matters": "These offers often come with very high fees or APRs.",
    },
    "minimum payment": {
        "term": "Minimum payment",
        "definition": "Lowest required monthly payment to keep account current.",
        "why_it_matters": "Paying only minimums can extend debt for years.",
    },
    "late fee": {
        "term": "Late fee",
        "definition": "Charge applied when payment is made after due date.",
        "why_it_matters": "Late fees stack with interest and can trigger penalty APR.",
    },
}


def get_relevant_glossary_entries(text: str, max_entries: int = 8) -> List[Dict[str, str]]:
    """Returns glossary entries whose keywords appear in the text.

    This is a lightweight local retrieval layer (RAG-style) backed by a curated glossary.
    """
    normalized_text = (text or "").lower()
    hits: List[Dict[str, str]] = []

    for keyword, entry in GLOSSARY.items():
        pattern = r"\b" + re.escape(keyword) + r"\b"
        if re.search(pattern, normalized_text):
            hits.append(entry)

    if not hits:
        for keyword in ("apr", "fee", "interest", "renew", "trial"):
            if keyword in normalized_text:
                for glossary_key, entry in GLOSSARY.items():
                    if keyword in glossary_key and entry not in hits:
                        hits.append(entry)
                        break

    return hits[:max_entries]
