import json
import logging
from typing import Any, Dict, List, Optional

import requests

from utils.glossary import get_relevant_glossary_entries
from utils.parsing import parse_json_safely

logger = logging.getLogger(__name__)

OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_API_URL = f"{OLLAMA_BASE_URL}/api/generate"
DEFAULT_MODEL = "gemma4:e4b"
FALLBACK_MODELS = ["gemma4:e4b", "gemma2:2b", "gemma:7b"]
TIMEOUT_SETTINGS = (8, 90)  # connect, read timeout

REQUIRED_OUTPUT_KEYS = [
    "offer_type",
    "known_facts",
    "estimated_costs",
    "missing_or_unclear",
    "risk_flags",
    "plain_language_summary",
    "next_checks",
    "confidence_and_limitations",
]


def check_ollama_status() -> bool:
    """Check whether local Ollama is reachable."""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/", timeout=2)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False


def list_available_models() -> List[str]:
    """Return available local model names from Ollama."""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=3)
        response.raise_for_status()
        models = response.json().get("models", [])
        return [model.get("name", "") for model in models if model.get("name")]
    except requests.exceptions.RequestException:
        return []


def check_model_availability(model_name: str = DEFAULT_MODEL) -> bool:
    """Check if the requested model is installed in Ollama."""
    return model_name in list_available_models()


def _resolve_model(preferred_model: str) -> str:
    """Resolve a usable model while preferring the configured default."""
    available = list_available_models()
    if not available:
        return preferred_model

    if preferred_model in available:
        return preferred_model

    for candidate in FALLBACK_MODELS:
        if candidate in available:
            return candidate

    gemma_like = [name for name in available if "gemma" in name.lower()]
    if gemma_like:
        return gemma_like[0]

    return available[0]


def _format_json_prompt(system_prompt: str, user_prompt: str) -> str:
    return (
        "<system>\n"
        f"{system_prompt.strip()}\n"
        "</system>\n\n"
        "<user>\n"
        f"{user_prompt.strip()}\n"
        "</user>\n\n"
        "<assistant>\n"
    )


def chat_with_ollama(system_prompt: str, user_prompt: str, model: str = DEFAULT_MODEL) -> Dict[str, Any]:
    """Call Ollama for a single non-streaming completion."""
    if not check_ollama_status():
        return {
            "error": "Ollama is not running. Please start Ollama and retry.",
            "error_code": "ollama_offline",
            "resolved_model": model,
        }

    resolved_model = _resolve_model(model)

    payload = {
        "model": resolved_model,
        "prompt": _format_json_prompt(system_prompt, user_prompt),
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,
            "top_p": 0.9,
            "num_predict": 1200,
        },
    }

    try:
        response = requests.post(OLLAMA_API_URL, json=payload, timeout=TIMEOUT_SETTINGS)
        response.raise_for_status()
        result = response.json()

        return {
            "resolved_model": resolved_model,
            "raw_response": result.get("response", "").strip(),
            "total_duration_ns": result.get("total_duration"),
            "eval_count": result.get("eval_count"),
        }
    except requests.exceptions.Timeout:
        logger.warning("Ollama generation timed out for model %s", resolved_model)
        return {
            "error": "Model generation timed out. Falling back to deterministic analysis.",
            "error_code": "timeout",
            "resolved_model": resolved_model,
        }
    except requests.exceptions.RequestException as exc:
        logger.error("Ollama request failed: %s", exc)
        return {
            "error": f"Failed to connect to Ollama: {str(exc)}",
            "error_code": "request_failed",
            "resolved_model": resolved_model,
        }


def _build_system_prompt(user_profile: str, glossary_entries: List[Dict[str, str]]) -> str:
    glossary_json = json.dumps(glossary_entries, ensure_ascii=False)

    return f"""You are FinLens, a consumer financial offer explainer.
Your job: produce conservative, practical analysis for a {user_profile}.
Never invent terms not present in the text. If uncertain, mark as unclear.

Use this local glossary context:
{glossary_json}

Return ONLY valid JSON (no markdown) with this exact schema:
{{
  "offer_type": "string",
  "known_facts": [
    {{"fact": "string", "evidence": "quote from source", "confidence": "high|medium|low"}}
  ],
  "estimated_costs": [
    {{"name": "string", "amount": "string", "basis": "how estimated", "confidence": "high|medium|low"}}
  ],
  "missing_or_unclear": [
    {{"item": "string", "why_it_matters": "string"}}
  ],
  "risk_flags": [
    {{"severity": "low|medium|high|critical", "title": "string", "detail": "string", "evidence": "quote from source"}}
  ],
  "plain_language_summary": "max 3 short sentences in plain language",
  "next_checks": [
    {{"question": "string", "reason": "string"}}
  ],
  "confidence_and_limitations": {{
    "overall_confidence": "low|medium|high",
    "limitations": ["string"],
    "safety_note": "string"
  }}
}}"""


def _normalize_risk_items(risks: Any) -> List[Dict[str, str]]:
    normalized: List[Dict[str, str]] = []

    if not isinstance(risks, list):
        return normalized

    for risk in risks:
        if isinstance(risk, str):
            normalized.append(
                {
                    "severity": "medium",
                    "title": risk,
                    "detail": risk,
                    "evidence": "",
                }
            )
        elif isinstance(risk, dict):
            normalized.append(
                {
                    "severity": str(risk.get("severity", "medium")),
                    "title": str(risk.get("title", risk.get("code", "Risk flag"))),
                    "detail": str(risk.get("detail", risk.get("title", ""))),
                    "evidence": str(risk.get("evidence", "")),
                }
            )

    return normalized


def _merge_risks(model_risks: List[Dict[str, str]], deterministic_risks: List[Dict[str, str]]) -> List[Dict[str, str]]:
    merged: List[Dict[str, str]] = []
    seen = set()

    for risk in model_risks + _normalize_risk_items(deterministic_risks):
        key = (risk.get("title", "").strip().lower(), risk.get("detail", "").strip().lower())
        if key in seen:
            continue
        seen.add(key)
        merged.append(risk)

    return merged


def _normalize_output(
    parsed: Dict[str, Any],
    cost_estimate: Dict[str, Any],
    deterministic_risks: List[Dict[str, str]],
    resolved_model: str,
) -> Dict[str, Any]:
    output: Dict[str, Any] = {
        "offer_type": str(parsed.get("offer_type", "Financial offer")),
        "known_facts": parsed.get("known_facts", []) if isinstance(parsed.get("known_facts"), list) else [],
        "estimated_costs": parsed.get("estimated_costs", []) if isinstance(parsed.get("estimated_costs"), list) else [],
        "missing_or_unclear": parsed.get("missing_or_unclear", []) if isinstance(parsed.get("missing_or_unclear"), list) else [],
        "risk_flags": _normalize_risk_items(parsed.get("risk_flags", [])),
        "plain_language_summary": str(parsed.get("plain_language_summary", "")),
        "next_checks": parsed.get("next_checks", []) if isinstance(parsed.get("next_checks"), list) else [],
        "confidence_and_limitations": parsed.get("confidence_and_limitations", {}) if isinstance(parsed.get("confidence_and_limitations"), dict) else {},
        "resolved_model": resolved_model,
    }

    if cost_estimate.get("status") == "success":
        estimated_total = cost_estimate.get("estimated_total")
        if isinstance(estimated_total, (int, float)):
            total_str = f"${estimated_total:,.2f}"
        else:
            total_str = str(estimated_total)

        output["estimated_costs"].insert(
            0,
            {
                "name": "Deterministic baseline total",
                "amount": total_str,
                "basis": cost_estimate.get("description", "Calculated from extracted payment and duration terms."),
                "confidence": "medium",
            },
        )

    output["risk_flags"] = _merge_risks(output["risk_flags"], deterministic_risks)

    confidence = output["confidence_and_limitations"]
    confidence.setdefault("overall_confidence", "medium")
    confidence.setdefault("limitations", cost_estimate.get("limitations", []))
    confidence.setdefault(
        "safety_note",
        "This summary is informational only. Verify exact terms with the provider before paying or signing.",
    )

    if not output["plain_language_summary"]:
        output["plain_language_summary"] = (
            "This offer may include costs or conditions that are easy to miss. "
            "Review the risk flags and missing details before committing."
        )

    return output


def analyze_with_llm(
    user_input: str,
    extracted_terms: Dict[str, Any],
    cost_estimate: Dict[str, Any],
    risk_flags: List[Dict[str, str]],
    user_profile: str,
) -> Dict[str, Any]:
    """Run model analysis and return normalized structured JSON."""
    glossary_hits = get_relevant_glossary_entries(user_input)

    system_prompt = _build_system_prompt(user_profile=user_profile, glossary_entries=glossary_hits)
    user_prompt = f"""Analyze the following financial text.

SOURCE_TEXT:
\"\"\"
{user_input}
\"\"\"

DETERMINISTIC_CONTEXT:
- extracted_terms: {json.dumps(extracted_terms, ensure_ascii=False)}
- cost_estimate: {json.dumps(cost_estimate, ensure_ascii=False)}
- deterministic_risk_flags: {json.dumps(risk_flags, ensure_ascii=False)}

Rules:
1) Use SOURCE_TEXT as the primary evidence.
2) Use DETERMINISTIC_CONTEXT to improve consistency.
3) Keep language plain and actionable.
4) If a value is not explicit, put it in missing_or_unclear.
"""

    response = chat_with_ollama(system_prompt=system_prompt, user_prompt=user_prompt, model=DEFAULT_MODEL)

    if "error" in response:
        return {
            "error": response.get("error"),
            "error_code": response.get("error_code"),
            "resolved_model": response.get("resolved_model", DEFAULT_MODEL),
        }

    parsed = parse_json_safely(response.get("raw_response", ""), required_keys=REQUIRED_OUTPUT_KEYS)
    if "error" in parsed:
        return {
            "error": parsed.get("error"),
            "error_code": "json_parse_failed",
            "raw_text_fallback": parsed.get("raw_text_fallback", ""),
            "resolved_model": response.get("resolved_model", DEFAULT_MODEL),
        }

    normalized = _normalize_output(
        parsed=parsed,
        cost_estimate=cost_estimate,
        deterministic_risks=risk_flags,
        resolved_model=response.get("resolved_model", DEFAULT_MODEL),
    )

    return normalized
