"""Contract for the demo server. It never calls a model and never writes an upload to disk."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gatekeeper import cv
from gatekeeper.app import app
from gatekeeper.cv_samples import GOLD, build

client = TestClient(app)


@pytest.fixture(autouse=True)
def _no_model(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the public server must not call a model")

    monkeypatch.setattr(cv, "call_model", refuse)


def test_home_page() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_page_never_builds_html_from_data() -> None:
    assert "innerHTML" not in client.get("/").text


def test_replay_has_both_runs_for_every_packet() -> None:
    replay = client.get("/api/replay").json()
    assert replay["recorded_at"] and replay["models"]["text"] and replay["models"]["vision"]
    assert set(replay["packets"]) == set(GOLD)
    for name, packet in replay["packets"].items():
        assert [p["route"] for p in packet["baseline"]["pages"]] == ["vlm"] * len(
            GOLD[name]["routes"]
        )
        for run in (packet["baseline"], packet["routed"]):
            assert run["usage"]["prompt_tokens"] > 0 and run["usage"]["seconds"] > 0


def test_sample_pdf_opens() -> None:
    response = client.get("/api/packet/canva")
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert client.get("/api/packet/nope").status_code == 404


def test_upload_shows_the_route_without_a_model() -> None:
    response = client.post("/api/preview", content=build("mixed"))
    assert response.status_code == 200
    assert [page["route"] for page in response.json()["pages"]] == GOLD["mixed"]["routes"]
    assert response.headers["cache-control"] == "no-store"


def test_upload_with_mask_hides_contact_details() -> None:
    assert "dana@example.com" in client.post("/api/preview", content=build("clean")).text
    assert "dana@example.com" not in client.post("/api/preview?mask=1", content=build("clean")).text


def test_bad_and_big_uploads_are_refused() -> None:
    assert client.post("/api/preview", content=b"hello").status_code == 400
    assert client.post("/api/preview", content=b"0" * (5 * 1024 * 1024 + 1)).status_code == 413


def test_planted_claim_is_blocked_live() -> None:
    result = client.post("/api/plant/clean").json()
    planted = [item for item in result["skills"] if item["name"] == "Kubernetes"]
    assert [item["status"] for item in planted] == ["blocked"]
    assert client.post("/api/plant/nope").status_code == 404
