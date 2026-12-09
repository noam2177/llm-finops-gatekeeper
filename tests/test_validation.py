from __future__ import annotations

import json

import pytest

from gatekeeper.pipeline import FailureKind, validate_model_output
from gatekeeper.pipeline.validation import strip_code_fences
from tests.conftest import job_posting


def test_valid_output() -> None:
    outcome = validate_model_output(json.dumps(job_posting()))
    assert outcome.ok
    assert outcome.failure is None


@pytest.mark.parametrize("fence", ["```json\n{}\n```", "```\n{}\n```"])
def test_code_fences_stripped(fence: str) -> None:
    assert strip_code_fences(fence) == "{}"


def test_invalid_json() -> None:
    assert validate_model_output('{"job_title": ').failure is FailureKind.INVALID_JSON


def test_json_array_fails_schema() -> None:
    outcome = validate_model_output(json.dumps([job_posting()]))
    assert outcome.document is None
    assert outcome.failure is FailureKind.SCHEMA


def test_extra_json_field_is_dropped() -> None:
    gold = job_posting()
    outcome = validate_model_output(_dump({**gold, "company": "Acme"}))
    assert outcome.ok
    assert outcome.document is not None
    assert outcome.document.model_dump(mode="json") == gold


def test_schema_violation_on_wrong_type() -> None:
    outcome = validate_model_output(json.dumps({**job_posting(), "tech_stack": 42}))
    assert outcome.failure is FailureKind.SCHEMA
    assert "tech_stack" in outcome.detail


def test_detail_never_contains_posting_title() -> None:
    outcome = validate_model_output(json.dumps(job_posting(requirements=[])))
    assert "Python experience" not in outcome.detail


def _dump(payload: dict[str, object]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def test_preamble_and_fence_keeps_exact_fields() -> None:
    gold = job_posting(requirements=["Python experience"])
    raw = "Here is the JSON:\n```json\n" + _dump(gold) + "\n```"
    outcome = validate_model_output(raw)
    assert outcome.ok
    assert outcome.document is not None
    assert outcome.document.model_dump(mode="json") == gold


def test_asterisks_stripped_and_underscore_kept() -> None:
    gold = job_posting(requirements=["Python experience"])
    bold_level = _dump({**gold, "seniority_level": "**mid**"})
    bold_tech = _dump({**gold, "tech_stack": ["**Python**", "LLMs"]})
    snake = _dump({**gold, "tech_stack": ["scikit_learn"]})

    level = validate_model_output(bold_level)
    tech = validate_model_output(bold_tech)
    kept = validate_model_output(snake)
    assert level.ok and level.document is not None
    assert tech.ok and tech.document is not None
    assert kept.ok and kept.document is not None
    assert level.document.model_dump(mode="json") == {**gold, "seniority_level": "mid"}
    assert tech.document.model_dump(mode="json") == gold
    assert kept.document.model_dump(mode="json") == {**gold, "tech_stack": ["scikit_learn"]}


def test_truncated_json_and_prose_still_fail() -> None:
    raw = _dump(job_posting())
    truncated = validate_model_output(raw[: len(raw) // 2])
    prose = validate_model_output("I think this is a junior role")
    cut_with_comma = validate_model_output('{"tech_stack": ["Python",], "job_title": ')
    assert truncated.failure is FailureKind.INVALID_JSON
    assert prose.failure is FailureKind.INVALID_JSON
    assert cut_with_comma.failure is FailureKind.INVALID_JSON


def _with_trailing_comma(payload: dict[str, object]) -> str:
    body = _dump(payload)
    return body[:-1] + ",}"


def test_trailing_comma_keeps_exact_fields_and_string_commas() -> None:
    gold = job_posting(requirements=["hello, } world"])
    nested = _dump(gold).replace('["Python", "LLMs"]', '["Python", "LLMs",]')
    outcome = validate_model_output(nested[:-1] + ",}")
    wrapped = "Here is the JSON:\n```json\n" + _with_trailing_comma(gold) + "\n```"
    fenced = validate_model_output(wrapped)
    assert outcome.ok and outcome.document is not None
    assert fenced.ok and fenced.document is not None
    assert outcome.document.model_dump(mode="json") == gold
    assert fenced.document.model_dump(mode="json") == gold


def test_backticks_and_list_markers_leave_exact_fields() -> None:
    gold = job_posting(requirements=["Python experience"])
    raw = _dump(
        {
            **gold,
            "tech_stack": ["`Python`", "1. LLMs"],
            "requirements": ["- Python experience", "• stays"],
        }
    )
    outcome = validate_model_output(raw)
    assert outcome.ok and outcome.document is not None
    assert outcome.document.model_dump(mode="json") == {
        **gold,
        "requirements": ["Python experience", "stays"],
    }


@pytest.mark.parametrize(
    ("raw_level", "expected"),
    [
        ("mid-level", "mid"),
        ("mid level", "mid"),
        ("JR.", "junior"),
        ("jr", "junior"),
        ("entry-level", "junior"),
        ("entry level", "junior"),
        ("`mid-level`", "mid"),
    ],
)
def test_seniority_spellings_map_onto_the_enum(raw_level: str, expected: str) -> None:
    gold = job_posting(requirements=["Python experience"])
    outcome = validate_model_output(_dump({**gold, "seniority_level": raw_level}))
    assert outcome.ok and outcome.document is not None
    assert outcome.document.seniority_level == expected
    assert outcome.document.model_dump(mode="json") == {**gold, "seniority_level": expected}


def test_senior_is_not_rewritten() -> None:
    gold = job_posting(requirements=["Python experience"])
    outcome = validate_model_output(_dump({**gold, "seniority_level": "**senior**"}))
    assert outcome.failure is FailureKind.SCHEMA
    assert "seniority_level" in outcome.detail
