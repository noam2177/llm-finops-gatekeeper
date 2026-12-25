"""A short note to a recruiter. Only facts that already have a receipt may appear."""

from __future__ import annotations

from gatekeeper.checks import mentions


def facts(comparison: dict, job: dict) -> list[str]:
    lines = []
    for row in comparison["rows"]:
        if row["ours"] != "proven":
            continue
        if row["kind"] == "years":
            lines.append(f"{row['our_value']:g} years of work, counted from the dates")
        elif row["quote"]:
            lines.append(f"{row['label']}: {row['quote']}")
        else:
            lines.append(row["label"])
    title = job.get("title") or "the role"
    return [f"Role: {title}", *lines]


def draft(comparison: dict, job: dict) -> str:
    proven = facts(comparison, job)
    if len(proven) == 1:
        return "I read the requirements. I do not yet have a receipt I can attach."
    body = " ".join(proven[1:])
    return f"Regarding {job.get('title') or 'the role'}: {body}."


def gate(text: str, comparison: dict, job: dict) -> dict:
    blocked = [
        row["label"]
        for row in comparison["rows"]
        if row["kind"] == "skill" and row["ours"] != "proven" and mentions(row["label"], text)
    ]
    years = next((row for row in comparison["rows"] if row["kind"] == "years"), None)
    if years and years["ours"] != "proven":
        value = years["our_value"]
        if value is not None and mentions(
            str(int(value)) if value == int(value) else str(value), text
        ):
            blocked.append(years["label"])
    return {"ok": not blocked, "blocked": blocked, "text": text}


def pack(comparison: dict, job: dict) -> dict:
    text = draft(comparison, job)
    return gate(text, comparison, job)
