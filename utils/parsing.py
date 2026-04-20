import json
import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


_JSON_FENCE_PATTERN = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)
_TRAILING_COMMA_PATTERN = re.compile(r",\s*([}\]])")


def _extract_balanced_json(text: str) -> Optional[str]:
    """Extracts the first balanced JSON object/array substring from text."""
    start_positions = [idx for idx in (text.find("{"), text.find("[")) if idx != -1]
    if not start_positions:
        return None

    start = min(start_positions)
    opening = text[start]
    closing = "}" if opening == "{" else "]"

    depth = 0
    in_string = False
    escaped = False

    for idx in range(start, len(text)):
        char = text[idx]

        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return text[start : idx + 1]

    return None


def _clean_common_json_issues(candidate: str) -> str:
    """Fixes minor formatting issues often seen in LLM JSON responses."""
    no_comments = re.sub(r"(?m)^\s*//.*$", "", candidate)
    no_trailing_commas = _TRAILING_COMMA_PATTERN.sub(r"\1", no_comments)
    return no_trailing_commas.strip()


def parse_json_safely(text: str, required_keys: Optional[List[str]] = None) -> Dict[str, Any]:
    """Parses model output into JSON with graceful fallback.

    Returns a dictionary with either parsed content or an error payload.
    """
    raw_text = (text or "").strip()
    if not raw_text:
        return {
            "error": "Model returned an empty response.",
            "raw_text_fallback": "",
        }

    candidates = [raw_text]

    fence_match = _JSON_FENCE_PATTERN.search(raw_text)
    if fence_match:
        candidates.append(fence_match.group(1).strip())

    balanced = _extract_balanced_json(raw_text)
    if balanced:
        candidates.append(balanced)

    seen = set()
    parse_errors = []

    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)

        for attempt in (candidate, _clean_common_json_issues(candidate)):
            try:
                parsed = json.loads(attempt)
                if not isinstance(parsed, dict):
                    return {
                        "error": "Model response was valid JSON but not a JSON object.",
                        "raw_text_fallback": raw_text,
                    }

                if required_keys:
                    missing = [key for key in required_keys if key not in parsed]
                    if missing:
                        parsed.setdefault("_parse_warnings", []).append(
                            f"Missing expected keys: {', '.join(missing)}"
                        )

                return parsed
            except json.JSONDecodeError as exc:
                parse_errors.append(str(exc))

    logger.warning("Could not parse JSON response. Errors: %s", parse_errors[:3])
    return {
        "error": "Failed to extract valid JSON from the model response.",
        "raw_text_fallback": raw_text,
        "parse_errors": parse_errors[:3],
    }
