"""Put what the AI said next to what has a receipt. Pure code: no model, no network.

The "without" side reads only the raw answer. It never sees our checks.
"""

from __future__ import annotations

from gatekeeper.cv import Candidate, claims, mentions

_RANK = {"verified": 0, "unverified": 1, "blocked": 2}


def _unread(ours: dict) -> str | None:
    """Why a missing item may still be there: we did not read everything."""
    if any(page["route"] == "withheld" for page in ours["pages"]):
        return "withheld"
    return "no_answer" if ours["error"] else None


def _skill_row(skill: str, said: Candidate | None, ours: dict) -> dict:
    items = [item for item in ours["skills"] if mentions(skill, item["name"])]
    best = min(items, key=lambda item: _RANK[item["status"]], default=None)
    if best and best["status"] == "verified":
        result, reason = "proven", best["reason"]
    elif best and best["status"] == "unverified":
        result, reason = "person", best["reason"]
    elif _unread(ours):
        result, reason = "person", _unread(ours)
    elif any(mentions(skill, page["hidden"]) for page in ours["pages"]):
        result, reason, best = "missing", "hidden", None
    else:
        result, reason = "missing", best["reason"] if best else "not_claimed"
    return {
        "kind": "skill",
        "label": skill,
        "said": bool(said) and any(mentions(skill, item.name) for item in said.skills),
        "said_value": None,
        "ours": result,
        "our_value": None,
        "reason": reason,
        "quote": best["quote"] if best else "",
        "page": best["page"] if best else None,
    }


def _years_row(need: float, said: Candidate | None, ours: dict) -> dict:
    claimed = said.years_experience if said else None
    if ours["years_to_check"]:
        reversed_page = any(page.get("reason") == "reversed hebrew" for page in ours["pages"])
        result, reason = "person", "reversed" if reversed_page else "scan"
    elif ours["years"] >= need:
        result, reason = "proven", "dates"
    elif _unread(ours):
        result, reason = "person", _unread(ours)
    else:
        result, reason = "missing", "dates"
    return {
        "kind": "years",
        "label": "שנת ניסיון" if need == 1 else f"{need:g} שנות ניסיון",
        "said": claimed is not None and claimed >= need,
        "said_value": claimed,
        "ours": result,
        "our_value": ours["years"],
        "reason": reason,
        "quote": "",
        "page": None,
    }


def _saving(without: dict, ours: dict) -> int | None:
    """Percent of cost saved. None when no page took the cheap path."""
    before, after = without["usage"]["cost_usd"], ours["usage"]["cost_usd"]
    if not before or not any(page["route"] == "text" for page in ours["pages"]):
        return None
    return round(100 * (1 - after / before))


def compare(without: dict, ours: dict, job: dict) -> dict:
    said = claims(without["raw"])
    rows = [_skill_row(skill, said, ours) for skill in job["skills"]]
    if job["min_years"]:
        rows.append(_years_row(job["min_years"], said, ours))

    def labels(said_it: bool, proven: bool) -> list[str]:
        return [
            row["label"]
            for row in rows
            if row["said"] == said_it and (row["ours"] == "proven") == proven
        ]

    results = {row["ours"] for row in rows}
    verdict = "person" if "person" in results else "gap" if "missing" in results else "match"
    if said is None:
        without_verdict = "none"
    else:
        without_verdict = "match" if all(row["said"] for row in rows) else "gap"
    return {
        "without": without_verdict,
        "ours": verdict,
        "rows": rows,
        "groups": {
            "ai_only": labels(True, False),
            "both": labels(True, True),
            "receipt_only": labels(False, True),
            "person": [row["label"] for row in rows if row["ours"] == "person"],
        },
        "hidden": [page["hidden"] for page in ours["pages"] if page["hidden"]],
        "saving_pct": _saving(without, ours),
    }


def impact(without: dict, ours: dict, comparison: dict) -> str:
    """One line a person can read in a few seconds: what changed against the plain pipeline."""
    bits: list[str] = []
    years = next((row for row in comparison["rows"] if row["kind"] == "years"), None)
    if years and years["said_value"] != years["our_value"]:
        said = "לא אמר" if years["said_value"] is None else f"{years['said_value']:g}"
        bits.append(f"נתפסה טעות בשנים: ה-AI אמר {said}, לפי התאריכים {years['our_value']:g}")
    person = comparison["groups"]["person"]
    blocked = [label for label in comparison["groups"]["ai_only"] if label not in person]
    if blocked:
        bits.append("נחסמו טענות בלי קבלה: " + ", ".join(blocked))
    if comparison["hidden"]:
        bits.append("נמצא טקסט שלא רואים בעמוד")
    if person:
        bits.append("עברו לבדיקה: " + ", ".join(person))
    if not ours["usage"]["prompt_tokens"] and ours["status"] == "ok":
        bits.append("הקוד סגר את הקובץ בלי קריאה למודל")
    saving = comparison["saving_pct"]
    if saving is not None:
        bits.append(f"העלות ירדה ב-{saving}%" if saving >= 0 else f"העלות עלתה ב-{-saving}%")
    before, after = without["usage"]["seconds"], ours["usage"]["seconds"]
    if before and after and before != after:
        bits.append(f"זמן: {before:g} מול {after:g} שניות")
    if not bits:
        return "מול פייפליין רגיל: הבדיקה לא שינתה את התשובה."
    return "מול פייפליין רגיל: " + ". ".join(bits) + "."
