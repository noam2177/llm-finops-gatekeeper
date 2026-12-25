"""Plain checks on a model answer: the quote is on the page, months are counted once."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date

from pydantic import BaseModel

from gatekeeper.model import JOB_PROMPT, ModelError, Reply
from gatekeeper.pages import _PII, MIN_TEXT, Page, _is_phone_or_mail, reversed_hebrew
from gatekeeper.pipeline.validation import _json_value

_NEGATED = re.compile(
    r"\b(?:no|not|never|without|lacks?|lacking|(?:did|have|has|do|does)n['’]t)\b"
    r"|(?<!\w)(?:לא|אין|ללא|בלי|מעולם)(?!\w)"
)
_YEAR_WORDS = {"שנה": 1, "שנתיים": 2, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


class JobAd(BaseModel):
    title: str = ""
    skills: list[str]
    min_years: float | None = None
    years_quote: str = ""


class Skill(BaseModel):
    name: str
    quote: str
    page: int


class Job(BaseModel):
    title: str
    start: str
    end: str | None = None
    page: int


class Candidate(BaseModel):
    skills: list[Skill]
    jobs: list[Job]
    years_experience: float | None = None


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


_PREFIX = "בלמכשוה"


def mentions(name: str, text: str) -> bool:
    """Whole word only, so C is not found in C++. One Hebrew prefix is fine: בפייתון."""
    name = _norm(name)
    pattern = rf"(?<![\w+#])[{_PREFIX}]?{re.escape(name)}(?![\w+#])"
    return bool(name) and re.search(pattern, _norm(text)) is not None


def _spans_lines(
    quote: str, lines: list[str], first: bool = True, seen: set[tuple[str, bool]] | None = None
) -> bool:
    """The quote is one line, or the end of a line, then whole lines, then a line start.

    On a two-column page the lines of one column are not next to each other in the text.
    ``seen`` stops the same remainder from being tried twice, so a repeated line cannot loop.
    """
    seen = set() if seen is None else seen
    key = (quote, first)
    if not quote or key in seen:
        return False
    seen.add(key)
    if any(quote in line if first else line.startswith(quote) for line in lines):
        return True
    for line in lines:
        words = line.split()
        for start in range(len(words) if first else 1):
            piece = " ".join(words[start:]) + " "
            rest = quote[len(piece) :]
            if rest != quote and quote.startswith(piece) and _spans_lines(rest, lines, False, seen):
                return True
    return False


def _skill_status(claim: Skill, pages: list[Page]) -> tuple[str, str]:
    """Return (status, reason): verified, unverified (a person looks), or blocked."""
    quote = _norm(claim.quote)
    if not mentions(claim.name, quote) or not 1 <= claim.page <= len(pages):
        return "blocked", "no_quote"
    page = pages[claim.page - 1]
    text = _norm(page.text)
    if reversed_hebrew(page.text):
        return "unverified", "reversed"
    if len(text) < MIN_TEXT:
        return "unverified", "scan"
    lines = [_norm(line) for line in page.text.splitlines() if line.strip()]
    if quote not in text and not (page.route == "vlm" and _spans_lines(quote, lines)):
        return "blocked", "hidden" if quote in _norm(page.hidden) else "no_quote"
    # Read the whole line: a quote can be cut right after the word "no".
    around = [line for line in lines if quote in line or line in quote]
    if any(_NEGATED.search(piece) for piece in [quote, *around]):
        return "unverified", "negated"
    return "verified", "quote_found"


def _months(job: Job, pages: list[Page], today: date) -> set[int]:
    if not 1 <= job.page <= len(pages):
        return set()
    text = _norm(pages[job.page - 1].text)
    try:
        start = date.fromisoformat(job.start + "-01")
        end = date.fromisoformat(job.end + "-01") if job.end else today
    except ValueError:
        return set()
    if end < start:
        return set()
    if len(text) >= MIN_TEXT and not reversed_hebrew(pages[job.page - 1].text):
        needed = [_norm(job.title), job.start[:4]] + ([job.end[:4]] if job.end else [])
        if not all(item in text for item in needed):
            return set()
    return set(range(start.year * 12 + start.month, end.year * 12 + end.month + 1))


_RANGE = re.compile(r"(20\d\d)-(0[1-9]|1[0-2])\s*(?:to|-|–|עד)\s*(20\d\d)-(0[1-9]|1[0-2])")


def _line_receipt(skill: str, pages: list[Page]) -> dict | None:
    """A skill closes in code only with a full visible line and no negation."""
    for page in pages:
        if page.route != "text":
            continue
        for line in page.text.splitlines():
            if not mentions(skill, line):
                continue
            if _NEGATED.search(_norm(line)):
                return None
            return {
                "name": skill,
                "quote": line.strip(),
                "page": page.number,
                "status": "verified",
                "reason": "quote_found",
            }
    return None


def _range_months(pages: list[Page]) -> set[int]:
    months: set[int] = set()
    for page in pages:
        if page.route != "text":
            continue
        for start_y, start_m, end_y, end_m in _RANGE.findall(page.text):
            start = int(start_y) * 12 + int(start_m)
            end = int(end_y) * 12 + int(end_m)
            if end >= start:
                months |= set(range(start, end + 1))
    return months


def close_from_text(pages: list[Page], jd: dict) -> dict | None:
    """Close a clean text file in code. None means the model still has to look."""
    if not pages or any(page.route != "text" for page in pages):
        return None
    skills = []
    for skill in jd["skills"]:
        receipt = _line_receipt(skill, pages)
        if receipt is None:
            return None
        skills.append(receipt)
    months = _range_months(pages)
    if jd.get("min_years") and not months:
        return None
    years = round(len(months) / 12, 1)
    return {
        "skills": skills,
        "years": years,
        "years_to_check": False,
        "claimed_years": None,
        "years_corrected": False,
    }


def remainder_note(pages: list[Page], jd: dict) -> str:
    found = [skill for skill in jd["skills"] if _line_receipt(skill, pages)]
    missing = [skill for skill in jd["skills"] if skill not in found]
    return (
        "Already found in the file, do not invent these: "
        + (", ".join(found) or "none")
        + ". Extract only these remaining skills if present: "
        + (", ".join(missing) or "none")
        + ". Still extract jobs and years_experience."
    )


def check(raw: str, pages: list[Page], today: date) -> dict:
    data = Candidate.model_validate(_json_value(raw))
    months: set[int] = set()
    from_scan = False
    for job in data.jobs:
        worked = _months(job, pages, today)
        months |= worked
        if worked:
            page_text = pages[job.page - 1].text
            from_scan |= len(_norm(page_text)) < MIN_TEXT or reversed_hebrew(page_text)
    years = round(len(months) / 12, 1)
    claimed = data.years_experience
    skills = []
    for skill in data.skills:
        status, reason = _skill_status(skill, pages)
        skills.append({**skill.model_dump(), "status": status, "reason": reason})
    return {
        "skills": skills,
        "years": years,
        "years_to_check": from_scan,
        "claimed_years": claimed,
        "years_corrected": claimed is not None and abs(claimed - years) >= 0.5,
    }


def claims(raw: str) -> Candidate | None:
    """What the model said, with no check at all."""
    try:
        return Candidate.model_validate(_json_value(raw))
    except ValueError:
        return None


def read_job(text: str, call: Callable[..., Reply]) -> dict:
    """Read the requirements from the ad. They need a receipt as well."""
    text = _PII.sub(lambda hit: "[hidden]" if _is_phone_or_mail(hit[0]) else hit[0], text)
    reply = call("text", [{"type": "text", "text": text}], system=JOB_PROMPT)
    try:
        ad = JobAd.model_validate(_json_value(reply.text))
    except ValueError as exc:
        raise ModelError("bad job answer") from exc
    skills: dict[str, str] = {}
    for name in ad.skills:
        if mentions(name, text):
            skills.setdefault(_norm(name), name.strip())
    quote = _norm(ad.years_quote)
    numbers = {float(number) for number in re.findall(r"\d+(?:\.\d+)?", quote)}
    numbers |= {float(value) for word, value in _YEAR_WORDS.items() if mentions(word, quote)}
    proven = bool(quote) and quote in _norm(text) and ad.min_years in numbers
    return {
        "title": ad.title.strip()[:80],
        "skills": list(skills.values()),
        "min_years": ad.min_years if proven else 0.0,
    }
