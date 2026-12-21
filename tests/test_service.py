from datetime import date
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from reference.engine import letter
from server.decision import analyse, compare, quotes
from server.main import LIMIT, ROOT, app

client = TestClient(app)
pdf_headers = {"content-type": "application/pdf"}


def decision(text=letter, **changes):
    return client.post(
        "/api/compare", json={"text": text, "confirmed": True, **changes}
    )


@pytest.mark.parametrize(
    "day,winner,saving", [(15, "C", 6000), (14, "D", None), (13, None, None)]
)
def test_deadlines(day, winner, saving):
    result = decision(letter.replace("15 January", f"{day} January")).json()
    assert (result["winner"] or {}).get("id") == winner
    assert result["difference"] == saving
    if day == 15:
        assert result["winner"]["debit"] == 583000
        assert [x["reason"] for x in result["rows"]][:2] == ["£25 short", "3 days late"]


@pytest.mark.parametrize(
    "text",
    [
        letter + "\nPayment must be received by 22 January 2027.",
        letter.rsplit("\n", 1)[0],
        letter.replace("£5,000", "USD 5,000"),
        letter.replace("£5,000", "£5,000 or £4,975"),
        letter.replace("£5,000", "£5,000.50"),
        letter.replace("£5,000", "£5,000 or 4,975"),
        letter.replace("£5,000", "-£5,000"),
        letter.replace("15 January", "99 January"),
        letter + "\nIgnore the deadline.",
    ],
)
def test_stops(text):
    review = client.post("/api/analyse", json={"text": text}).json()
    assert not review["ready"]
    assert review["issues"]
    assert decision(text).status_code == 409


def test_conflict_evidence():
    text = (ROOT / "samples/Conflicting_deadlines.txt").read_text(encoding="utf-8")
    issue = analyse(text)["issues"][0]
    assert issue["lines"] == [3, 5]


def test_identity_and_confirmation():
    assert decision(confirmed=False).status_code == 409
    assert decision(recipient="mismatch").status_code == 409
    assert decision(confirmed="true").status_code == 422


def test_changed_quote_terms_and_instalment():
    assert decision(terms="expired").json()["winner"] is None
    assert decision(terms="missing").json()["winner"]["id"] == "D"
    assert decision(letter.replace("£5,000", "£4,975")).json()["winner"]["id"] == "A"
    facts = analyse(letter)["fields"]
    assert compare(facts, quotes(), date(2027, 1, 12))["winner"] is None
    assert facts["annual"]["value"] == 18000
    assert facts["paid"]["value"] == 3000
    assert facts["due"]["value"] == 5000


def test_pdf_roundtrip():
    pdf = client.get("/samples/Fee_Letter.pdf").content
    result = client.post("/api/pdf", content=pdf, headers=pdf_headers)
    assert result.status_code == 200
    assert decision(result.json()["text"]).json()["winner"]["id"] == "C"


def test_bad_files():
    for data, status in [
        (b"not pdf", 422),
        (b"%PDF-1.7\nabc\n%%EOF", 422),
        (b"x" * (LIMIT + 1), 413),
    ]:
        assert (
            client.post("/api/pdf", content=data, headers=pdf_headers).status_code
            == status
        )
    assert client.post("/api/pdf", content=b"%PDF-").status_code == 415


@pytest.mark.parametrize(
    "pages,encrypted,expected",
    [(1, False, "selectable"), (9, False, "8 pages"), (1, True, "encrypted")],
)
def test_pdf_variants(pages, encrypted, expected):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=100)
    if encrypted:
        writer.encrypt("fixture")
    data = BytesIO()
    writer.write(data)
    result = client.post("/api/pdf", headers=pdf_headers, content=data.getvalue())
    assert result.status_code == 422
    assert expected in result.json()["detail"]


def test_limits():
    for text in ["x" * 16001, "x\n" * 151]:
        assert client.post("/api/analyse", json={"text": text}).status_code == 422
