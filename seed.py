from datetime import date

import db
import rules
from words import words


def add_claim(conn, product, key):
    text = words.get(f"sample_{key}_claim")
    if not text:
        return
    conn.execute(
        "insert into claims (product, text, disclosure) values (?,?,?)",
        (product, text, words.get(f"sample_{key}_disclosure", "")),
    )


def seed(path):
    conn = db.connect(path)
    if conn.execute("select count(*) from claims").fetchone()[0] or conn.execute("select count(*) from assets").fetchone()[0]:
        conn.close()
        return

    add_claim(conn, "personal_loan", "loan")
    add_claim(conn, "credit_card", "card")
    add_claim(conn, "mortgage", "mortgage")

    if words.get("sample_affiliate_name"):
        conn.execute("insert into affiliates (name) values (?)", (words["sample_affiliate_name"],))

    claims = conn.execute("select * from claims").fetchall()
    samples = [("ad1", "personal_loan", "email"), ("ad2", "credit_card", "affiliate"), ("ad3", "mortgage", "landing_page")]
    for key, product, channel in samples:
        title = words.get(f"sample_{key}_title")
        body = words.get(f"sample_{key}_body")
        if not (title and body):
            continue
        blocked = any(f["level"] == "block" for f in rules.check(body, product, channel, claims, date.today()))
        cur = conn.execute(
            "insert into assets (title, product, channel, owner, status, updated) values (?,?,?,?,?,?)",
            (title, product, channel, words.get("sample_owner") or "demo", "draft" if blocked else "in_review", db.now()),
        )
        conn.execute("insert into versions values (?,?,?,?)", (cur.lastrowid, 1, body, db.now()))
    conn.commit()
    conn.close()
