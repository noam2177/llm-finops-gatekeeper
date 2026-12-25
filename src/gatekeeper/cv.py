"""Every claim needs a receipt: the model claims, plain code checks, a person decides.

Four checks that are not AI:
- receipt: the quote is really on the page
- calendar: months of work are counted once, even when jobs overlap
- eye: text that cannot be seen on the page does not count
- cheap path: a page with clean text is not sent as a picture

A receipt proves that the file says it. It does not prove that it is true.

This file is the public door. Pages, checks, and the model call live next to it.
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

from gatekeeper.checks import (
    Candidate,
    Job,
    JobAd,
    Skill,
    _line_receipt,
    _spans_lines,
    check,
    claims,
    close_from_text,
    mentions,
    read_job,
    remainder_note,
)
from gatekeeper.model import (
    JOB_PROMPT,
    MODELS,
    PRICES,
    PROMPT,
    TIMEOUT,
    ModelError,
    Reply,
    call_model,
)
from gatekeeper.pages import (
    DPI,
    MAX_BYTES,
    MAX_PAGES,
    MIN_CONTRAST,
    MIN_TEXT,
    Page,
    build_content,
    read_pages,
    reversed_hebrew,
)

MAX_CALLS = 2  # one text try, then one retry with pictures. Never more.

__all__ = [
    "DPI",
    "JOB_PROMPT",
    "MAX_BYTES",
    "MAX_CALLS",
    "MAX_PAGES",
    "MIN_CONTRAST",
    "MIN_TEXT",
    "MODELS",
    "PRICES",
    "PROMPT",
    "TIMEOUT",
    "Candidate",
    "Job",
    "JobAd",
    "ModelError",
    "Page",
    "Reply",
    "Skill",
    "_spans_lines",
    "build_content",
    "call_model",
    "check",
    "claims",
    "close_from_text",
    "mentions",
    "read_job",
    "read_pages",
    "reversed_hebrew",
    "run",
]


def _match(report: dict, jd: dict) -> dict:
    def names(status: str) -> set[str]:
        return {item["name"].casefold() for item in report["skills"] if item["status"] == status}

    found = [skill for skill in jd["skills"] if skill.casefold() in names("verified")]
    to_check = [
        skill
        for skill in jd["skills"]
        if skill.casefold() in names("unverified") and skill not in found
    ]
    return {
        "found": found,
        "to_check": to_check,
        "missing": [skill for skill in jd["skills"] if skill not in found + to_check],
        "enough_years": report["years"] >= jd["min_years"],
    }


def _empty() -> dict:
    return {
        "skills": [],
        "years": 0.0,
        "years_to_check": False,
        "claimed_years": None,
        "years_corrected": False,
    }


def _merge_code_skills(report: dict, pages: list, jd: dict) -> dict:
    """Keep a code receipt when the remainder answer left that skill out."""
    verified = {
        item["name"].casefold() for item in report["skills"] if item["status"] == "verified"
    }
    kept = [
        item
        for item in report["skills"]
        if item["status"] == "verified"
        or item["name"].casefold() not in {skill.casefold() for skill in jd["skills"]}
    ]
    extra = []
    for skill in jd["skills"]:
        receipt = _line_receipt(skill, pages)
        if receipt and skill.casefold() not in verified:
            extra.append(receipt)
    return {**report, "skills": [*kept, *extra]}


def run(
    pdf: bytes,
    call: Callable[[str, list[dict]], Reply],
    jd: dict,
    *,
    force_vlm: bool = False,
    mask: bool = False,
    today: date | None = None,
) -> dict:
    today = today or date.today()
    started = time.perf_counter()
    pages = read_pages(pdf, mask=mask, force_vlm=force_vlm)
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0.0}
    report, raw, escalated, error = None, "", False, "nothing_to_read"
    calls = 0
    closed = None if force_vlm else close_from_text(pages, jd)
    if closed:
        report, error = closed, None
    while not closed and calls < MAX_CALLS and any(page.route != "withheld" for page in pages):
        calls += 1
        kind = "vision" if any(page.route == "vlm" for page in pages) else "text"
        raw, error = "", None
        try:
            content = build_content(pages)
            if kind == "text" and not force_vlm:
                content = [{"type": "text", "text": remainder_note(pages, jd)}, *content]
            reply = call(kind, content)
            raw = reply.text
            usage["prompt_tokens"] += reply.prompt_tokens
            usage["completion_tokens"] += reply.completion_tokens
            price = PRICES[kind]
            usage["cost_usd"] += (
                reply.prompt_tokens * price[0] + reply.completion_tokens * price[1]
            ) / 1e6
            report = check(raw, pages, today)
            if kind == "text" and not force_vlm:
                report = _merge_code_skills(report, pages, jd)
            unused = not report["years"] and all(
                item["status"] == "blocked" for item in report["skills"]
            )
            if unused:
                report, error = None, "bad_answer"
        except ModelError:
            report, error = None, "model_error"
        except ValueError:  # covers broken JSON and a wrong schema
            report, error = None, "bad_answer"
        if report or calls >= MAX_CALLS or all(page.route != "text" for page in pages):
            break
        pages, escalated = read_pages(pdf, mask=mask, force_vlm=True), True
    status = "ok" if report else "abstain"
    report = report or _empty()
    usage["seconds"] = round(time.perf_counter() - started, 2)
    return {
        "status": status,
        "error": error,
        "escalated": escalated,
        "pages": [
            {
                "number": page.number,
                "route": page.route,
                "reason": page.reason,
                "hidden": page.hidden,
            }
            for page in pages
        ],
        **report,
        "match": _match(report, jd),
        "usage": usage,
        "raw": raw,
    }


def record(path: Path) -> None:
    """Record the five stories once. The first run without checks is the one on the screen."""
    from gatekeeper.cv_samples import STORIES, build

    stories = {}
    for name, story in STORIES.items():
        print(f"record {name}", flush=True)
        pdf, job = build(story["packet"]), story["job"]
        tries = 3 if name == "dana" else 1
        stories[name] = {
            "without": [run(pdf, call_model, job, force_vlm=True) for _ in range(tries)],
            "ours": run(pdf, call_model, job),
        }
    recorded_at = datetime.now(UTC).isoformat(timespec="seconds")
    out = {"recorded_at": recorded_at, "models": MODELS, "stories": stories}
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
