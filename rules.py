import re
from datetime import date

APR = re.compile(r"\bAPR\b|annual percentage rate", re.I)
PERCENT = re.compile(r"\d+(\.\d+)?\s?%")
PAYMENT = re.compile(r"\$\s?[\d,]+(\.\d\d)?\s*(/|a |per |each )\s*(month|mo\b|week)|payments? (of|as low as) \$", re.I)
TERM = re.compile(r"\b\d+[\s-]*(months?|years?|payments)\b", re.I)
DOWN = re.compile(r"(\d+\s?%|\$\s?[\d,]+)\s+down\b", re.I)
FINANCE = re.compile(r"\$\s?[\d,]+\s+(in )?(interest|finance charge)", re.I)
FEE = re.compile(r"\bannual fee\b|\$\s?\d+\s+(\w+\s)?fee\b", re.I)
PAID = re.compile(r"compensat|commission|paid partner|sponsored|advertis|affiliate|we may (earn|be paid)", re.I)
NOT_A_PROMISE = re.compile(r"not (a )?(guarantee|commitment|approval|offer to lend)|subject to (credit )?(approval|review)", re.I)

BANNED = [
    ("guaranteed", "block", re.compile(r"guaranteed (approval|loan|rate)|approval (is )?guaranteed|everyone (is )?approved", re.I)),
    ("no_credit_check", "block", re.compile(r"no credit check", re.I)),
    ("preapproved", "warn", re.compile(r"pre-?approved", re.I)),
    ("risk_free", "warn", re.compile(r"risk[- ]free|no risk", re.I)),
    ("government", "warn", re.compile(r"government (program|approved|backed)|federal program", re.I)),
]


def finding(code, level, excerpt=""):
    return {"code": code, "level": level, "excerpt": excerpt}


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    return [p.strip() for p in parts if p.strip()]


def flat(text):
    return " ".join((text or "").lower().split()).rstrip(".!?")


def contains(hay, needle):
    return bool(re.search(r"(?<![\w.$])" + re.escape(needle) + r"(?![\w%])", hay))


def has_number_claim(sentence):
    return bool(re.search(r"[$%]|\d", sentence) or re.search(r"\b(no|zero) (\w+ )?fees?\b|\blowest\b|\bbest\b|\binstant", sentence, re.I))


def is_expired(claim, today=None):
    today = today or date.today()
    if claim["retired"]:
        return True
    return bool(claim["expires"]) and date.fromisoformat(claim["expires"]) < today


def match_claims(body, claims, product, today=None):
    text = flat(body)
    used = []
    for c in claims:
        if c["product"] == product and flat(c["text"]) and contains(text, flat(c["text"])):
            used.append({**dict(c), "expired": is_expired(c, today)})
    return used


def mark_sentences(body, claims, product, today=None):
    used = match_claims(body, claims, product, today)
    allowed = [flat(part) for c in used if not c["expired"] for part in sentences(c["text"])]
    disclosures = [flat(c["disclosure"]) for c in used if c["disclosure"]]
    marked = []
    for s in sentences(body):
        f = flat(s)
        leftover = f
        for a in allowed:
            if contains(leftover, a):
                leftover = leftover.replace(a, "")
        if leftover != f:
            kind = "new" if leftover.strip(" ,;:.!?*") else "approved"
        elif any(f in d for d in disclosures):
            kind = "disclosure"
        elif has_number_claim(s):
            kind = "new"
        else:
            kind = "plain"
        marked.append((s, kind))
    return marked


def check(body, product, channel, claims, today=None):
    out = []
    body = body or ""
    has_apr = bool(APR.search(body))

    if product in ("personal_loan", "mortgage"):
        trigger = None
        for pattern in (PAYMENT, TERM, DOWN, FINANCE):
            trigger = trigger or pattern.search(body)
        if trigger:
            if not has_apr:
                out.append(finding("trigger_needs_apr", "block", trigger.group(0)))
            if not TERM.search(body):
                out.append(finding("trigger_needs_term", "block", trigger.group(0)))
    else:
        trigger = FEE.search(body) or PERCENT.search(body)
        if trigger:
            if not has_apr:
                out.append(finding("card_needs_apr", "block", trigger.group(0)))
            if not re.search(r"annual fee", body, re.I):
                out.append(finding("card_needs_annual_fee", "block", trigger.group(0)))

    rate = PERCENT.search(body)
    if rate and re.search(r"\brates?\b|\binterest\b", body, re.I) and not has_apr:
        out.append(finding("rate_not_apr", "block", rate.group(0)))

    for code, level, pattern in BANNED:
        hit = pattern.search(body)
        if hit:
            out.append(finding(code, level, hit.group(0)))

    preq = re.search(r"pre-?qualif\w*", body, re.I)
    if preq and not NOT_A_PROMISE.search(body):
        out.append(finding("prequal_promise", "warn", preq.group(0)))

    if channel == "affiliate" and not PAID.search(body):
        out.append(finding("affiliate_disclosure", "block"))

    if product == "mortgage":
        if not re.search(r"NMLS", body):
            out.append(finding("nmls_missing", "warn"))
        if not re.search(r"equal housing", body, re.I):
            out.append(finding("equal_housing", "warn"))

    for c in match_claims(body, claims, product, today):
        if c["expired"]:
            out.append(finding("claim_expired", "block", c["text"]))
        elif c["disclosure"] and flat(c["disclosure"]) not in flat(body):
            out.append(finding("claim_disclosure", "block", c["text"]))

    return out


def risk_score(findings, marked, channel, product):
    score = 3 * sum(1 for _, kind in marked if kind == "new")
    score += 2 * sum(1 for f in findings if f["level"] == "warn")
    score += 10 * sum(1 for f in findings if f["level"] == "block")
    if score and channel == "affiliate":
        score += 1
    if score and product == "mortgage":
        score += 1
    return score
