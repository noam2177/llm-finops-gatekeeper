"""The checks that are not AI: the eye, negation, scans, and the job requirements."""

from __future__ import annotations

import json

import pymupdf
import pytest

from gatekeeper.cv import ModelError, Page, Reply, check, read_job, read_pages, run
from gatekeeper.cv_samples import build
from tests.test_cv import CLEAN_OK, JD, MODEL_JD, TODAY, FakeModel, answer, job, skill


def _first(packet: str, claim: dict) -> dict:
    return check(answer([claim]), read_pages(build(packet)), TODAY)["skills"][0]


# --- the eye -----------------------------------------------------------------------------


def test_white_on_white_text_is_taken_out_and_reported() -> None:
    page = read_pages(build("hidden"))[0]
    assert "Kubernetes" not in page.text
    assert "Kubernetes" in page.hidden
    assert "Built a Python script" in page.text


def test_hidden_text_is_not_a_receipt() -> None:
    claim = skill("Kubernetes", "Kubernetes Terraform AWS Spark expert")
    item = _first("hidden", claim)
    assert (item["status"], item["reason"]) == ("blocked", "hidden")


def test_white_text_on_a_dark_box_is_visible() -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(40, 40, 560, 120), color=None, fill=(0.1, 0.1, 0.2))
    line = "Built reports in Python for the finance team every single week."
    page.insert_text((60, 80), line, fontsize=11, color=(1, 1, 1))
    read = read_pages(doc.tobytes())[0]
    assert line in read.text and read.hidden == ""


@pytest.mark.parametrize("packet", ["clean", "canva", "mixed", "scanned", "overlap"])
def test_normal_packets_have_no_hidden_text(packet: str) -> None:
    assert all(page.hidden == "" for page in read_pages(build(packet)))


# --- the receipt -------------------------------------------------------------------------


@pytest.mark.parametrize("quote", ["No experience with Docker yet.", "experience with Docker yet."])
def test_negation_goes_to_a_person_even_when_the_quote_is_cut(quote: str) -> None:
    item = _first("hidden", skill("Docker", quote))
    assert (item["status"], item["reason"]) == ("unverified", "negated")


def test_hebrew_negation_and_prefix() -> None:
    text = "ניתוח נתונים בPython במשך שנתיים במחלקת המכירות\nאין ניסיון עם Docker"
    pages = [Page(1, "text", "clean text", text)]
    claims = [skill("Docker", "אין ניסיון עם Docker"), skill("Python", text.splitlines()[0])]
    items = check(answer(claims), pages, TODAY)["skills"]
    assert [item["status"] for item in items] == ["unverified", "verified"]


@pytest.mark.parametrize("prefix", list("בלמכשוה"))
def test_a_hebrew_prefix_before_a_hebrew_skill_counts(prefix: str) -> None:
    from gatekeeper.checks import mentions

    assert mentions("פייתון", prefix + "פייתון") is True
    assert mentions("פייתון", "עבדתי " + prefix + "פייתון שנתיים") is True


def test_reversed_hebrew_is_detected_and_plain_hebrew_is_not() -> None:
    from gatekeeper.pages import reversed_hebrew

    assert reversed_hebrew("םולש ןותייפ") is True
    assert reversed_hebrew("שלום פייתון ועבודה") is False
    assert reversed_hebrew("Python 2024 and SQL") is False


def test_a_reversed_hebrew_page_is_not_trusted_as_clean_text() -> None:
    pages = read_pages(build("hebrew"))
    assert pages[0].route == "vlm"
    assert pages[0].reason == "reversed hebrew"
    assert pages[1].route == "text"
    masked = read_pages(build("hebrew"), mask=True)
    assert masked[0].route == "withheld"
    item = check(
        answer([skill("פייתון", "בניתי דוחות שבועיים בפייתון וב-SQL.", page=1)]),
        pages,
        TODAY,
    )["skills"][0]
    assert (item["status"], item["reason"]) == ("unverified", "reversed")


def test_a_skill_inside_another_hebrew_word_does_not_count() -> None:
    from gatekeeper.checks import mentions

    assert mentions("פייתון", "שלוםפייתון") is False
    assert mentions("פייתון", "פייתונאי") is False
    assert mentions("C", "C++") is False


def test_words_from_different_lines_are_not_a_quote() -> None:
    item = _first("canva", skill("Docker", "Wrote Docker jobs every night."))
    assert (item["status"], item["reason"]) == ("blocked", "no_quote")


def test_every_status_has_a_reason() -> None:
    assert _first("clean", skill("SQL", "Built weekly sales reports in Python and SQL."))[
        "reason"
    ] == ("quote_found")
    scan = _first("scanned", skill("SQL", "Wrote SQL queries for the support team."))
    assert scan["reason"] == "scan"


# --- the calendar ------------------------------------------------------------------------


def test_years_from_a_scan_need_a_person() -> None:
    jobs = [job("Junior Analyst", "2024-01", "2024-12")]
    scan = check(answer(jobs=jobs), read_pages(build("scanned")), TODAY)
    assert scan["years"] == 1.0 and scan["years_to_check"] is True
    jobs = [job("Research Assistant", "2023-01", "2024-12")]
    text = check(answer(jobs=jobs), read_pages(build("overlap")), TODAY)
    assert text["years_to_check"] is False


# --- the run -----------------------------------------------------------------------------


def test_a_stuck_text_route_still_stops_after_two_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    """If routing kept saying text, the run must still stop. Two calls is the ceiling."""

    def stuck(pdf: bytes, *, mask: bool = False, force_vlm: bool = False) -> list:
        return [Page(1, "text", "stuck", "Built weekly sales reports in Python and SQL. " * 3)]

    monkeypatch.setattr("gatekeeper.cv.read_pages", stuck)
    model = FakeModel("not json", "not json", "not json")
    result = run(b"%PDF", model, MODEL_JD, today=TODAY)
    assert len(model.calls) == 2
    assert result["status"] == "abstain"


def test_a_repeated_line_does_not_trap_the_quote_check() -> None:
    from gatekeeper.cv import _spans_lines

    assert _spans_lines("alpha beta gamma", ["alpha beta", "alpha beta", "gamma"]) is True
    assert _spans_lines("alpha beta delta", ["alpha beta", "alpha beta"]) is False


def test_a_model_failure_is_not_an_empty_candidate() -> None:
    down = FakeModel(ModelError("timeout"), ModelError("timeout"))
    assert run(build("clean"), down, MODEL_JD, today=TODAY)["error"] == "model_error"
    garbage = FakeModel("not json", "not json")
    assert run(build("clean"), garbage, MODEL_JD, today=TODAY)["error"] == "bad_answer"
    recovered = FakeModel(ModelError("timeout"), CLEAN_OK)
    assert run(build("clean"), recovered, MODEL_JD, today=TODAY)["error"] is None


def test_nothing_to_read_means_no_call() -> None:
    model = FakeModel()
    result = run(build("scanned"), model, JD, mask=True, today=TODAY)
    assert model.calls == []
    assert (result["status"], result["error"]) == ("abstain", "nothing_to_read")


# --- the job -----------------------------------------------------------------------------


class JobModel:
    def __init__(self, **reply: object) -> None:
        self.reply = {"title": "Analyst", "skills": [], "min_years": None, "years_quote": ""}
        self.reply |= reply
        self.sent = ""

    def __call__(self, kind: str, content: list[dict], system: str = "") -> Reply:
        self.sent = json.dumps(content, ensure_ascii=False)
        return Reply(json.dumps(self.reply, ensure_ascii=False), 1, 1)


JOB_TEXT = "Data Analyst\nMust know SQL and Tableau. At least 3 years of work.\njobs@example.com"


def test_job_skills_need_a_receipt_too() -> None:
    model = JobModel(skills=["SQL", "Tableau", "Kafka", "sql"])
    assert read_job(JOB_TEXT, model)["skills"] == ["SQL", "Tableau"]


@pytest.mark.parametrize(
    ("text", "years", "quote", "expected"),
    [
        (JOB_TEXT, 3, "At least 3 years of work.", 3.0),
        (JOB_TEXT, 5, "At least 3 years of work.", 0.0),
        (JOB_TEXT, 5, "5 years of work", 0.0),
        (JOB_TEXT, 3, "", 0.0),
        ("אנליסט\nנדרש ניסיון של שנתיים ב-SQL", 2, "נדרש ניסיון של שנתיים", 2.0),
    ],
)
def test_job_years_need_a_receipt(text: str, years: int, quote: str, expected: float) -> None:
    model = JobModel(skills=["SQL"], min_years=years, years_quote=quote)
    assert read_job(text, model)["min_years"] == expected


def test_job_contact_details_are_not_sent() -> None:
    model = JobModel(skills=["SQL"])
    read_job(JOB_TEXT, model)
    assert "jobs@example.com" not in model.sent and "Tableau" in model.sent
