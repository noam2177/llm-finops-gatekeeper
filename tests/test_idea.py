"""Tests of the idea, not only of the code.

Does a receipt change a decision? Does a false claim ever get one? Does every
check earn its place? The claims and these conditions were fixed before the recording.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from gatekeeper import cv
from gatekeeper.compare import compare
from gatekeeper.cv_samples import STORIES, build
from tests.conftest import REPO_ROOT
from tests.test_cv import TODAY, answer, job, skill

BANK = REPO_ROOT / "data" / "claims.csv"
BANK_SHA256 = "67c5b5bb30017ef483c0aaa39281435f0f04ba68f2953609c685af14f8a47c62"
REPLAY = json.loads((Path(cv.__file__).parent / "replay.json").read_text(encoding="utf-8"))


def _bank() -> dict[str, tuple[dict, str]]:
    rows = csv.DictReader(BANK.read_text(encoding="utf-8").splitlines())
    result = {}
    for row in rows:
        claim = skill(row["name"], row["quote"], int(row["page"]))
        report = cv.check(answer([claim]), cv.read_pages(build(row["packet"])), TODAY)
        result[row["id"]] = (row, report["skills"][0]["status"])
    return result


def _false_but_proven() -> list[str]:
    return [
        key
        for key, (row, status) in _bank().items()
        if row["truth"] == "false" and status == "verified"
    ]


def _story(name: str) -> tuple[dict, dict, dict]:
    runs = REPLAY["stories"][name]
    return runs["without"][0], runs["ours"], STORIES[name]["job"]


# --- the bank of claims ------------------------------------------------------------------


def test_the_bank_is_locked() -> None:
    text = BANK.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(text).hexdigest() == BANK_SHA256


def test_no_false_claim_gets_a_receipt() -> None:
    assert _false_but_proven() == []


def test_true_claims_we_miss_are_known() -> None:
    """The price of being strict. These numbers are published as they are."""
    missed = {
        key: status
        for key, (row, status) in _bank().items()
        if row["truth"] == "true" and status != "verified"
    }
    assert missed == {"T09": "unverified", "T11": "blocked", "T12": "blocked"}


# --- it changes a decision ---------------------------------------------------------------


def test_dana_gets_a_different_answer_and_the_dates_agree_with_ours() -> None:
    result = compare(*_story("dana"))
    assert (result["without"], result["ours"]) == ("gap", "match")
    assert result["rows"][-1]["our_value"] == 3.0  # 2022-01 to 2024-12


def test_the_calendar_fixes_the_same_answer_not_only_another_model() -> None:
    """Our side also uses a different model. So check the wrong answers themselves."""
    runs = REPLAY["stories"]["dana"]["without"]
    assert [run["claimed_years"] for run in runs] == [2.0, 2.0, 2.0]
    assert [run["years"] for run in runs] == [3.0, 3.0, 3.0]


def test_ron_is_flagged() -> None:
    result = compare(*_story("ron"))
    assert "Kubernetes" in " ".join(result["hidden"])
    assert result["rows"][2]["ours"] == "missing"


# --- every check earns its place ---------------------------------------------------------


def test_without_the_receipt_false_claims_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("gatekeeper.checks._skill_status", lambda claim, pages: ("verified", "off"))
    assert len(_false_but_proven()) == 12


def test_without_the_eye_hidden_words_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("gatekeeper.pages._is_hidden", lambda *args: False)
    assert _false_but_proven() == ["F07", "F08"]


def test_without_the_calendar_parallel_jobs_count_twice() -> None:
    jobs = [
        job("Research Assistant", "2023-01", "2024-12"),
        job("Student Analyst", "2023-07", "2024-12"),
    ]
    pages = cv.read_pages(build("overlap"))
    summed = sum(cv.check(answer(jobs=[one]), pages, TODAY)["years"] for one in jobs)
    assert (summed, cv.check(answer(jobs=jobs), pages, TODAY)["years"]) == (3.5, 2.0)


def test_without_the_cheap_path_we_pay_more() -> None:
    for name in ("dana", "noa"):
        without, ours, _ = _story(name)
        assert ours["usage"]["cost_usd"] < without["usage"]["cost_usd"]


# --- honesty -----------------------------------------------------------------------------


def test_omri_shows_no_proof_and_no_saving() -> None:
    result = compare(*_story("omri"))
    assert all(row["ours"] != "proven" for row in result["rows"])
    assert result["ours"] == "person"
    assert result["saving_pct"] is None


@pytest.mark.parametrize("name", STORIES)
def test_the_recording_was_not_edited(name: str) -> None:
    """Running the checks again on the recorded answer gives the recorded result."""
    pdf = build(STORIES[name]["packet"])
    runs = REPLAY["stories"][name]
    for result, force in [(run, True) for run in runs["without"]] + [(runs["ours"], False)]:
        pages = cv.read_pages(pdf, force_vlm=force or result["escalated"])
        job = STORIES[name]["job"]
        if not result["raw"]:
            closed = cv.close_from_text(pages, job)
            assert closed is not None
            assert result["usage"]["prompt_tokens"] == 0
            assert {key: result[key] for key in closed} == closed
            continue
        again = cv.check(result["raw"], pages, TODAY)
        # Remainder answers keep a code receipt when the model left that skill out.
        if not force and not result["escalated"] and all(page.route == "text" for page in pages):
            again = cv._merge_code_skills(again, pages, job)
        assert again == {key: result[key] for key in again}
