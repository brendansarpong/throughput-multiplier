import csv
import difflib
import io
import os
import secrets
from datetime import date

from flask import Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for

import db
import rules
from seed import seed
from words import t

PRODUCTS = ["personal_loan", "credit_card", "mortgage"]
CHANNELS = ["email", "social", "landing_page", "paid_search", "affiliate"]


def create_app(db_path=None):
    app = Flask(__name__)
    app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(16)
    path = db_path or os.environ.get("DB_PATH", "throughput.db")
    db.setup(path)
    seed(path)

    def conn():
        if "db" not in g:
            g.db = db.connect(path)
        return g.db

    @app.teardown_appcontext
    def close(_):
        c = g.pop("db", None)
        if c:
            c.close()

    @app.before_request
    def csrf():
        if "token" not in session:
            session["token"] = secrets.token_hex(16)
        if request.method == "POST" and request.form.get("token") != session["token"]:
            abort(400)

    app.jinja_env.globals.update(t=t, PRODUCTS=PRODUCTS, CHANNELS=CHANNELS)

    def field(name, limit=200):
        return request.form.get(name, "").strip()[:limit]

    def all_claims():
        return conn().execute("select * from claims order by product, id").fetchall()

    def get_asset(asset_id):
        row = conn().execute("select * from assets where id = ?", (asset_id,)).fetchone()
        if not row:
            abort(404)
        return row

    def body_of(asset_id, num):
        row = conn().execute("select body from versions where asset_id = ? and num = ?", (asset_id, num)).fetchone()
        return row["body"] if row else ""

    def review_of(asset, claims=None):
        claims = claims if claims is not None else all_claims()
        body = body_of(asset["id"], asset["version"])
        found = rules.check(body, asset["product"], asset["channel"], claims)
        marked = rules.mark_sentences(body, claims, asset["product"])
        score = rules.risk_score(found, marked, asset["channel"], asset["product"])
        return body, found, marked, score

    def back(asset_id, problem=None):
        if problem:
            flash(problem)
        return redirect(url_for("asset", asset_id=asset_id))

    @app.get("/")
    def queue():
        claims = all_claims()
        rows = []
        for a in conn().execute("select * from assets order by updated").fetchall():
            _, found, marked, score = review_of(a, claims)
            rows.append({**dict(a), "score": score, "new": sum(k == "new" for _, k in marked), "flags": len(found)})
        waiting = [r for r in rows if r["status"] == "in_review"]
        fast = [r for r in waiting if r["score"] == 0]
        full = sorted((r for r in waiting if r["score"]), key=lambda r: r["score"])
        lanes = [("lane_fast", fast), ("lane_full", full)]
        others = [r for r in rows if r["status"] != "in_review"]
        return render_template("queue.html", lanes=lanes, others=others)

    @app.route("/assets/new", methods=["GET", "POST"])
    def new_asset():
        if request.method == "POST":
            title, owner, body = field("title"), field("owner", 60), field("body", 5000)
            product, channel = field("product"), field("channel")
            if not (title and owner and body) or product not in PRODUCTS or channel not in CHANNELS:
                flash("error_missing_fields")
                return render_template("new.html", claims=all_claims()), 400
            c = conn()
            cur = c.execute(
                "insert into assets (title, product, channel, owner, updated) values (?,?,?,?,?)",
                (title, product, channel, owner, db.now()),
            )
            c.execute("insert into versions values (?,?,?,?)", (cur.lastrowid, 1, body, db.now()))
            db.log(c, owner, "created", cur.lastrowid, 1)
            c.commit()
            return redirect(url_for("asset", asset_id=cur.lastrowid))
        return render_template("new.html", claims=all_claims())

    @app.get("/assets/<int:asset_id>")
    def asset(asset_id):
        a = get_asset(asset_id)
        claims = all_claims()
        body, found, marked, score = review_of(a, claims)
        c = conn()
        last = c.execute(
            "select version from events where asset_id = ? and action in ('approved','changes_requested') "
            "and version < ? order by id desc limit 1",
            (asset_id, a["version"]),
        ).fetchone()
        changes = []
        if last:
            old = rules.sentences(body_of(asset_id, last["version"]))
            new = rules.sentences(body)
            changes = [line for line in difflib.ndiff(old, new) if line[0] in "+-"]
        return render_template(
            "asset.html",
            asset=a,
            body=body,
            findings=found,
            marked=marked,
            blocked=any(f["level"] == "block" for f in found),
            changes=changes,
            compared_to=last["version"] if last else None,
            claims=[x for x in claims if x["product"] == a["product"] and not rules.is_expired(x)],
            affiliates=c.execute("select * from affiliates order by name").fetchall(),
            placements=c.execute(
                "select p.*, f.name from placements p join affiliates f on f.id = p.affiliate_id "
                "where asset_id = ? and removed = 0",
                (asset_id,),
            ).fetchall(),
            events=c.execute("select * from events where asset_id = ? order by id desc", (asset_id,)).fetchall(),
        )

    @app.post("/assets/<int:asset_id>/save")
    def save(asset_id):
        a = get_asset(asset_id)
        body, who = field("body", 5000), field("who", 60)
        if not (body and who):
            return back(asset_id, "error_missing_fields")
        if body == body_of(asset_id, a["version"]):
            return back(asset_id)
        num = a["version"] + 1
        c = conn()
        c.execute("insert into versions values (?,?,?,?)", (asset_id, num, body, db.now()))
        c.execute("update assets set version = ?, status = 'draft', updated = ? where id = ?", (num, db.now(), asset_id))
        db.log(c, who, "edited", asset_id, num)
        c.commit()
        return back(asset_id)

    @app.post("/assets/<int:asset_id>/submit")
    def submit(asset_id):
        a = get_asset(asset_id)
        if a["status"] != "draft":
            return back(asset_id, "error_wrong_status")
        _, found, _, _ = review_of(a)
        if any(f["level"] == "block" for f in found):
            return back(asset_id, "error_blocked")
        c = conn()
        c.execute("update assets set status = 'in_review', updated = ? where id = ?", (db.now(), asset_id))
        db.log(c, a["owner"], "submitted", asset_id, a["version"])
        c.commit()
        return back(asset_id)

    @app.post("/assets/<int:asset_id>/decide")
    def decide(asset_id):
        a = get_asset(asset_id)
        who, note, verdict = field("who", 60), field("note", 1000), field("verdict")
        if a["status"] != "in_review" or request.form.get("version") != str(a["version"]):
            return back(asset_id, "error_wrong_status")
        if not who or verdict not in ("approved", "changes_requested"):
            return back(asset_id, "error_missing_fields")
        if who.lower() == a["owner"].lower():
            return back(asset_id, "error_own_work")
        if verdict == "changes_requested" and not note:
            return back(asset_id, "error_note_needed")
        if verdict == "approved" and any(f["level"] == "block" for f in review_of(a)[1]):
            return back(asset_id, "error_blocked")
        status = "approved" if verdict == "approved" else "draft"
        c = conn()
        c.execute("update assets set status = ?, updated = ? where id = ?", (status, db.now(), asset_id))
        db.log(c, who, verdict, asset_id, a["version"], note)
        c.commit()
        return back(asset_id)

    @app.post("/assets/<int:asset_id>/placements")
    def place(asset_id):
        a = get_asset(asset_id)
        url, who = field("url", 500), field("who", 60)
        c = conn()
        partner = c.execute("select id from affiliates where id = ?", (field("affiliate"),)).fetchone()
        if a["status"] != "approved" or a["channel"] != "affiliate":
            return back(asset_id, "error_wrong_status")
        if not (partner and who and url.startswith(("https://", "http://"))):
            return back(asset_id, "error_bad_placement")
        c.execute(
            "insert into placements (asset_id, version, affiliate_id, url) values (?,?,?,?)",
            (asset_id, a["version"], partner["id"], url),
        )
        db.log(c, who, "placed", asset_id, a["version"], url)
        c.commit()
        return back(asset_id)

    @app.post("/placements/<int:placement_id>/remove")
    def unplace(placement_id):
        c = conn()
        p = c.execute("select * from placements where id = ? and removed = 0", (placement_id,)).fetchone()
        if not p:
            abort(404)
        who = field("who", 60)
        if not who:
            return back(p["asset_id"], "error_missing_fields")
        c.execute("update placements set removed = 1 where id = ?", (placement_id,))
        db.log(c, who, "removed", p["asset_id"], p["version"], p["url"])
        c.commit()
        return back(p["asset_id"])

    @app.route("/claims", methods=["GET", "POST"])
    def claims_page():
        if request.method == "POST":
            text, who, product = field("text", 500), field("who", 60), field("product")
            expires = field("expires", 10)
            try:
                if expires:
                    date.fromisoformat(expires)
            except ValueError:
                flash("error_bad_date")
                return redirect(url_for("claims_page"))
            if not (text and who) or product not in PRODUCTS:
                flash("error_missing_fields")
                return redirect(url_for("claims_page"))
            c = conn()
            c.execute(
                "insert into claims (product, text, disclosure, expires) values (?,?,?,?)",
                (product, text, field("disclosure", 1000), expires),
            )
            db.log(c, who, "claim_added", note=text)
            c.commit()
            return redirect(url_for("claims_page"))
        rows = [{**dict(x), "expired": rules.is_expired(x)} for x in all_claims()]
        return render_template("claims.html", claims=rows)

    @app.get("/claims/<int:claim_id>")
    def claim(claim_id):
        c = conn()
        row = c.execute("select * from claims where id = ?", (claim_id,)).fetchone()
        if not row:
            abort(404)
        needle = rules.flat(row["text"])
        assets = [
            a
            for a in c.execute("select * from assets where product = ?", (row["product"],))
            if needle in rules.flat(body_of(a["id"], a["version"]))
        ]
        live = c.execute(
            "select p.url, p.asset_id, f.name, a.title, v.body from placements p "
            "join affiliates f on f.id = p.affiliate_id join assets a on a.id = p.asset_id "
            "join versions v on v.asset_id = p.asset_id and v.num = p.version "
            "where p.removed = 0 and a.product = ?",
            (row["product"],),
        ).fetchall()
        live = [p for p in live if needle in rules.flat(p["body"])]
        return render_template("claim.html", claim=row, expired=rules.is_expired(row), assets=assets, live=live)

    @app.post("/claims/<int:claim_id>/retire")
    def retire(claim_id):
        who = field("who", 60)
        if not who:
            flash("error_missing_fields")
            return redirect(url_for("claim", claim_id=claim_id))
        c = conn()
        row = c.execute("select text from claims where id = ? and retired = 0", (claim_id,)).fetchone()
        if not row:
            abort(404)
        c.execute("update claims set retired = 1 where id = ?", (claim_id,))
        db.log(c, who, "claim_retired", note=row["text"])
        c.commit()
        return redirect(url_for("claim", claim_id=claim_id))

    @app.route("/affiliates", methods=["GET", "POST"])
    def affiliates():
        c = conn()
        if request.method == "POST":
            name = field("name", 100)
            if name:
                c.execute("insert or ignore into affiliates (name) values (?)", (name,))
                c.commit()
            else:
                flash("error_missing_fields")
            return redirect(url_for("affiliates"))
        rows = c.execute(
            "select f.name, count(p.id) as live from affiliates f "
            "left join placements p on p.affiliate_id = f.id and p.removed = 0 "
            "group by f.id order by f.name"
        ).fetchall()
        return render_template("affiliates.html", affiliates=rows)

    def history_rows():
        return conn().execute(
            "select e.*, a.title from events e left join assets a on a.id = e.asset_id order by e.id desc"
        ).fetchall()

    @app.get("/history")
    def history():
        return render_template("history.html", events=history_rows())

    @app.get("/history.csv")
    def history_csv():
        def safe(value):
            value = "" if value is None else str(value)
            return "'" + value if value.startswith(("=", "+", "-", "@")) else value

        out = io.StringIO()
        writer = csv.writer(out)
        cols = ["at", "who", "action", "title", "version", "note"]
        writer.writerow(cols)
        for row in history_rows():
            writer.writerow([safe(row[k]) for k in cols])
        return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=history.csv"})

    @app.errorhandler(404)
    @app.errorhandler(400)
    def oops(err):
        return render_template("error.html", code=err.code), err.code

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
