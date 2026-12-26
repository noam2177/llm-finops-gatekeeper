"""Demo server contract. The model is always faked here. Uploads stay in memory."""

from __future__ import annotations

import base64
import json

import pytest
from fastapi.testclient import TestClient

from gatekeeper import cv
from gatekeeper.app import app
from gatekeeper.cv_samples import STORIES, build
from tests.test_cv import CLEAN_OK

client = TestClient(app)
JOB = "Junior Data Analyst\nPython, SQL and Kafka. At least 2 years."
JOB_REPLY = {
    "title": "Junior Data Analyst",
    "skills": ["Python", "SQL", "Kafka"],
    "min_years": 2,
    "years_quote": "At least 2 years.",
}


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[list[dict]]:
    calls: list[list[dict]] = []

    def fake(kind: str, content: list[dict], system: str = cv.PROMPT) -> cv.Reply:
        calls.append(content)
        text = CLEAN_OK if system == cv.PROMPT else json.dumps(JOB_REPLY)
        return cv.Reply(text=text, prompt_tokens=10, completion_tokens=4)

    monkeypatch.setattr(cv, "call_model", fake)
    return calls


def _upload(pdf: bytes, **data: str):
    return client.post("/api/run", data=data, files={"candidate": ("cv.pdf", pdf)})


def test_home_page_never_builds_html_from_data() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "innerHTML" not in response.text


def test_screen_keeps_the_three_steps_and_the_filters() -> None:
    html = client.get("/").text
    for text in (
        "לפני הגשה",
        "קורות החיים שלי",
        "רק ההבדלים",
        "לבדיקת אדם",
        "הקובץ והמשרה שלי",
        "איך זה נבדק",
        "פסקת פנייה",
        "על הפרויקט",
        "למגייס, 30 שניות",
        "לחץ על דנה",
        "מה לעשות",
        "מה רואים",
    ):
        assert text in html
    assert 'id="about"' in html
    assert "<dialog" in html
    assert html.count("<h1") == 1
    assert 'dir="rtl"' in html
    assert '$("go").disabled' in html
    assert html.count('fetch("/api/samples")') == 1
    assert 'id="impact"' in html
    assert 'id="without"' in html and 'id="ours"' in html
    assert "מועמד ומשרה שלי" not in html
    assert "עומד בדרישות" not in html


def test_sample_pdf_opens() -> None:
    assert client.get("/api/packet/clean").content.startswith(b"%PDF")
    assert client.get("/api/packet/nope").status_code == 404


def test_samples_need_no_model(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("samples are recorded")

    monkeypatch.setattr(cv, "call_model", refuse)
    body = client.get("/api/samples").json()
    assert [story["id"] for story in body["stories"]] == list(STORIES)
    assert all(story["comparison"]["rows"] for story in body["stories"])
    dana = next(story for story in body["stories"] if story["id"] == "dana")
    omri = next(story for story in body["stories"] if story["id"] == "omri")
    assert "2" in dana["impact"] and "3" in dana["impact"]
    assert "פייפליין רגיל" in dana["impact"]
    assert "עברו לבדיקה" in omri["impact"] and "נחסמו" not in omri["impact"]


def test_upload_shows_a_requirement_the_candidate_lacks(sent: list) -> None:
    response = _upload(build("clean"), job_text=JOB)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    rows = {row["label"]: row["ours"] for row in response.json()["comparison"]["rows"]}
    assert rows["SQL"] == "proven" and rows["Kafka"] == "missing"


def test_upload_never_sends_contact_details(sent: list) -> None:
    _upload(build("clean"), job_text=JOB + "\nhr@example.com 050-555-0199")
    assert len(sent) == 3
    text = json.dumps(sent)
    for secret in ("dana@example.com", "050-555-0101", "hr@example.com", "050-555-0199"):
        assert secret not in text
    masked = cv.read_pages(build("clean"), mask=True, force_vlm=True)[0].png
    assert base64.b64encode(masked).decode() in text


def test_a_scan_is_not_sent(sent: list) -> None:
    body = _upload(build("scanned"), job_text=JOB).json()
    assert len(sent) == 1  # the job only
    assert body["comparison"]["ours"] == "person"


def test_job_can_be_a_pdf(sent: list) -> None:
    files = {"candidate": ("cv.pdf", build("clean")), "job": ("job.pdf", build("overlap"))}
    assert client.post("/api/run", files=files).status_code == 200


def test_scanned_job_asks_for_text(sent: list) -> None:
    files = {"candidate": ("cv.pdf", build("clean")), "job": ("job.pdf", build("scanned"))}
    response = client.post("/api/run", files=files)
    assert response.status_code == 400 and "להדביק" in response.json()["detail"]


def test_bad_uploads_are_refused(sent: list) -> None:
    assert _upload(b"hello", job_text=JOB).status_code == 400
    assert _upload(b"0" * (cv.MAX_BYTES + 1), job_text=JOB).status_code == 413
    assert _upload(build("clean")).status_code == 400
    assert client.post("/api/run", data={"job_text": JOB}).status_code == 400
    assert sent == []


def test_model_failure_is_said_out_loud(monkeypatch: pytest.MonkeyPatch) -> None:
    def down(*_args: object, **_kwargs: object) -> None:
        raise cv.ModelError("timeout")

    monkeypatch.setattr(cv, "call_model", down)
    response = _upload(build("clean"), job_text=JOB)
    assert response.status_code == 502 and "AI" in response.json()["detail"]
