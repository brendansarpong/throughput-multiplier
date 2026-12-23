from datetime import date

import rules

TODAY = date(2026, 12, 23)


def codes(body, product="personal_loan", channel="email", claims=()):
    return {f["code"] for f in rules.check(body, product, channel, list(claims), TODAY)}


def claim(**kw):
    base = {"id": 1, "product": "personal_loan", "text": "Rates from 8.99% APR", "disclosure": "", "expires": "", "retired": 0}
    base.update(kw)
    return base


def test_payment_amount_needs_apr_and_term():
    assert {"trigger_needs_apr", "trigger_needs_term"} <= codes("Borrow for $199 per month.")


def test_full_loan_disclosure_passes():
    assert codes("$199 per month for 36 months at 9.5% APR.") == set()


def test_no_annual_fee_triggers_on_cards():
    assert "card_needs_apr" in codes("No annual fee.", "credit_card")


def test_interest_rate_wording():
    assert "rate_not_apr" in codes("Interest rate of 7%.")


def test_affiliate_needs_paid_disclosure():
    assert "affiliate_disclosure" in codes("Check your options.", channel="affiliate")
    assert "affiliate_disclosure" not in codes("We may earn a commission.", channel="affiliate")


def test_prequal_without_hedge():
    assert "prequal_promise" in codes("Get prequalified today.", "mortgage")
    assert "prequal_promise" not in codes("Get prequalified. This is not a commitment.", "mortgage")


def test_expired_claim_blocks():
    old = claim(expires="2026-01-01")
    assert "claim_expired" in codes("Rates from 8.99% APR.", claims=[old])


def test_claim_disclosure_has_to_travel_with_it():
    c = claim(disclosure="Subject to credit approval.")
    assert "claim_disclosure" in codes("Rates from 8.99% APR.", claims=[c])
    assert "claim_disclosure" not in codes("Rates from 8.99% APR. Subject to credit approval.", claims=[c])


def test_edited_claim_counts_as_new():
    marked = rules.mark_sentences("Rates from 6.99% APR.", [claim()], "personal_loan", TODAY)
    assert marked[0][1] == "new"


def test_extra_number_next_to_approved_claim_is_new():
    marked = rules.mark_sentences("Rates from 8.99% APR and $0 fees.", [claim()], "personal_loan", TODAY)
    assert marked[0][1] == "new"


def test_clean_reuse_scores_zero():
    body = "Rates from 8.99% APR."
    marked = rules.mark_sentences(body, [claim()], "personal_loan", TODAY)
    found = rules.check(body, "personal_loan", "email", [claim()], TODAY)
    assert rules.risk_score(found, marked, "email", "personal_loan") == 0


def test_claim_does_not_match_inside_a_bigger_number():
    c = claim(text="8.99% APR")
    assert rules.match_claims("Now 18.99% APR.", [c], "personal_loan", TODAY) == []


def test_tacking_words_onto_a_claim_makes_it_new():
    marked = rules.mark_sentences("Rates from 8.99% APR for everybody.", [claim()], "personal_loan", TODAY)
    assert marked[0][1] == "new"
