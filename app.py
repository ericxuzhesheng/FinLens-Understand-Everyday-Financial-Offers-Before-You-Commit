from html import escape
import json
from pathlib import Path

import streamlit as st

from analysis import REVIEW_NOTE, review_offer
from assets.examples import EXAMPLES
from llm.ollama_client import DEFAULT_MODEL


MAX_OFFER_LENGTH = 12_000


def set_offer(text=""):
    st.session_state.offer_text = text
    st.session_state.pop("report", None)


def render_header():
    st.html(
        """
        <header class="fl-header">
            <div class="fl-wordmark"><span class="fl-logo" aria-hidden="true"></span>FinLens</div>
            <span class="fl-local"><i aria-hidden="true"></i> Local analysis</span>
        </header>
        <section class="fl-hero" aria-labelledby="fl-heading">
            <div class="fl-hero-content">
                <h1 id="fl-heading">Read the fine print.<br><span>Spot the costs.</span></h1>
                <p>Review a loan, installment plan, subscription, or card offer before you agree to its terms.</p>
            </div>
            <div class="fl-illustration" aria-hidden="true">
                <div class="fl-document"><b></b><i></i><i></i><i></i><i></i></div>
                <div class="fl-lens"></div>
            </div>
        </section>
        """
    )


def render_input():
    input_col, guide_col = st.columns([1.9, 1], gap="medium")
    with guide_col:
        with st.container(key="examples", border=True):
            st.subheader("Try an example", anchor=False)
            st.caption("Load and edit a sample offer.")
            for label, source in EXAMPLES.items():
                st.button(label, key=label, use_container_width=True, on_click=set_offer, args=(source,))

    with input_col:
        with st.container(key="editor", border=True):
            st.subheader("Offer terms", anchor=False)
            st.caption("Paste English terms with dollar amounts. Leave out personal and account details.")
            st.text_area(
                "Offer terms",
                key="offer_text",
                height=184,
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
            report_link = st.empty()

    with st.expander("Analysis settings"):
        use_gemma = st.toggle(
            "Use local Gemma",
            value=True,
            help=f"Uses Ollama on the FinLens host. Recommended model: {DEFAULT_MODEL}.",
        )
        audience = st.selectbox(
            "Explanation audience",
            ["General consumer", "Student", "Early-career professional"],
            disabled=not use_gemma,
        )
        diagnostics = st.checkbox("Show analysis diagnostics")
    return submitted, use_gemma, audience, diagnostics, report_link


def report_text(value):
    return escape(str(value if value is not None else ""))


def report_card(title, detail="", evidence="", severity=""):
    badge = f'<span class="fl-risk-badge {severity}">{severity.title()}</span>' if severity else ""
    paragraph = f"<p>{report_text(detail)}</p>" if detail else ""
    quote = f"<blockquote>{report_text(evidence)}</blockquote>" if evidence else ""
    st.html(
        f'<article class="fl-report-card"><div><strong>{report_text(title)}</strong>{badge}</div>'
        f'{paragraph}{quote}</article>'
    )


def render_items(items, heading_key, detail_key="", empty=""):
    if not items:
        st.caption(empty)
    for item in items:
        if isinstance(item, dict):
            report_card(item.get(heading_key), item.get(detail_key), item.get("evidence"))
        elif isinstance(item, str):
            report_card(item)


def render_report(report, diagnostics):
    modes = st.columns([2, 1], gap="medium")
    with modes[0]:
        st.header("Offer review", anchor="offer-review")
        mode = f"Rules + {report['resolved_model']}" if "resolved_model" in report else "Rules only"
        st.caption(mode)
    with modes[1]:
        export = {key: value for key, value in report.items() if key != "extracted_terms"}
        export["review_note"] = REVIEW_NOTE
        st.download_button(
            "Download report",
            data=json.dumps(export, indent=2, ensure_ascii=False),
            file_name="finlens-report.json",
            mime="application/json",
            on_click="ignore",
            use_container_width=True,
        )

    if report.get("mode_note"):
        st.caption(report["mode_note"])

    st.html(
        '<section class="fl-summary">'
        f'<h3>{report_text(report["offer_type"])}</h3>'
        f'<p>{report_text(report["plain_language_summary"])}</p></section>'
    )

    risks = report["risk_flags"]
    unclear = report["missing_or_unclear"]
    cost = report["cost"]
    metrics = st.columns(3, gap="small")
    with metrics[0]:
        amount = f"${cost['estimated_total']:,.2f}" if cost["status"] == "success" else "Unavailable"
        st.metric("Advertised payment subtotal", amount, border=True)
    with metrics[1]:
        st.metric("Risk flags", len(risks), border=True)
    with metrics[2]:
        st.metric("Details to confirm", len(unclear), border=True)

    overview, risk_tab, next_tab = st.tabs(["Terms & costs", "Risk flags", "Before you agree"])

    with overview:
        st.subheader("Advertised payment subtotal", anchor=False)
        if cost["status"] == "success":
            report_card(amount, cost["description"], cost["evidence"])
            st.caption(" ".join(cost["assumptions"] + cost["limitations"]))
        else:
            st.caption(cost["description"])
        st.subheader("Terms stated in the offer", anchor=False)
        render_items(report["known_facts"], "fact", empty="No source terms were extracted.")

    with risk_tab:
        if not risks:
            st.caption("No risk patterns were flagged. Review the original terms for conditions FinLens may have missed.")
        for risk in risks:
            report_card(risk["title"], risk["detail"], risk.get("evidence"), risk["severity"])

    with next_tab:
        st.subheader("Details to confirm", anchor=False)
        render_items(unclear, "item", "why_it_matters", "No additional details were identified.")
        st.subheader("Questions to ask the provider", anchor=False)
        render_items(report["next_checks"], "question", "reason", "No additional questions were generated.")

    with st.expander("Limitations and glossary"):
        confidence = report["confidence_and_limitations"]
        if confidence.get("overall_confidence") in ("low", "medium", "high"):
            st.caption(f"Model confidence: {confidence['overall_confidence']}")
        limitations = confidence.get("limitations", [])
        if isinstance(limitations, list):
            for item in limitations:
                if isinstance(item, str):
                    st.html(f"<p>{report_text(item)}</p>")
        for entry in report["glossary"]:
            report_card(entry["term"], entry["definition"])

    if diagnostics:
        with st.expander("Analysis diagnostics"):
            st.json(report["extracted_terms"])


def main():
    st.set_page_config(page_title="FinLens | Financial Offer Review", page_icon="🔎", layout="wide")
    st.html(Path(__file__).with_name("assets") / "finlens.css")
    st.session_state.setdefault("offer_text", "")
    render_header()
    submitted, use_gemma, audience, diagnostics, report_link = render_input()
    source = st.session_state.offer_text.strip()
    if submitted:
        st.session_state.pop("report", None)
        if not source or len(source) > MAX_OFFER_LENGTH:
            st.warning(f"Enter offer terms up to {MAX_OFFER_LENGTH:,} characters.")
        else:
            with st.spinner("Reviewing the offer…"):
                st.session_state.report = (source, use_gemma, audience, review_offer(source, audience, use_gemma))

    if "report" in st.session_state:
        reviewed_source, reviewed_mode, reviewed_audience, report = st.session_state.report
        if (source, use_gemma, audience) == (reviewed_source, reviewed_mode, reviewed_audience):
            report_link.html('<a class="fl-report-link" href="#offer-review">View the report ↓</a>')
            render_report(report, diagnostics)
        else:
            st.info("Run the analysis again to review your changes.")
    st.html(f'<footer class="fl-footer">{REVIEW_NOTE}</footer>')


if __name__ == "__main__":
    main()
