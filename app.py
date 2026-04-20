import logging
from datetime import datetime
from typing import Any, Dict, List

import streamlit as st

from assets.examples import EXAMPLE_GUIDES, EXAMPLES
from llm.ollama_client import (
    DEFAULT_MODEL,
    analyze_with_llm,
    check_model_availability,
    check_ollama_status,
)
from tools.costs import estimate_total_cost
from tools.extract import extract_financial_terms
from tools.risk import risk_flag_rules
from utils.glossary import get_relevant_glossary_entries

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


st.set_page_config(
    page_title="FinLens — Understand Everyday Financial Offers Before You Commit",
    page_icon="FL",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background: radial-gradient(1200px 550px at 8% -12%, #2a4f86, transparent 46%),
                        radial-gradient(900px 500px at 92% -16%, #144d3e, transparent 42%),
                        linear-gradient(180deg, #0c1424 0%, #0a1120 100%);
            color: #e7edf7;
        }
        .block-container {
            max-width: 1300px;
            padding-top: 0.85rem;
            padding-bottom: 1.6rem;
        }

        .fl-hero {
            border: 1px solid rgba(151, 196, 255, 0.25);
            border-radius: 20px;
            padding: 1.15rem 1.2rem;
            margin-bottom: 0.55rem;
            background: linear-gradient(135deg, rgba(39, 91, 177, 0.30), rgba(22, 160, 117, 0.14));
            box-shadow: 0 12px 40px rgba(3, 8, 18, 0.35);
        }
        .fl-hero-grid {
            display: grid;
            grid-template-columns: 1.6fr 1fr;
            gap: 0.85rem;
        }
        .fl-hero h1 {
            margin: 0;
            font-size: 2.05rem;
            color: #f7fbff;
            letter-spacing: 0.2px;
        }
        .fl-hero p {
            margin-top: 0.6rem;
            margin-bottom: 0;
            color: #d8e7ff;
            line-height: 1.5;
            font-size: 1.02rem;
        }
        .fl-chip-row {
            display: flex;
            gap: 0.55rem;
            flex-wrap: wrap;
            margin-top: 0.95rem;
        }
        .fl-chip {
            background: rgba(10, 18, 32, 0.72);
            border: 1px solid rgba(151, 196, 255, 0.35);
            color: #dbe8ff;
            border-radius: 999px;
            padding: 0.25rem 0.62rem;
            font-size: 0.81rem;
        }
        .fl-hero-panel {
            border: 1px solid rgba(151, 196, 255, 0.26);
            border-radius: 14px;
            padding: 0.75rem 0.85rem;
            background: rgba(7, 14, 26, 0.6);
        }
        .fl-hero-panel-title {
            font-size: 0.84rem;
            color: #a8c2e6;
            margin-bottom: 0.35rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            font-weight: 700;
        }
        .fl-hero-panel ul {
            margin: 0;
            padding-left: 1rem;
            color: #e6f0ff;
            line-height: 1.5;
            font-size: 0.92rem;
        }

        .fl-section-title {
            margin-top: 0.2rem;
            margin-bottom: 0.5rem;
            font-size: 1.15rem;
            font-weight: 700;
            color: #f0f5ff;
        }
        .fl-pill {
            display: inline-block;
            padding: 0.13rem 0.54rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            margin-left: 0.4rem;
            color: #081325;
            background: #8bc0ff;
        }
        .fl-summary-box {
            border: 1px solid rgba(151, 196, 255, 0.30);
            border-radius: 14px;
            background: rgba(10, 18, 32, 0.76);
            padding: 0.95rem 1.05rem;
            color: #eaf2ff;
            margin-bottom: 0.8rem;
        }
        .fl-label {
            color: #9fb8df;
            font-size: 0.82rem;
            margin-bottom: 0.2rem;
        }

        .fl-risk-critical {
            border-left: 4px solid #ff4b4b;
            padding-left: 0.55rem;
        }
        .fl-risk-high {
            border-left: 4px solid #ff824b;
            padding-left: 0.55rem;
        }
        .fl-risk-medium {
            border-left: 4px solid #ffd166;
            padding-left: 0.55rem;
        }
        .fl-risk-low {
            border-left: 4px solid #66d9a6;
            padding-left: 0.55rem;
        }

        .stTextArea textarea {
            background: #ffffff !important;
            color: #000000 !important;
            border: 1px solid rgba(0, 0, 0, 0.2) !important;
        }
        .stButton button {
            border-radius: 10px;
            font-weight: 600;
        }

        @media (max-width: 980px) {
            .fl-hero-grid {
                grid-template-columns: 1fr;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _severity_class(severity: str) -> str:
    severity = (severity or "").lower()
    if severity not in {"critical", "high", "medium", "low"}:
        severity = "medium"
    return f"fl-risk-{severity}"


def _pretty_confidence(value: str) -> str:
    mapping = {
        "high": "High",
        "medium": "Medium",
        "low": "Low",
    }
    return mapping.get((value or "").lower(), "Medium")


def _render_pipeline_step_cards(active_step: int = -1, completed_step: int = -1, target: Any = None) -> None:
    steps = [
        ("Extract terms", "Pull amounts, APR, durations, and fees."),
        ("Estimate cost", "Compute deterministic baseline totals."),
        ("Run risk checks", "Flag penalties, rollovers, and urgency cues."),
        ("Explain with Gemma", "Generate plain-language analysis with caveats."),
    ]

    render_block = target.container() if target is not None else st.container()

    with render_block:
        st.markdown("#### FinLens agent pipeline")
        step_cols = st.columns(4, gap="small")

        for idx, (title, description) in enumerate(steps):
            with step_cols[idx]:
                st.caption(f"Step {idx + 1}")
                st.markdown(f"**{title}**")
                st.caption(description)

                if idx <= completed_step:
                    st.markdown(":green[Status: Complete]")
                elif idx == active_step:
                    st.markdown(":blue[Status: Running]")
                else:
                    st.markdown(":gray[Status: Waiting]")


def build_fallback_analysis(
    user_text: str,
    extracted_terms: Dict[str, Any],
    cost_estimate: Dict[str, Any],
    risk_flags: List[Dict[str, str]],
) -> Dict[str, Any]:
    facts: List[Dict[str, str]] = []
    missing: List[Dict[str, str]] = []
    estimated_costs: List[Dict[str, str]] = []

    durations = extracted_terms.get("durations", [])
    percentages = extracted_terms.get("percentages", [])
    fees = extracted_terms.get("fees", [])

    for duration in durations[:4]:
        facts.append(
            {
                "fact": f"Duration mentioned: {duration.get('raw', 'unknown')}",
                "evidence": duration.get("raw", ""),
                "confidence": "high",
            }
        )

    for pct in percentages[:4]:
        facts.append(
            {
                "fact": f"Rate mentioned: {pct.get('raw', 'unknown')}",
                "evidence": pct.get("context", pct.get("raw", "")),
                "confidence": "medium",
            }
        )

    if cost_estimate.get("status") == "success":
        total = cost_estimate.get("estimated_total")
        amount_text = f"${total:,.2f}" if isinstance(total, (int, float)) else str(total)
        estimated_costs.append(
            {
                "name": "Deterministic baseline total",
                "amount": amount_text,
                "basis": cost_estimate.get("description", "Computed from extracted payment and duration."),
                "confidence": "medium",
            }
        )
    else:
        missing.append(
            {
                "item": "Unable to estimate a full total cost from current text.",
                "why_it_matters": "Without a reliable total, comparison and affordability checks are weaker.",
            }
        )

    if not durations:
        missing.append(
            {
                "item": "Exact repayment/subscription duration is unclear.",
                "why_it_matters": "Duration strongly affects total cost and monthly burden.",
            }
        )

    if not percentages:
        missing.append(
            {
                "item": "Interest rate/APR details are missing or ambiguous.",
                "why_it_matters": "Rate uncertainty can hide substantial future cost increases.",
            }
        )

    if not fees:
        missing.append(
            {
                "item": "Fee breakdown is incomplete.",
                "why_it_matters": "Small fees can materially raise effective cost.",
            }
        )

    return {
        "offer_type": "Financial offer (deterministic fallback)",
        "known_facts": facts,
        "estimated_costs": estimated_costs,
        "missing_or_unclear": missing,
        "risk_flags": risk_flags,
        "plain_language_summary": (
            "FinLens could not get a complete model response, so this view is based on deterministic parsing only. "
            "Treat it as a quick triage and verify full terms with the provider."
        ),
        "next_checks": [
            {
                "question": "What is the all-in total payable amount, including all fees and taxes?",
                "reason": "This prevents headline pricing from hiding final cost.",
            },
            {
                "question": "When exactly does the rate change and to what value?",
                "reason": "Introductory rates can sharply increase monthly burden.",
            },
        ],
        "confidence_and_limitations": {
            "overall_confidence": "low",
            "limitations": cost_estimate.get("limitations", ["Model response unavailable; limited to deterministic extraction."]),
            "safety_note": "Use this as a screening aid, not final financial advice.",
        },
        "resolved_model": DEFAULT_MODEL,
        "fallback_mode": True,
    }


def render_sidebar() -> Dict[str, Any]:
    with st.sidebar:
        st.markdown("## FinLens")
        st.caption("Understand Everyday Financial Offers Before You Commit")

        st.markdown("### Workspace")
        user_profile = st.selectbox(
            "Audience profile",
            ["Student", "Early-career professional", "General consumer"],
            help="Adjusts explanation style while keeping facts unchanged.",
        )

        developer_mode = st.checkbox(
            "Developer mode",
            value=False,
            help="Show extraction payloads, risk engine outputs, and glossary/RAG context.",
        )

        ollama_running = check_ollama_status()
        model_available = check_model_availability(DEFAULT_MODEL) if ollama_running else False

        st.markdown("### Local runtime")
        st.write(f"Ollama running: {'Yes' if ollama_running else 'No'}")
        st.write(f"Model available (`{DEFAULT_MODEL}`): {'Yes' if model_available else 'No'}")

        if ollama_running and not model_available:
            st.warning(f"Model not found locally. Run: `ollama pull {DEFAULT_MODEL}`")
        if not ollama_running:
            st.error("Ollama is offline. Start it to enable full FinLens analysis.")

        st.markdown("### Example flows")
        example_choice = st.selectbox("Pick an example", ["Custom text"] + list(EXAMPLES.keys()))
        if example_choice != "Custom text":
            st.caption(EXAMPLE_GUIDES.get(example_choice, ""))

        st.markdown("---")
        st.caption(
            "FinLens is educational and informational. Always confirm official terms before signing, borrowing, or paying."
        )

    return {
        "user_profile": user_profile,
        "example_choice": example_choice,
        "developer_mode": developer_mode,
        "ollama_running": ollama_running,
        "model_available": model_available,
    }


def render_hero() -> None:
    st.markdown(
        """
        <section class="fl-hero">
            <div class="fl-hero-grid">
                <div>
                    <h1>FinLens — Understand Everyday Financial Offers Before You Commit</h1>
                    <p>
                        Paste loan terms, card offers, subscriptions, or installment plans.
                        FinLens runs an agentic review that separates verified facts, likely costs,
                        risk language, and open questions so your next decision is clear and deliberate.
                    </p>
                    <div class="fl-chip-row">
                        <span class="fl-chip">Agentic pipeline</span>
                        <span class="fl-chip">Risk-first review</span>
                        <span class="fl-chip">Cost explainability</span>
                        <span class="fl-chip">Local-first runtime</span>
                    </div>
                </div>
                <div class="fl-hero-panel">
                    <div class="fl-hero-panel-title">What you get in one pass</div>
                    <ul>
                        <li>Core terms extracted from messy offer text</li>
                        <li>Deterministic baseline total for quick sanity checks</li>
                        <li>Risk cues translated into plain language</li>
                        <li>Gemma-backed analysis with confidence notes</li>
                    </ul>
                </div>
            </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_input_panel(example_choice: str) -> str:
    if "text_input" not in st.session_state:
        st.session_state.text_input = ""

    if example_choice != "Custom text":
        st.session_state.text_input = EXAMPLES.get(example_choice, "")

    st.markdown("<div class='fl-section-title'>Offer text</div>", unsafe_allow_html=True)
    col_input, col_helper = st.columns([2.6, 1.2], gap="large")

    with col_input:
        user_text = st.text_area(
            "Paste or edit financial text",
            value=st.session_state.text_input,
            height=230,
            placeholder="Example: 0% intro APR for 6 months, then 29.99% variable APR...",
            label_visibility="collapsed",
        )

        btn_col1, btn_col2, btn_col3 = st.columns([1, 1, 2])
        with btn_col1:
            analyze_clicked = st.button("Run FinLens analysis", use_container_width=True, type="primary")
        with btn_col2:
            if st.button("Clear", use_container_width=True):
                st.session_state.text_input = ""
                st.rerun()
        with btn_col3:
            st.caption("Tip: include full terms text, not only marketing lines.")

    with col_helper:
        st.markdown("<div class='fl-label'>What FinLens reads first</div>", unsafe_allow_html=True)
        st.markdown("- Currency amounts")
        st.markdown("- APR and rate terms")
        st.markdown("- Durations and renewal windows")
        st.markdown("- Fee and penalty cues")
        st.markdown("- Risk language (rollovers, urgency)")

    return user_text if analyze_clicked else ""


def render_results(
    result: Dict[str, Any],
    extracted_terms: Dict[str, Any],
    cost_estimate: Dict[str, Any],
    developer_mode: bool,
) -> None:
    st.markdown("---")

    st.markdown("<div class='fl-section-title'>FinLens results</div>", unsafe_allow_html=True)
    offer_type = result.get("offer_type", "Financial offer")
    model_used = result.get("resolved_model", DEFAULT_MODEL)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    fallback_mode = bool(result.get("fallback_mode", False))

    st.markdown(
        f"""
        <div class="fl-summary-box">
            <div class="fl-label">Offer classification</div>
            <div style="font-size:1.15rem;font-weight:700;">{offer_type}
                <span class="fl-pill">Model: {model_used}</span>
                <span class="fl-pill">Run: {timestamp}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if fallback_mode:
        st.warning("FinLens switched to deterministic fallback because the model response was unavailable.")
    else:
        st.success("FinLens completed all pipeline stages, including Gemma analysis.")

    st.markdown("### Plain-language summary")
    st.info(result.get("plain_language_summary", "No summary returned."))

    risks = result.get("risk_flags", []) if isinstance(result.get("risk_flags", []), list) else []
    risk_total = len(risks)
    critical_high = sum(
        1
        for risk in risks
        if isinstance(risk, dict) and str(risk.get("severity", "")).lower() in {"critical", "high"}
    )
    unclear_total = len(result.get("missing_or_unclear", [])) if isinstance(result.get("missing_or_unclear", []), list) else 0
    confidence_block = result.get("confidence_and_limitations", {})
    overall_confidence = _pretty_confidence(str(confidence_block.get("overall_confidence", "medium")))

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Risk flags", risk_total)
    with k2:
        st.metric("Critical / High", critical_high)
    with k3:
        st.metric("Unclear items", unclear_total)
    with k4:
        st.metric("Overall confidence", overall_confidence)

    col_a, col_b = st.columns(2, gap="large")

    with col_a:
        with st.expander("Known facts", expanded=True):
            facts = result.get("known_facts", [])
            if facts:
                for fact in facts:
                    if isinstance(fact, dict):
                        confidence = _pretty_confidence(str(fact.get("confidence", "medium")))
                        st.markdown(f"- **{fact.get('fact', 'Fact')}**")
                        if fact.get("evidence"):
                            st.caption(f"Evidence: {fact.get('evidence')}")
                        st.caption(f"Confidence: {confidence}")
                    else:
                        st.markdown(f"- {str(fact)}")
            else:
                st.caption("No explicit known facts extracted.")

        with st.expander("Estimated costs", expanded=True):
            estimated = result.get("estimated_costs", [])
            if estimated:
                for item in estimated:
                    if isinstance(item, dict):
                        st.markdown(f"- **{item.get('name', 'Estimated item')}**: {item.get('amount', 'N/A')}")
                        if item.get("basis"):
                            st.caption(f"Basis: {item.get('basis')}")
                        if item.get("confidence"):
                            st.caption(f"Confidence: {_pretty_confidence(str(item.get('confidence')))}")
                    else:
                        st.markdown(f"- {str(item)}")
            else:
                st.caption("No reliable estimated cost items returned.")

            if cost_estimate.get("status") == "success":
                total = cost_estimate.get("estimated_total")
                total_text = f"${total:,.2f}" if isinstance(total, (int, float)) else str(total)
                st.success(f"Deterministic baseline total: {total_text}")
                if cost_estimate.get("description"):
                    st.caption(cost_estimate.get("description"))
            else:
                st.info("No deterministic total could be derived from the provided text.")

    with col_b:
        with st.expander("Missing or unclear information", expanded=True):
            unclear = result.get("missing_or_unclear", [])
            if unclear:
                st.warning("These uncertainties can materially change the real total cost.")
                for item in unclear:
                    if isinstance(item, dict):
                        st.markdown(f"- **{item.get('item', 'Unclear item')}**")
                        if item.get("why_it_matters"):
                            st.caption(f"Why it matters: {item.get('why_it_matters')}")
                    else:
                        st.markdown(f"- {str(item)}")
            else:
                st.success("No major ambiguity fields identified.")

        with st.expander("Risk flags", expanded=True):
            if risks:
                for risk in risks:
                    if isinstance(risk, dict):
                        title = str(risk.get("title", "Risk"))
                        detail = str(risk.get("detail", "")).strip()
                        evidence = str(risk.get("evidence", "")).strip()
                        severity = str(risk.get("severity", "medium")).lower()

                        if severity == "critical":
                            st.error(f"{title} — CRITICAL")
                        elif severity == "high":
                            st.warning(f"{title} — HIGH")
                        elif severity == "medium":
                            st.info(f"{title} — MEDIUM")
                        else:
                            st.success(f"{title} — LOW")

                        if detail:
                            st.caption(detail)
                        if evidence:
                            st.caption(f"Evidence: {evidence}")
                    else:
                        st.warning(str(risk))
            else:
                st.success("No deterministic or model risk flags detected.")

    with st.expander("Next checks before you commit", expanded=True):
        checks = result.get("next_checks", [])
        if checks:
            for check in checks:
                if isinstance(check, dict):
                    st.markdown(f"- **{check.get('question', 'Question')}**")
                    if check.get("reason"):
                        st.caption(f"Reason: {check.get('reason')}")
                else:
                    st.markdown(f"- {str(check)}")
        else:
            st.caption("No follow-up checks were generated.")

    with st.expander("Confidence and limitations", expanded=False):
        if isinstance(confidence_block, dict):
            st.write(f"Overall confidence: **{overall_confidence}**")

            limitations = confidence_block.get("limitations", [])
            if limitations:
                st.markdown("Limitations:")
                for limitation in limitations:
                    st.markdown(f"- {limitation}")

            if confidence_block.get("safety_note"):
                st.caption(confidence_block.get("safety_note"))

    glossary_hits = get_relevant_glossary_entries(" ".join([str(extracted_terms), str(result)]))

    st.markdown("### FinLens glossary assist")
    if glossary_hits:
        st.success(f"Glossary-RAG integration is active. FinLens injected {len(glossary_hits)} relevant term definitions.")
        with st.expander("See glossary context used in this run", expanded=False):
            for entry in glossary_hits:
                st.markdown(f"- **{entry.get('term')}**: {entry.get('definition')}")
                st.caption(f"Why it matters: {entry.get('why_it_matters')}")
    else:
        st.info("No glossary snippets were needed for this specific offer text.")

    if developer_mode:
        with st.expander("Developer mode — pipeline artifacts", expanded=False):
            st.caption("Includes deterministic extraction, cost engine output, risk flags, and glossary/RAG hits.")
            st.json(
                {
                    "pipeline_steps": [
                        "Extracting terms",
                        "Estimating costs",
                        "Checking risks",
                        "Gemma analysis",
                    ],
                    "resolved_model": model_used,
                    "fallback_mode": fallback_mode,
                    "extracted_terms": extracted_terms,
                    "cost_estimate": cost_estimate,
                    "risk_flags": risks,
                    "glossary_hits": glossary_hits,
                }
            )


def main() -> None:
    inject_styles()
    sidebar_state = render_sidebar()
    render_hero()
    _render_pipeline_step_cards(active_step=-1, completed_step=-1)

    analyze_text = render_input_panel(sidebar_state["example_choice"])

    if not analyze_text:
        st.caption("Ready. Paste terms above and click Run FinLens analysis.")
        return

    user_text = analyze_text.strip()
    if not user_text:
        st.warning("Please provide offer text before running analysis.")
        return

    pipeline_slot = st.empty()

    with st.spinner("FinLens agents are processing your offer..."):
        try:
            _render_pipeline_step_cards(active_step=0, completed_step=-1, target=pipeline_slot)
            extracted_terms = extract_financial_terms(user_text)

            _render_pipeline_step_cards(active_step=1, completed_step=0, target=pipeline_slot)
            cost_estimate = estimate_total_cost(extracted_terms)

            _render_pipeline_step_cards(active_step=2, completed_step=1, target=pipeline_slot)
            deterministic_risks = risk_flag_rules(extracted_terms, user_text)

            _render_pipeline_step_cards(active_step=3, completed_step=2, target=pipeline_slot)
            llm_result = analyze_with_llm(
                user_input=user_text,
                extracted_terms=extracted_terms,
                cost_estimate=cost_estimate,
                risk_flags=deterministic_risks,
                user_profile=sidebar_state["user_profile"],
            )

            _render_pipeline_step_cards(active_step=-1, completed_step=3, target=pipeline_slot)

            if isinstance(llm_result, dict) and llm_result.get("error"):
                error_code = llm_result.get("error_code", "unknown")
                if error_code == "timeout":
                    st.warning("Gemma timeout reached. Showing deterministic fallback analysis.")
                elif error_code == "ollama_offline":
                    st.warning("Ollama is offline. Showing deterministic fallback analysis.")
                else:
                    st.warning("Gemma output could not be parsed. Showing deterministic fallback analysis.")

                fallback_result = build_fallback_analysis(
                    user_text=user_text,
                    extracted_terms=extracted_terms,
                    cost_estimate=cost_estimate,
                    risk_flags=deterministic_risks,
                )
                render_results(
                    fallback_result,
                    extracted_terms,
                    cost_estimate,
                    developer_mode=sidebar_state["developer_mode"],
                )
            else:
                render_results(
                    llm_result,
                    extracted_terms,
                    cost_estimate,
                    developer_mode=sidebar_state["developer_mode"],
                )

        except Exception as exc:
            logger.exception("Analysis pipeline failed")
            st.error(f"Analysis failed: {str(exc)}")


if __name__ == "__main__":
    main()
