from html import escape
import json
from pathlib import Path

import streamlit as st

from analysis import REVIEW_NOTE, review_offer
from assets.examples import EXAMPLES
from llm.ollama_client import DEFAULT_MODEL


MAX_OFFER_LENGTH = 12_000
EXAMPLE_SUMMARIES = {
    "Phone installment": "30-month payment plan with intro APR",
    "Short-term loan": "High APR advance with rollover language",
    "Subscription renewal": "Trial converting to annual auto-billing",
    "Credit card promo": "0% intro period with transfer fees",
}


def set_offer(text=""):
    st.session_state.offer_text = text
    st.session_state.pop("report", None)


def render_header(show_intro, status_label="Local analysis", status_muted=False):
    dot_class = " muted" if status_muted else ""
    st.html(
        f"""
        <header class="fl-header">
            <div class="fl-wordmark"><span class="fl-logo" aria-hidden="true"></span>FinLens</div>
            <span class="fl-local"><i class="{dot_class.strip()}" aria-hidden="true"></i>{report_text(status_label)}</span>
        </header>
        """
    )
    if not show_intro:
        return
    st.html(
        """
        <section class="fl-hero" aria-labelledby="fl-heading">
            <div class="fl-hero-content">
                <h1 id="fl-heading">Review your offer</h1>
                <p>Check the costs and conditions of a loan, installment plan, subscription, or credit card offer.</p>
            </div>
            <div class="fl-illustration" aria-hidden="true">
                <div class="fl-document"><b></b><i></i><i></i><i></i><i></i></div>
                <div class="fl-lens"></div>
            </div>
        </section>
        """
    )


def render_input():
    current_offer = st.session_state.get("offer_text", "").strip()
    input_col, guide_col = st.columns([1.85, 1], gap="medium")
    with guide_col:
        with st.container(key="examples", border=True):
            st.subheader("Try an example", anchor=False)
            st.caption("Load and edit a sample offer.")
            for idx, (label, source) in enumerate(EXAMPLES.items()):
                summary = EXAMPLE_SUMMARIES.get(label, "")
                button_label = f"**{label}**  \n{summary}" if summary else label
                is_active = bool(current_offer) and current_offer == source.strip()
                item_key = f"example_active_{idx}" if is_active else f"example_item_{idx}"
                with st.container(key=item_key):
                    st.button(button_label, key=label, use_container_width=True, on_click=set_offer, args=(source,))

    with input_col:
        with st.container(key="editor", border=True):
            st.subheader("Offer terms", anchor=False)
            st.caption("Paste English terms with dollar amounts. Leave out personal and account details.")
            st.text_area(
                "Offer terms",
                key="offer_text",
                height=225,
                max_chars=MAX_OFFER_LENGTH,
                placeholder="Paste your offer, including fees, rates, and renewal or repayment terms…",
                label_visibility="collapsed",
            )
            with st.container(key="offer_actions"):
                analyze_col, clear_col = st.columns([3, 1], gap="small")
                with analyze_col:
                    submitted = st.button("Analyze offer", type="primary", use_container_width=True)
                with clear_col:
                    st.button("Clear", use_container_width=True, on_click=set_offer)


    with st.expander("Analysis settings"):
        use_gemma = st.toggle(
            "Use local Gemma",
            value=st.session_state.get("last_use_gemma", True),
            help=f"Uses Ollama on the FinLens host. Recommended model: {DEFAULT_MODEL}.",
        )
        audiences = ["General consumer", "Student", "Early-career professional"]
        audience = st.selectbox(
            "Explanation audience",
            audiences,
            index=audiences.index(st.session_state.get("last_audience", audiences[0])),
            disabled=not use_gemma,
        )
        diagnostics = st.checkbox("Show analysis diagnostics")
    return submitted, use_gemma, audience, diagnostics


def report_text(value):
    return escape(str(value if value is not None else ""))


def _safe_severity(value):
    normalized = str(value or "").strip().lower()
    return normalized if normalized in ("critical", "high", "medium", "low") else ""


def _card_markup(title, detail="", evidence="", severity="", eyebrow="", extra_class="", note=""):
    sev = _safe_severity(severity)
    badge = f'<span class="fl-risk-badge {sev}">{sev.title()}</span>' if sev else ""
    eyebrow_html = f'<span class="fl-card-eyebrow">{report_text(eyebrow)}</span>' if eyebrow else ""
    header_row = ""
    if eyebrow_html:
        header_row = f'<div class="fl-card-meta">{eyebrow_html}{badge}</div>'
        title_row = f'<div class="fl-card-head"><strong>{report_text(title)}</strong></div>'
    else:
        title_row = f'<div class="fl-card-head"><strong>{report_text(title)}</strong>{badge}</div>'
    paragraph = f"<p>{report_text(detail)}</p>" if detail else ""
    note_html = f'<p class="fl-card-note">{report_text(note)}</p>' if note else ""
    quote = f"<blockquote>{report_text(evidence)}</blockquote>" if evidence else ""
    classes = ["fl-report-card"]
    if sev:
        classes.append(f"fl-sev-{sev}")
    if extra_class:
        classes.append(extra_class)
    return (
        f'<article class="{" ".join(classes)}">'
        f"{header_row}{title_row}{paragraph}{note_html}{quote}</article>"
    )


def report_card(title, detail="", evidence="", severity="", note=""):
    st.html(_card_markup(title, detail=detail, evidence=evidence, severity=severity, note=note))


def render_items(items, heading_key, detail_key="", empty=""):
    if not items:
        st.caption(empty)
    for item in items:
        if isinstance(item, dict):
            report_card(item.get(heading_key), item.get(detail_key), item.get("evidence"))
        elif isinstance(item, str):
            report_card(item)


def render_report(report, source, diagnostics):
    mode = f"Rules + {report['resolved_model']}" if "resolved_model" in report else "Rules only"
    export = {key: value for key, value in report.items() if key != "extracted_terms"}
    export["source_text"] = source
    export["analysis_mode"] = mode
    export["review_note"] = REVIEW_NOTE

    with st.container(key="report_bar"):
        title_col, actions_col = st.columns([1.75, 1], gap="small", vertical_alignment="center")
        with title_col:
            st.html('<h1 class="fl-report-title">Offer review</h1>')
        with actions_col:
            with st.container(key="report_actions"):
                edit_col, download_col = st.columns([1, 1.35], gap="small")
                with edit_col:
                    st.button("Edit offer", use_container_width=True, on_click=set_offer, args=(source,))
                with download_col:
                    st.download_button(
                        "Download report",
                        data=json.dumps(export, indent=2, ensure_ascii=False),
                        file_name="finlens-report.json",
                        mime="application/json",
                        on_click="ignore",
                        type="primary",
                        use_container_width=True,
                        help="Saves the report and the submitted offer text as JSON.",
                    )

    mode_note = report.get("mode_note")
    if mode_note:
        st.html(f'<div class="fl-mode-note">{report_text(mode_note)}</div>')

    brief = report["decision_brief"]
    quote = report_text(brief["price_evidence"])
    price_quote = f"<blockquote>{quote}</blockquote>" if quote else ""
    st.html(
        f'<section class="fl-price">'
        f'<p class="fl-price-label">{report_text(brief["price_label"])}</p>'
        f'<strong class="fl-price-amount">{report_text(brief["price"])}</strong>'
        f'<p class="fl-price-basis">{report_text(brief["price_basis"])}</p>'
        f'{price_quote}</section>'
    )

    condition_card = _card_markup(
        brief["condition"],
        evidence=brief["condition_evidence"],
        severity=brief["severity"],
        eyebrow="Key condition",
        extra_class="fl-brief-card",
    )
    basis = brief["question_basis"]
    if basis and basis in source:
        question_card = _card_markup(
            brief["question"],
            evidence=basis,
            eyebrow="Question to ask",
            extra_class="fl-brief-card fl-brief-question",
        )
    else:
        question_card = _card_markup(
            brief["question"],
            detail=basis,
            eyebrow="Question to ask",
            extra_class="fl-brief-card fl-brief-question",
        )
    st.html(f'<section class="fl-brief-grid">{condition_card}{question_card}</section>')

    risks = report["risk_flags"]
    unclear = report["missing_or_unclear"]

    with st.expander("Original offer"):
        st.html(f'<div class="fl-original">{report_text(source)}</div>')

    with st.expander("Terms and supporting evidence"):
        if "resolved_model" in report:
            report_card(report["offer_type"], report["plain_language_summary"])
        render_items(report["known_facts"], "fact", empty="No source terms were extracted.")

    with st.expander(f"Risk flags ({len(risks)})"):
        if not risks:
            st.caption("No risk patterns were flagged. Review the original terms for conditions FinLens may have missed.")
        for risk in risks:
            report_card(risk["title"], risk["detail"], risk.get("evidence"), risk["severity"])

    with st.expander("Questions for the provider"):
        st.subheader("Details to confirm", anchor=False)
        render_items(unclear, "item", "why_it_matters", "No additional details were identified.")
        st.subheader("Questions to ask the provider", anchor=False)
        render_items(report["next_checks"], "question", "reason", "No additional questions were generated.")

    with st.expander("Limitations and glossary"):
        confidence = report["confidence_and_limitations"]
        overall = confidence.get("overall_confidence")
        if overall in ("low", "medium", "high"):
            st.html(
                f'<div class="fl-confidence">Model confidence '
                f'<span class="fl-confidence-pill {overall}">{overall.title()}</span></div>'
            )
        limitations = confidence.get("limitations", [])
        if isinstance(limitations, list):
            for item in limitations:
                if isinstance(item, str) and item.strip():
                    st.html(f'<p class="fl-limitation">{report_text(item)}</p>')
        safety_note = confidence.get("safety_note")
        if isinstance(safety_note, str) and safety_note.strip() and safety_note.strip() != REVIEW_NOTE:
            st.html(f'<p class="fl-limitation">{report_text(safety_note)}</p>')
        for entry in report["glossary"]:
            report_card(entry["term"], entry["definition"], note=entry.get("why_it_matters", ""))

    if diagnostics:
        with st.expander("Analysis diagnostics"):
            st.json(report["extracted_terms"])

    st.caption("The JSON download includes the original offer.")


def main():
    assets_dir = Path(__file__).with_name("assets")
    st.set_page_config(
        page_title="FinLens | Financial Offer Review",
        page_icon=str(assets_dir / "favicon.svg"),
        layout="wide",
    )
    st.html(assets_dir / "finlens.css")
    report_open = "report" in st.session_state
    if report_open:
        source, report, diagnostics = st.session_state.report
        has_model = "resolved_model" in report
        mode_label = f"Rules + {report['resolved_model']}" if has_model else "Rules only"
        render_header(show_intro=False, status_label=mode_label, status_muted=not has_model)
        render_report(report, source, diagnostics)
    else:
        render_header(show_intro=True)
        st.session_state.setdefault("offer_text", "")
        submitted, use_gemma, audience, diagnostics = render_input()
        if submitted:
            source = st.session_state.offer_text.strip()
            if not source or len(source) > MAX_OFFER_LENGTH:
                st.warning(f"Enter offer terms up to {MAX_OFFER_LENGTH:,} characters.")
            else:
                with st.spinner("Reviewing the offer…"):
                    report = review_offer(source, audience, use_gemma)
                st.session_state.last_use_gemma = use_gemma
                st.session_state.last_audience = audience
                st.session_state.report = (source, report, diagnostics)
                st.rerun()
    st.html(f'<footer class="fl-footer">{REVIEW_NOTE}</footer>')


if __name__ == "__main__":
    main()
