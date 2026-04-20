SMARTPHONE_INSTALLMENT = """You are pre-approved for the Galaxy Z Ultra bundle.
Bring it home today for only $39.99/month for 30 months.
0% Intro APR for 4 months, then Variable APR 26.99% applies to remaining balance.
One-time activation fee $49.00. Late payment fee up to $41 and penalty APR up to 29.99%.
Taxes due at checkout. Offer valid this week only."""

PAYDAY_STYLE_LOAN = """[QuickBridge Cash] APPROVED: Borrow up to $1,800 today. No credit check.
Terms: $18 fee per $100 borrowed. Bi-weekly auto-debit until repaid.
Representative APR 312%. If payment fails, account may be rolled over with additional fees.
Reply YES to continue."""

SUBSCRIPTION_AUTO_RENEW = """Notice: Your FitPlus 14-day trial ends on June 2.
Unless canceled at least 48 hours before end date, your card will be charged $239.00 for annual plan.
Plan auto-renews every year at then-current price.
Cancellation requires account login, billing page confirmation, and completion of exit survey."""

CREDIT_CARD_PROMO = """Welcome offer: 0% purchase APR for 6 billing cycles.
After promo period, APR will be variable 21.24% to 31.24% based on market rate and your profile.
Balance transfer fee: either $5 or 3% of each transfer, whichever is greater.
Cash advance fee: 5% (minimum $10). Late payment fee up to $40."""

EXAMPLES = {
    "Phone installment with intro APR": SMARTPHONE_INSTALLMENT,
    "Payday-style fast cash message": PAYDAY_STYLE_LOAN,
    "Gym subscription auto-renewal": SUBSCRIPTION_AUTO_RENEW,
    "Credit card promo terms": CREDIT_CARD_PROMO,
}

EXAMPLE_GUIDES = {
    "Phone installment with intro APR": "Shows intro-rate cliffs, penalty APR, and one-time fees.",
    "Payday-style fast cash message": "Highlights high APR and rollover debt trap patterns.",
    "Gym subscription auto-renewal": "Focuses on cancellation windows and recurring billing risk.",
    "Credit card promo terms": "Shows mixed fee structures and post-promo APR ranges.",
}
