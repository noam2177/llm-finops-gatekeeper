"""Score the CPU gate and a word model on hand-labeled posts.

The word model is TF-IDF (1–2 grams) plus logistic regression, fit on the train
split only. ponytail: a few dozen hand-written rows; add labels before a
different model, not embeddings.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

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
    words: ArmScore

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


def word_labels(posts: list[Post]) -> dict[str, str]:
    """Predict test ids. Train rows are the only ones the vectorizer sees."""
    train = [post for post in posts if post.split == "train"]
    test = [post for post in posts if post.split == "test"]
    if not train or not test:
        raise ValueError("need both train and test rows")
    # Default token pattern drops a one-character digit, so «8 שנים» loses the 8.
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), token_pattern=r"(?u)\b[\w']+\b")
    model = LogisticRegression(max_iter=1000, random_state=0)
    train_x = vectorizer.fit_transform([post.text for post in train])
    model.fit(train_x, [post.label for post in train])
    predicted = model.predict(vectorizer.transform([post.text for post in test]))
    return {post.id: str(label) for post, label in zip(test, predicted, strict=True)}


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
    return EvalReport(
        gate=_arm("gate", test, gate),
        words=_arm("words", test, word_labels(posts)),
    )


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
    if report.words.correct > report.gate.correct:
        verdict = "words beats the gate on this test."
    elif report.words.correct < report.gate.correct:
        verdict = "words does not beat the gate on this test."
    else:
        verdict = "words ties the gate on this test."
    lines = [
        f"test rows: {report.test_rows}",
        _arm_line(report.gate),
        _arm_line(report.words),
        "",
        *_miss_lines(report.gate),
        "",
        *_miss_lines(report.words),
        "",
        verdict,
    ]
    return "\n".join(lines) + "\n"
