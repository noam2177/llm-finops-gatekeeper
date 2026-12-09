"""Score the CPU gate on the hand-labeled posts.

The number to defend is how many of the 16 test rows the gate gets right.
The three known misses stay until there are more labels. This score has
no second model.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from gatekeeper.gates.senior_role_gate import NOISE_FAMILY, SENIOR_FAMILY, senior_role_gate

LABELS = ("drop_senior", "drop_noise", "send")
_COLUMNS = ("id", "text", "label", "split")


@dataclass(frozen=True, slots=True)
class Post:
    id: str
    text: str
    label: str
    split: str


@dataclass(frozen=True, slots=True)
class LabelScore:
    label: str
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float | None:
        denom = self.tp + self.fp
        return self.tp / denom if denom else None

    @property
    def recall(self) -> float | None:
        denom = self.tp + self.fn
        return self.tp / denom if denom else None


@dataclass(frozen=True, slots=True)
class ArmScore:
    name: str
    correct: int
    total: int
    misses: tuple[tuple[str, str, str], ...]
    by_label: tuple[LabelScore, ...]


@dataclass(frozen=True, slots=True)
class EvalReport:
    gate: ArmScore

    @property
    def test_rows(self) -> int:
        return self.gate.total


def load_posts(path: Path) -> list[Post]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = set(_COLUMNS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"labeled posts missing columns: {sorted(missing)}")
        posts: list[Post] = []
        for raw in reader:
            label = raw["label"].strip()
            split = raw["split"].strip()
            if label not in LABELS:
                raise ValueError(f"bad label on {raw['id']}")
            if split not in ("train", "test"):
                raise ValueError(f"bad split on {raw['id']}")
            posts.append(Post(raw["id"].strip(), raw["text"], label, split))
    if not posts:
        raise ValueError("labeled posts file is empty")
    return posts


def gate_label(text: str) -> str:
    decision = senior_role_gate(text)
    if decision.relevant:
        return "send"
    if decision.family_id == SENIOR_FAMILY:
        return "drop_senior"
    if decision.family_id == NOISE_FAMILY:
        return "drop_noise"
    raise ValueError(f"unknown gate family: {decision.family_id}")


def _arm(name: str, test: list[Post], predicted: dict[str, str]) -> ArmScore:
    misses: list[tuple[str, str, str]] = []
    correct = 0
    for post in test:
        guess = predicted[post.id]
        if guess == post.label:
            correct += 1
        else:
            misses.append((post.id, post.label, guess))
    by_label: list[LabelScore] = []
    for label in LABELS:
        tp = fp = fn = 0
        for post in test:
            guess = predicted[post.id]
            if guess == label and post.label == label:
                tp += 1
            elif guess == label:
                fp += 1
            elif post.label == label:
                fn += 1
        by_label.append(LabelScore(label, tp, fp, fn))
    return ArmScore(name, correct, len(test), tuple(sorted(misses)), tuple(by_label))


def evaluate(posts: list[Post]) -> EvalReport:
    test = [post for post in posts if post.split == "test"]
    if not test:
        raise ValueError("no test rows")
    gate = {post.id: gate_label(post.text) for post in test}
    return EvalReport(gate=_arm("gate", test, gate))


def _ratio(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _arm_line(score: ArmScore) -> str:
    send = next(item for item in score.by_label if item.label == "send")
    return (
        f"{score.name:5}  acc {score.correct}/{score.total}"
        f"  send P {_ratio(send.precision)} R {_ratio(send.recall)}"
    )


def _miss_lines(score: ArmScore) -> list[str]:
    if not score.misses:
        return [f"{score.name} misses: none"]
    lines = [f"{score.name} misses (id gold -> predicted):"]
    lines.extend(f"  {post_id}  {gold} -> {guess}" for post_id, gold, guess in score.misses)
    return lines


def render_report(report: EvalReport) -> str:
    lines = [
        f"test rows: {report.test_rows}",
        _arm_line(report.gate),
        "",
        *_miss_lines(report.gate),
    ]
    return "\n".join(lines) + "\n"
