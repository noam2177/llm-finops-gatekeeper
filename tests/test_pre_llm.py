"""Code-first gates: close a clean text file only with a full line and no negation."""

from __future__ import annotations

from gatekeeper.cv import run
from gatekeeper.cv_samples import build
from tests.test_cv import JD, TODAY, FakeModel, answer, skill

KAFKA_JD = {**JD, "skills": [*JD["skills"], "Kafka"]}


def test_a_clean_file_can_close_without_a_model() -> None:
    model = FakeModel()
    result = run(build("clean"), model, JD, today=TODAY)
    assert model.calls == []
    assert result["status"] == "ok"
    assert result["years"] == 3.0
    assert {item["name"] for item in result["skills"] if item["status"] == "verified"} >= {
        "Python",
        "SQL",
        "Tableau",
    }
    assert all(item["quote"] for item in result["skills"])


def test_the_plain_pipeline_still_calls_the_model() -> None:
    model = FakeModel(answer([skill("SQL", "Built weekly sales reports in Python and SQL.")]))
    run(build("clean"), model, JD, force_vlm=True, today=TODAY)
    assert [kind for kind, _ in model.calls] == ["vision"]


def test_a_missing_skill_sends_only_the_remainder() -> None:
    model = FakeModel(
        answer(
            [skill("Kafka", "Built Kafka pipelines.")],
            [{"title": "Data Analyst", "start": "2023-07", "end": "2024-12", "page": 1}],
            3,
        )
    )
    result = run(build("clean"), model, KAFKA_JD, today=TODAY)
    assert len(model.calls) == 1
    sent = " ".join(part.get("text", "") for part in model.calls[0][1])
    assert "Kafka" in sent
    assert "Already found" in sent
    assert result["match"]["missing"] == ["Kafka"]


def test_a_negated_line_is_not_closed_by_code() -> None:
    model = FakeModel(
        answer([skill("Docker", "No experience with Docker yet.")]),
        answer([skill("Docker", "No experience with Docker yet.")]),
    )
    result = run(
        build("hidden"), model, {"title": "x", "skills": ["Docker"], "min_years": 0}, today=TODAY
    )
    assert len(model.calls) >= 1
    docker = next(item for item in result["skills"] if item["name"] == "Docker")
    assert docker["status"] != "verified"
