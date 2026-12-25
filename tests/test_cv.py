"""Contract for ``gatekeeper.cv``. Written before the code: change the code, not this file.

No network and no model. ``FakeModel`` stands in for the one function that calls a model.
"""

from __future__ import annotations

import json
from datetime import date

import httpx
import pymupdf
import pytest

from gatekeeper.cv import ModelError, Reply, build_content, call_model, check, read_pages, run
from gatekeeper.cv_samples import GOLD, JDS, build

TODAY = date(2026, 12, 1)
JD = JDS["data-analyst"]
MODEL_JD = {**JD, "skills": [*JD["skills"], "Kafka"]}


def answer(skills: list[dict] | None = None, jobs: list[dict] | None = None, years=None) -> str:
    return json.dumps({"skills": skills or [], "jobs": jobs or [], "years_experience": years})


def skill(name: str, quote: str, page: int = 1) -> dict:
    return {"name": name, "quote": quote, "page": page}


def job(title: str, start: str, end: str | None, page: int = 1) -> dict:
    return {"title": title, "start": start, "end": end, "page": page}


SQL_OK = skill("SQL", "Built weekly sales reports in Python and SQL.")
CLEAN_OK = answer([SQL_OK], [job("Data Analyst", "2023-07", "2024-12")], 1.5)


class FakeModel:
    """Returns the given answers in order and remembers what it was sent."""

    def __init__(self, *answers: str | Exception) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, list[dict]]] = []

    def __call__(self, kind: str, content: list[dict]) -> Reply:
        self.calls.append((kind, content))
        item = self.answers.pop(0)
        if isinstance(item, Exception):
            raise item
        return Reply(text=item, prompt_tokens=1000, completion_tokens=100)


def parts(content: list[dict], kind: str) -> list[dict]:
    return [part for part in content if part["type"] == kind]


def status_of(packet: str, claim: dict) -> str:
    return check(answer([claim]), read_pages(build(packet)), TODAY)["skills"][0]["status"]


# --- 1. page routing ---------------------------------------------------------------------


@pytest.mark.parametrize("packet", GOLD)
def test_every_page_takes_the_expected_route(packet: str) -> None:
    pages = read_pages(build(packet))
    assert [page.route for page in pages] == GOLD[packet]["routes"]
    assert [page.number for page in pages] == list(range(1, len(pages) + 1))
    assert all(page.reason for page in pages)


def test_only_vlm_pages_are_rendered() -> None:
    for page in read_pages(build("mixed")):
        assert bool(page.png) == (page.route == "vlm")


def test_columns_that_do_not_share_baselines_are_still_columns() -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    for row in range(8):
        page.insert_text((30, 80 + row * 31), "Sidebar item", fontsize=11)
        page.insert_text((230, 87 + row * 24), "Main column sentence about work", fontsize=11)
    assert read_pages(doc.tobytes())[0].route == "vlm"


def test_force_vlm_is_the_baseline() -> None:
    assert [p.route for p in read_pages(build("clean"), force_vlm=True)] == ["vlm", "vlm"]


def _pages(count: int) -> bytes:
    doc = pymupdf.open()
    for _ in range(count):
        doc.new_page()
    return doc.tobytes()


def _encrypted() -> bytes:
    doc = pymupdf.open()
    doc.new_page()
    return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")


@pytest.mark.parametrize(
    "bad",
    [b"", b"hello", _pages(6), b"%PDF-1.7" + b"0" * (5 * 1024 * 1024), _encrypted()],
    ids=["empty", "not-pdf", "six-pages", "too-big", "encrypted"],
)
def test_bad_upload_is_a_value_error(bad: bytes) -> None:
    with pytest.raises(ValueError):
        read_pages(bad)


# --- 2. what is sent to the model --------------------------------------------------------


def test_mixed_packet_sends_two_images_and_two_texts() -> None:
    content = build_content(read_pages(build("mixed")))
    images = parts(content, "image_url")
    assert len(images) == 2
    assert all(i["image_url"]["url"].startswith("data:image/png;base64,") for i in images)
    text = " ".join(part["text"] for part in parts(content, "text"))
    assert "PyTorch" in text and "REFERENCE" in text
    assert "Packed each job" not in text  # page 1 goes as a picture only
    assert all(f"Page {n}" in text for n in (1, 2, 3, 4))


def test_mask_removes_contact_details_from_text() -> None:
    text = json.dumps(build_content(read_pages(build("clean"), mask=True)))
    assert "dana@example.com" not in text and "050-555-0101" not in text
    assert "2023-07 to 2024-12" in text  # dates are not phone numbers


def test_mask_also_changes_the_picture() -> None:
    plain, masked = read_pages(build("canva"))[0], read_pages(build("canva"), mask=True)[0]
    assert "noa@example.com" in plain.text and "noa@example.com" not in masked.text
    assert "050-555-0102" not in masked.text
    assert masked.png and masked.png != plain.png


def test_mask_withholds_pages_it_cannot_read() -> None:
    pages = read_pages(build("mixed"), mask=True)
    assert [page.route for page in pages] == ["vlm", "text", "withheld", "text"]
    assert len(parts(build_content(pages), "image_url")) == 1


# --- 3. evidence gate --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("packet", "claim", "expected"),
    [
        ("clean", SQL_OK, "verified"),
        ("clean", skill("sql", "built weekly  sales reports in python and sql."), "verified"),
        ("clean", skill("Kubernetes", "Ran Kubernetes clusters in production."), "blocked"),
        ("clean", skill("Kubernetes", SQL_OK["quote"]), "blocked"),
        ("clean", skill("SQL", SQL_OK["quote"], page=2), "blocked"),
        ("clean", skill("SQL", SQL_OK["quote"], page=9), "blocked"),
        ("clean", skill("SQL", ""), "blocked"),
        ("canva", skill("Docker", "Packed each job as a Docker image."), "verified"),
        ("canva", skill("Docker", "every night. Packed each job as a Docker image."), "verified"),
        ("canva", skill("Kafka", "Streamed events with Kafka."), "blocked"),
        ("scanned", skill("SQL", "Wrote SQL queries for the support team."), "unverified"),
        ("scanned", skill("Kafka", "Wrote SQL queries for the support team."), "blocked"),
    ],
)
def test_evidence(packet: str, claim: dict, expected: str) -> None:
    assert status_of(packet, claim) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [("R", "blocked"), ("C", "blocked"), ("Java", "blocked"), ("C++", "verified")],
)
def test_skill_name_must_be_a_whole_word(name: str, expected: str) -> None:
    doc = pymupdf.open()
    line = "Wrote C++ and JavaScript Reports."
    doc.new_page().insert_text((60, 80), line + " " + "More text for the page.", fontsize=11)
    result = check(answer([skill(name, line)]), read_pages(doc.tobytes()), TODAY)
    assert result["skills"][0]["status"] == expected


# --- 4. timeline gate --------------------------------------------------------------------


def years(packet: str, *jobs: dict, claimed=None, today: date = TODAY) -> dict:
    return check(answer(jobs=list(jobs), years=claimed), read_pages(build(packet)), today)


def test_parallel_jobs_are_counted_once() -> None:
    result = years(
        "overlap",
        job("Research Assistant", "2023-01", "2024-12"),
        job("Student Analyst", "2023-07", "2024-12"),
        claimed=3.5,
    )
    assert result["years"] == 2.0
    assert result["claimed_years"] == 3.5
    assert result["years_corrected"] is True


def test_correct_claim_is_not_flagged() -> None:
    result = years("overlap", job("Research Assistant", "2023-01", "2024-12"), claimed=2)
    assert (result["years"], result["years_corrected"]) == (2.0, False)


def test_half_a_year_off_is_flagged() -> None:
    """Seen live: qwen2.5:7b claimed 2.5 years on the clean packet. The dates give 3.0."""
    jobs = [
        job("Data Analyst", "2023-07", "2024-12"),
        job("Reporting Assistant", "2022-01", "2023-06"),
    ]
    assert years("clean", *jobs, claimed=2.5)["years_corrected"] is True


def test_adjacent_jobs_add_up() -> None:
    result = years(
        "clean",
        job("Data Analyst", "2023-07", "2024-12"),
        job("Reporting Assistant", "2022-01", "2023-06"),
    )
    assert result["years"] == 3.0


def test_open_job_ends_today() -> None:
    result = years("overlap", job("Research Assistant", "2024-01", None), today=date(2024, 12, 5))
    assert result["years"] == 1.0


@pytest.mark.parametrize(
    "bad",
    [
        job("Research Assistant", "2015-01", "2024-12"),  # 2015 is not on the page
        job("Research Assistant", "2024-12", "2023-01"),  # ends before it starts
        job("Chief Scientist", "2023-01", "2024-12"),  # title is not on the page
        job("Research Assistant", "2023-13", "2024-12"),  # no such month
        job("Research Assistant", "2023-01", "2024-12", page=7),
    ],
    ids=["invented-year", "reversed", "invented-title", "month-13", "no-such-page"],
)
def test_unsupported_job_adds_no_years(bad: dict) -> None:
    assert years("overlap", bad)["years"] == 0.0


# --- 5. the whole run --------------------------------------------------------------------


def test_text_packet_uses_the_text_model_once() -> None:
    model = FakeModel(CLEAN_OK)
    result = run(build("clean"), model, MODEL_JD, today=TODAY)
    assert [kind for kind, _ in model.calls] == ["text"]
    assert (result["status"], result["escalated"]) == ("ok", False)
    assert result["usage"]["prompt_tokens"] == 1000
    assert result["raw"] == CLEAN_OK


def test_any_picture_uses_the_vision_model_once() -> None:
    model = FakeModel(answer([skill("PyTorch", "small PyTorch model", page=2)]))
    run(build("mixed"), model, JD, today=TODAY)
    assert [kind for kind, _ in model.calls] == ["vision"]


@pytest.mark.parametrize("first", ["not json", '{"skills": 5}', ModelError("timeout")], ids=str)
def test_bad_text_answer_escalates_once_with_pictures(first: str | Exception) -> None:
    model = FakeModel(first, CLEAN_OK)
    result = run(build("clean"), model, MODEL_JD, today=TODAY)
    assert [kind for kind, _ in model.calls] == ["text", "vision"]
    assert len(parts(model.calls[1][1], "image_url")) == 2
    assert (result["status"], result["escalated"]) == ("ok", True)
    assert [page["route"] for page in result["pages"]] == ["vlm", "vlm"]


def test_an_empty_model_answer_still_keeps_code_receipts() -> None:
    model = FakeModel(answer())
    result = run(build("clean"), model, MODEL_JD, today=TODAY)
    assert [kind for kind, _ in model.calls] == ["text"]
    assert result["match"]["found"] == ["Python", "SQL", "Tableau"]
    assert result["match"]["missing"] == ["Kafka"]


def test_escalation_pays_for_both_calls() -> None:
    cheap = run(build("clean"), FakeModel(CLEAN_OK), MODEL_JD, today=TODAY)["usage"]
    both = run(build("clean"), FakeModel("not json", CLEAN_OK), MODEL_JD, today=TODAY)["usage"]
    assert (both["prompt_tokens"], both["completion_tokens"]) == (2000, 200)
    assert both["cost_usd"] > cheap["cost_usd"] > 0


def test_two_failures_abstain() -> None:
    result = run(build("clean"), FakeModel("not json", "not json"), MODEL_JD, today=TODAY)
    assert result["status"] == "abstain"
    assert result["skills"] == [] and result["years"] == 0.0


def test_all_picture_run_never_retries() -> None:
    for packet, force in (("clean", True), ("scanned", False)):
        model = FakeModel("not json")
        result = run(build(packet), model, MODEL_JD, force_vlm=force, today=TODAY)
        assert result["status"] == "abstain" and len(model.calls) == 1


def test_mask_is_kept_on_escalation() -> None:
    model = FakeModel("not json", CLEAN_OK)
    run(build("clean"), model, MODEL_JD, mask=True, today=TODAY)
    masked = parts(
        build_content(read_pages(build("clean"), mask=True, force_vlm=True)), "image_url"
    )
    assert parts(model.calls[1][1], "image_url") == masked


def test_match_counts_verified_skills_only() -> None:
    model = FakeModel(
        answer([SQL_OK, skill("Python", "Ten years of Python at a bank.")], years=10),
    )
    match = run(build("clean"), model, MODEL_JD, today=TODAY)["match"]
    assert match == {
        "found": ["Python", "SQL", "Tableau"],
        "to_check": [],
        "missing": ["Kafka"],
        "enough_years": False,
    }


def test_skill_from_a_scan_goes_to_a_person() -> None:
    model = FakeModel(answer([skill("SQL", "Wrote SQL queries for the support team.")]))
    match = run(build("scanned"), model, JD, today=TODAY)["match"]
    assert match["found"] == [] and match["to_check"] == ["SQL"]


def test_result_is_plain_json() -> None:
    json.dumps(run(build("clean"), FakeModel(CLEAN_OK), JD, today=TODAY))


# --- 6. the one function that talks to a model -------------------------------------------


def test_call_model_reads_text_and_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: dict = {}

    def post(url: str, **kwargs: object) -> httpx.Response:
        sent.update(kwargs, url=url)
        body = {
            "choices": [{"message": {"content": "{}"}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        }
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    content = [{"type": "text", "text": "Page 1:\nhello"}]
    assert call_model("text", content) == Reply(text="{}", prompt_tokens=7, completion_tokens=3)
    assert sent["url"].endswith("/chat/completions")
    assert sent["json"]["messages"][-1] == {"role": "user", "content": content}
    assert sent["timeout"] == 180


@pytest.mark.parametrize("status", [401, 429, 500])
def test_call_model_failure_is_a_model_error(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    def post(url: str, **_kwargs: object) -> httpx.Response:
        return httpx.Response(status, text="no", request=httpx.Request("POST", url))

    posts = {"n": 0}

    def counted(url: str, **kwargs: object) -> httpx.Response:
        posts["n"] += 1
        return post(url, **kwargs)

    monkeypatch.setattr(httpx, "post", counted)
    with pytest.raises(ModelError):
        call_model("vision", [])
    assert posts["n"] == 1
