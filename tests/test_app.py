import re

import pytest

import words
from app import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(words, "words", {})
    monkeypatch.setattr("seed.words", {})
    return create_app(str(tmp_path / "t.db")).test_client()


def post(client, path, **data):
    client.get("/")
    with client.session_transaction() as s:
        data["token"] = s["token"]
    return client.post(path, data=data, follow_redirects=True)


def make(client, body="Rates from 8.99% APR.", channel="affiliate"):
    r = post(client, "/assets/new", title="x", owner="mia", product="personal_loan", channel=channel, body=body)
    return int(re.search(r"/assets/(\d+)/save", r.text).group(1))


def test_post_without_token_is_rejected(client):
    assert client.post("/affiliates", data={"name": "a"}).status_code == 400


def test_blocked_asset_cannot_be_submitted(client):
    i = make(client, "Guaranteed approval. We may earn a commission.")
    assert "[error_blocked]" in post(client, f"/assets/{i}/submit").text


def test_full_round_trip_and_recall(client):
    post(client, "/claims", text="Rates from 8.99% APR.", product="personal_loan", who="dana")
    post(client, "/affiliates", name="RateSite")
    i = make(client, "Rates from 8.99% APR. We may earn a commission.")
    post(client, f"/assets/{i}/submit")

    own = post(client, f"/assets/{i}/decide", who="Mia", verdict="approved", version="1")
    assert "[error_own_work]" in own.text

    post(client, f"/assets/{i}/decide", who="dana", verdict="approved", version="1")
    post(client, f"/assets/{i}/placements", affiliate="1", who="mia", url="https://ratesite.example/loans")
    assert "ratesite.example" in client.get("/claims/1").text

    post(client, f"/assets/{i}/save", who="mia", body="Rates from 7.99% APR. We may earn a commission.")
    assert "[placement_old]" in client.get(f"/assets/{i}").text
    assert "ratesite.example" in client.get("/claims/1").text


def test_claim_retired_during_review_stops_approval(client):
    post(client, "/claims", text="Rates from 8.99% APR.", product="personal_loan", who="dana")
    i = make(client, channel="email")
    post(client, f"/assets/{i}/submit")
    post(client, "/claims/1/retire", who="dana")
    r = post(client, f"/assets/{i}/decide", who="dana", verdict="approved", version="1")
    assert "[error_blocked]" in r.text


def test_javascript_links_are_refused(client):
    post(client, "/affiliates", name="RateSite")
    i = make(client, "We may earn a commission.")
    post(client, f"/assets/{i}/submit")
    post(client, f"/assets/{i}/decide", who="dana", verdict="approved", version="1")
    r = post(client, f"/assets/{i}/placements", affiliate="1", who="mia", url="javascript:alert(1)")
    assert "[error_bad_placement]" in r.text


def test_csv_export_neutralises_formulas(client):
    post(client, "/claims", text="=HYPERLINK(1)", product="mortgage", who="dana")
    assert "'=HYPERLINK(1)" in client.get("/history.csv").text
