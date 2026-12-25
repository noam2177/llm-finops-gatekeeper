"""The comparison: what the AI said against what has a receipt."""

from __future__ import annotations

import copy

from gatekeeper.compare import compare, impact
from gatekeeper.cv import run
from gatekeeper.cv_samples import build
from tests.test_cv import JD, MODEL_JD, SQL_OK, TODAY, FakeModel, answer, job, skill

PYTHON_OK = skill("Python", "Built weekly sales reports in Python and SQL.")
TABLEAU_OK = skill("Tableau", "Moved four manual spreadsheets into one Tableau dashboard.")
FAKE_TABLEAU = skill("Tableau", "Ten years of Tableau at a bank.")
JOBS = [job("Data Analyst", "2023-07", "2024-12"), job("Reporting Assistant", "2022-01", "2023-06")]


def _run(raw: str, packet: str = "clean", **kwargs: bool) -> dict:
    return run(build(packet), FakeModel(raw, raw), MODEL_JD, today=TODAY, **kwargs)


def _pair(raw: str, packet: str = "clean") -> tuple[dict, dict]:
    return _run(raw, packet, force_vlm=True), _run(raw, packet)


def _rows(result: dict) -> dict[str, dict]:
    return {row["label"]: row for row in result["rows"]}


def test_a_claim_without_a_receipt_counts_only_on_the_ai_side() -> None:
    fake = skill("Kafka", "Ten years of Kafka at a bank.")
    needs = {**JD, "skills": [*JD["skills"], "Kafka"]}
    result = compare(*_pair(answer([SQL_OK, PYTHON_OK, TABLEAU_OK, fake], JOBS, 3)), needs)
    assert result["groups"]["ai_only"] == ["Kafka"]
    assert "Kafka" not in result["groups"]["both"]
    assert (result["without"], result["ours"]) == ("match", "gap")
    assert _rows(result)["Kafka"]["ours"] == "missing"


def test_everything_proven_is_a_match() -> None:
    result = compare(*_pair(answer([SQL_OK, PYTHON_OK, TABLEAU_OK], JOBS, 3)), JD)
    assert (result["without"], result["ours"]) == ("match", "match")
    assert result["groups"]["both"] == ["Python", "SQL", "Tableau", "2 שנות ניסיון"]


def test_a_requirement_nobody_mentions_is_still_shown() -> None:
    needs = {**JD, "skills": ["SQL", "Kafka"]}
    row = _rows(compare(*_pair(answer([SQL_OK], JOBS, 3)), needs))["Kafka"]
    assert (row["said"], row["ours"], row["reason"]) == (False, "missing", "not_claimed")


def test_without_ignores_our_checks() -> None:
    without, ours = _pair(answer([SQL_OK, FAKE_TABLEAU], JOBS, 9))
    changed = copy.deepcopy(without)
    changed["years"] = 0.0
    for item in changed["skills"]:
        item["status"] = "blocked"
    assert compare(without, ours, JD) == compare(changed, ours, JD)


def test_without_keeps_claims_that_our_checks_would_empty() -> None:
    raw = answer([FAKE_TABLEAU], years=9)
    result = compare(*_pair(raw), JD)
    assert _rows(result)["Tableau"]["said"] is True


def test_years_use_the_claim_on_one_side_and_the_dates_on_the_other() -> None:
    row = _rows(compare(*_pair(answer([SQL_OK], JOBS, 2.5)), {**JD, "min_years": 3}))[
        "3 שנות ניסיון"
    ]
    assert (row["said"], row["said_value"]) == (False, 2.5)
    assert (row["ours"], row["our_value"]) == ("proven", 3.0)


def test_a_scan_goes_to_a_person() -> None:
    sql = skill("SQL", "Wrote SQL queries for the support team.")
    raw = answer([sql], [job("Junior Analyst", "2024-01", "2024-12")], 1)
    needs = {"title": "x", "skills": ["SQL"], "min_years": 1}
    result = compare(*_pair(raw, "scanned"), needs)
    assert (result["without"], result["ours"]) == ("match", "person")
    assert result["groups"]["person"] == ["SQL", "שנת ניסיון"]
    assert result["saving_pct"] is None


def test_a_page_we_did_not_send_is_not_held_against_the_candidate() -> None:
    raw = answer([PYTHON_OK])
    ours = _run(raw, "mixed", mask=True)
    without = _run(raw, "mixed", mask=True, force_vlm=True)
    row = _rows(compare(without, ours, JD))["Tableau"]
    assert (row["ours"], row["reason"]) == ("person", "withheld")


def test_no_answer_is_not_a_rejection() -> None:
    result = compare(*_pair("not json"), JD)
    assert (result["without"], result["ours"]) == ("none", "person")


def test_impact_names_the_years_error_against_the_plain_pipeline() -> None:
    without, ours = _pair(answer([SQL_OK, PYTHON_OK, TABLEAU_OK], JOBS, 2))
    line = impact(without, ours, compare(without, ours, {**JD, "min_years": 3}))
    assert "פייפליין רגיל" in line
    assert "2" in line and "3" in line


def test_impact_does_not_call_a_scan_a_blocked_claim() -> None:
    sql = skill("SQL", "Wrote SQL queries for the support team.")
    raw = answer([sql], [job("Junior Analyst", "2024-01", "2024-12")], 1)
    needs = {"title": "x", "skills": ["SQL"], "min_years": 1}
    without, ours = _pair(raw, "scanned")
    line = impact(without, ours, compare(without, ours, needs))
    assert "עברו לבדיקה" in line
    assert "נחסמו" not in line


def test_hidden_words_raise_a_flag() -> None:
    python = skill("Python", "Built a Python script that checks the daily sales file.")
    needs = {"title": "x", "skills": ["Python", "Kubernetes"], "min_years": 0}
    result = compare(*_pair(answer([python]), "hidden"), needs)
    assert "Kubernetes" in result["hidden"][0]
    assert _rows(result)["Kubernetes"]["reason"] == "hidden"
