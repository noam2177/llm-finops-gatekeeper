"""The outreach draft may use only facts that already have a receipt."""

from __future__ import annotations

from gatekeeper.compare import compare
from gatekeeper.cv_samples import STORIES
from gatekeeper.outreach import draft, gate
from tests.test_idea import _story


def test_dana_draft_uses_proven_facts_only() -> None:
    comparison = compare(*_story("dana"))
    text = draft(comparison, STORIES["dana"]["job"])
    checked = gate(text, comparison, STORIES["dana"]["job"])
    assert checked["ok"] is True
    assert "Python" in text and "SQL" in text and "Tableau" in text
    assert "3" in text
    assert "Kafka" not in text


def test_a_skill_without_a_receipt_is_blocked() -> None:
    comparison = compare(*_story("ron"))
    text = "I know Python, SQL and Kubernetes."
    checked = gate(text, comparison, STORIES["ron"]["job"])
    assert checked["ok"] is False
    assert "Kubernetes" in checked["blocked"]


def test_samples_include_a_gated_draft() -> None:
    from fastapi.testclient import TestClient

    from gatekeeper.app import app

    body = TestClient(app).get("/api/samples").json()
    dana = next(story for story in body["stories"] if story["id"] == "dana")
    assert dana["outreach"]["ok"] is True
    assert dana["outreach"]["text"]
    ron = next(story for story in body["stories"] if story["id"] == "ron")
    assert "Kubernetes" not in ron["outreach"]["text"]
