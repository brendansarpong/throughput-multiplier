import csv

from words import SHEET

ROWS = []


def add(where, pairs):
    for key, hint in pairs:
        ROWS.append((key, where, hint))


add("Every page", [("app_name", "product name"), ("empty_list", "shown when a list has nothing in it")])
add("Top navigation", [(f"nav_{k}", f"link to {v}") for k, v in [("queue", "review queue"), ("new", "new submission"), ("claims", "claim library"), ("affiliates", "affiliates"), ("history", "audit history")]])
add("Queue page", [("queue_title", "page heading"), ("lane_fast", "items with no new claims and no warnings"), ("lane_full", "items needing real review"), ("queue_others", "drafts and approved items")])
add("Table column", [(f"col_{k}", v) for k, v in [("title", "asset name"), ("product", "loan, card or mortgage"), ("channel", "where it runs"), ("status", "status"), ("new", "count of unapproved claims"), ("flags", "count of rule findings"), ("updated", "last change time"), ("version", "version number"), ("claim", "claim wording"), ("expires", "expiry date"), ("live", "count of live placements"), ("when", "time"), ("who", "person"), ("action", "what happened"), ("note", "comment")]])
add("Dropdown option", [("product_personal_loan", "product"), ("product_credit_card", "product"), ("product_mortgage", "mortgage prequalification")] + [(f"channel_{c}", "channel") for c in ["email", "social", "landing_page", "paid_search", "affiliate"]])
add("Status", [("status_draft", "not yet sent, or sent back"), ("status_in_review", "waiting on a reviewer"), ("status_approved", "cleared to publish"), ("claim_active", "claim can be used"), ("claim_expired", "claim expired or retired")])
add("Form label", [(f"field_{k}", v) for k, v in [("title", "asset name"), ("owner", "marketer's name"), ("product", "product"), ("channel", "channel"), ("body", "the ad copy"), ("your_name", "person doing the action"), ("reviewer", "compliance reviewer's name"), ("note", "reviewer comment"), ("affiliate", "affiliate partner"), ("url", "page where the ad is live"), ("disclosure", "text that must appear with the claim")]])
add("Button", [(f"button_{k}", v) for k, v in [("check", "save draft and run checks"), ("save", "save a new version"), ("submit", "send to compliance"), ("approve", "approve"), ("changes", "send back"), ("place", "record where it is live"), ("remove", "mark as taken down"), ("add_claim", "approve a new claim"), ("retire", "stop a claim being used"), ("add_affiliate", "add a partner")]])
add("Asset page", [("new_title", "heading on the new submission page"), ("approved_claims", "heading above reusable claims"), ("legend_approved", "green underline"), ("legend_new", "yellow highlight"), ("legend_disclosure", "dotted underline"), ("changes_since", "heading, a version number follows it"), ("edit_heading", "opens the editor"), ("findings_heading", "heading above rule results"), ("findings_none", "no problems found"), ("level_block", "one word: must fix"), ("level_warn", "one word: reviewer should look"), ("placements_heading", "where it is live"), ("placement_old", "affiliate is running an older version")])
add("Other pages", [("claims_title", "claim library heading"), ("claims_add", "heading above the add form"), ("recall_live", "affiliate pages using this claim"), ("recall_assets", "assets using this claim"), ("affiliates_title", "heading"), ("history_title", "heading"), ("history_download", "link that downloads a CSV"), ("error_page", "page not found, or form expired")])
add("Rule message", [(f"rule_{k}", v) for k, v in [
    ("trigger_needs_apr", "loan ad states payment, term, down payment or finance charge but no APR"),
    ("trigger_needs_term", "same kind of ad but no repayment period"),
    ("card_needs_apr", "card ad mentions a fee or percentage but no APR"),
    ("card_needs_annual_fee", "card ad mentions a fee or percentage but not the annual fee"),
    ("rate_not_apr", "a rate is stated without calling it APR"),
    ("guaranteed", "promises guaranteed approval"), ("no_credit_check", "says no credit check"),
    ("preapproved", "says preapproved, needs a basis"), ("risk_free", "says risk free"),
    ("government", "implies government backing"), ("prequal_promise", "prequalify with no 'not a commitment' wording"),
    ("affiliate_disclosure", "affiliate ad does not say it is paid"), ("nmls_missing", "mortgage ad with no NMLS ID"),
    ("equal_housing", "mortgage ad with no equal housing statement"),
    ("claim_expired", "uses an expired claim"), ("claim_disclosure", "claim used without its required text")]])
add("Error message", [(f"error_{k}", v) for k, v in [("missing_fields", "something required is empty"), ("wrong_status", "item changed or is not at that step"), ("blocked", "must-fix problems remain"), ("own_work", "cannot approve your own submission"), ("note_needed", "sending back needs a comment"), ("bad_placement", "needs a partner, your name and a web address"), ("bad_date", "date not valid")]])
add("History action", [(f"action_{k}", "past tense") for k in ["created", "edited", "submitted", "approved", "changes_requested", "placed", "removed", "claim_added", "claim_retired"]])
add("Sample data", [
    ("sample_owner", "fictional marketer's first name"),
    ("sample_affiliate_name", "fictional affiliate site"),
    ("sample_loan_claim", "one loan claim with an APR range, one sentence"),
    ("sample_loan_disclosure", "text that must go with it"),
    ("sample_card_claim", "one card claim mentioning APR and annual fee"),
    ("sample_card_disclosure", "text that must go with it"),
    ("sample_mortgage_claim", "one prequalification claim"),
    ("sample_mortgage_disclosure", "include: not a commitment"),
    ("sample_ad1_title", "loan email name"),
    ("sample_ad1_body", "copy your loan claim and disclosure exactly, add no other numbers (lands in fast lane)"),
    ("sample_ad2_title", "affiliate card post name"),
    ("sample_ad2_body", "say it is paid, use card claim and disclosure, add one new number claim (lands in full review)"),
    ("sample_ad3_title", "mortgage page name"),
    ("sample_ad3_body", "include the word guaranteed approval (stays a blocked draft)"),
])

if __name__ == "__main__":
    old = {}
    if SHEET.exists():
        with open(SHEET, encoding="utf-8-sig") as fh:
            old = {r["key"]: r for r in csv.DictReader(fh)}
    with open(SHEET, "w", newline="", encoding="utf-8-sig") as fh:
        out = csv.writer(fh)
        out.writerow(["key", "where_it_shows", "what_it_needs_to_say", "my_draft", "your_text"])
        for key, where, hint in ROWS:
            kept = old.get(key, {})
            out.writerow([key, where, hint, kept.get("my_draft", ""), kept.get("your_text", "")])
    print(len(ROWS))
