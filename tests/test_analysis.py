import json
import unittest
from unittest.mock import patch

from analysis import review_offer
from assets.examples import SMARTPHONE_INSTALLMENT, SUBSCRIPTION_AUTO_RENEW
from tools.costs import estimate_total_cost
from tools.extract import extract_financial_terms


class OfferReviewTests(unittest.TestCase):
    def test_explicit_chinese_dollar_schedule(self):
        terms = extract_financial_terms("每月 $39.99，共 30 个月")
        self.assertEqual(estimate_total_cost(terms)["estimated_total"], 1199.70)

    def test_unspecified_fees_are_pending_not_included(self):
        report = review_offer("Pay $25 per month for 4 months. Additional fees may apply.", "", False)
        self.assertEqual(report["decision_brief"]["price"], "$100.00")
        item = next(item for item in report["missing_or_unclear"] if item["item"] == "Required fees to confirm")
        self.assertEqual(item["evidence"], "Additional fees may apply")

    def test_subscription_brief_cites_charge_and_cutoff(self):
        report = review_offer(SUBSCRIPTION_AUTO_RENEW, "General consumer", False)
        brief = report["decision_brief"]
        self.assertEqual(brief["price"], "$239.00")
        self.assertIn("48 hours", brief["condition_evidence"])
        self.assertIn(brief["price_evidence"], SUBSCRIPTION_AUTO_RENEW)
        self.assertIn(brief["condition_evidence"], SUBSCRIPTION_AUTO_RENEW)
        self.assertIsNone(report["cost"]["estimated_total"])

    def test_recurring_price_kept_separate_from_a_payment_subtotal(self):
        source = "The plan auto-renews at $18.50 per month unless canceled."
        report = review_offer(source, "", False)
        self.assertEqual(report["decision_brief"]["price"], "$18.50")
        self.assertIn(report["decision_brief"]["price_evidence"], source)
        self.assertIsNone(report["cost"]["estimated_total"])

    def test_advertised_subtotal_excludes_fees_and_intro_period(self):
        report = review_offer(SMARTPHONE_INSTALLMENT, "General consumer", False)

        self.assertEqual(report["cost"]["estimated_total"], 1199.70)
        self.assertEqual(report["cost"]["duration_months"], 30)
        self.assertIn("fees", report["cost"]["limitations"][0])
        self.assertEqual(report["estimated_costs"][0]["amount"], "$1,199.70")

    def test_no_subtotal_without_an_unambiguous_payment_schedule(self):
        offers = (
            "$49 activation fee. 0% intro APR for 4 months.",
            "$30 per month for 6 months or $45 per month for 12 months.",
            "The plan runs for 6 months. Cancellation fee is $40.",
            "Save $20 a month. Get a discount of $20 per month for 6 months.",
            "$20 per month for 6 months in rebates.",
        )
        for source in offers:
            with self.subTest(source=source):
                result = estimate_total_cost(extract_financial_terms(source))
                self.assertIsNone(result["estimated_total"])

    def test_risk_rules_distinguish_percentages_from_apr(self):
        source = "APR 25.99%. Save 50%. The unpaid loan may be rolled over."
        report = review_offer(source, "General consumer", False)

        self.assertEqual([risk["code"] for risk in report["risk_flags"]], ["rollover-risk"])
        high_apr = review_offer("Representative APR 312%.", "General consumer", False)
        self.assertEqual(high_apr["risk_flags"][0]["severity"], "critical")

    @patch("llm.ollama_client.chat_with_ollama")
    def test_model_report_requires_source_quotes_and_uses_rules_for_costs(self, chat):
        chat.return_value = {
            "resolved_model": "gemma4:e4b",
            "raw_response": json.dumps(
                {
                    "offer_type": "Installment plan",
                    "plain_language_summary": "A monthly payment is disclosed.",
                    "known_facts": [
                        {"fact": "Monthly payment", "evidence": "$20 per month"},
                        {"fact": "Edited quotation", "evidence": "$20 PER MONTH"},
                        {"fact": "Hidden fee", "evidence": "$100 origination fee"},
                    ],
                    "estimated_costs": [{"amount": "$100"}],
                    "missing_or_unclear": [],
                    "risk_flags": [{"title": "Unstated risk", "evidence": "$100 origination fee"}],
                    "next_checks": [{"question": "Are taxes included?", "evidence": "Tax included."}],
                    "confidence_and_limitations": {},
                }
            ),
        }

        report = review_offer("$20 per month for 6 months.", "General consumer", True)

        self.assertEqual(report["resolved_model"], "gemma4:e4b")
        self.assertEqual([fact["fact"] for fact in report["known_facts"]], ["Monthly payment"])
        self.assertEqual(report["estimated_costs"][0]["amount"], "$120.00")
        self.assertEqual(report["risk_flags"], [])
        self.assertNotIn("evidence", report["next_checks"][0])

    @patch("llm.ollama_client.chat_with_ollama")
    def test_partial_model_report_falls_back_to_rules(self, chat):
        chat.return_value = {
            "resolved_model": "gemma4:e4b",
            "raw_response": '{"offer_type": "Installment plan"}',
        }

        report = review_offer("$20 per month for 6 months.", "General consumer", True)

        self.assertNotIn("resolved_model", report)
        self.assertIn("usable report", report["mode_note"])
        self.assertEqual(report["cost"]["estimated_total"], 120.00)


if __name__ == "__main__":
    unittest.main()
