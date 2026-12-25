"""Locks the hand-labeled test: the gate is right on 13 of 16."""

from __future__ import annotations

from pathlib import Path

from gatekeeper.cli.main import main
from gatekeeper.metrics.gate_eval import evaluate, load_posts

ROOT = Path(__file__).resolve().parents[1]


def test_frozen_labeled_eval(capsys, monkeypatch) -> None:
    monkeypatch.chdir(ROOT)
    report = evaluate(load_posts(ROOT / "data" / "labeled_posts.csv"))
    assert report.gate.total == 16
    assert report.gate.correct == 13
    assert report.gate.misses == (
        ("he_eight_years", "drop_senior", "send"),
        ("he_mafteach_key", "drop_noise", "send"),
        ("he_student_no_anchor", "send", "drop_noise"),
    )
    gate_send = next(item for item in report.gate.by_label if item.label == "send")
    assert (gate_send.tp, gate_send.fp, gate_send.fn) == (8, 2, 1)

    assert main(["eval"]) == 0
    out = capsys.readouterr().out
    assert "he_eight_years" in out
    assert "he_mafteach_key" in out
    assert "he_student_no_anchor" in out
    assert "13/16" in out
