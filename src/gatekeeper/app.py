"""Local demo. Samples are recorded. An upload runs live, stays in memory, and is masked."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response

from gatekeeper import cv
from gatekeeper.compare import compare, impact
from gatekeeper.cv_samples import GOLD, STORIES, build
from gatekeeper.outreach import pack

HERE = Path(__file__).parent
MAX_JOB_CHARS = 20_000
BAD_PDF = "הקובץ לא נקרא. צריך PDF בלי סיסמה, עד 5 עמודים ועד 5MB."
NO_JOB = "לא מצאתי טקסט במשרה. אפשר להדביק את תיאור המשרה."
NO_NEEDS = "לא מצאתי במשרה כישורים או שנות ניסיון. אפשר להדביק תיאור מפורט יותר."
MODEL_DOWN = "ה-AI לא ענה. זו תקלה אצלנו, לא תשובה על הקובץ. אפשר לנסות שוב."
app = FastAPI()


def _read(upload: UploadFile) -> bytes:
    body = upload.file.read(cv.MAX_BYTES + 1)
    if len(body) > cv.MAX_BYTES:
        raise HTTPException(413, BAD_PDF)
    return body


def _pages(pdf: bytes) -> list[cv.Page]:
    try:
        return cv.read_pages(pdf, mask=True)
    except ValueError as exc:
        raise HTTPException(400, BAD_PDF) from exc


def _job_text(job: UploadFile | None, pasted: str) -> str:
    text = pasted
    if job is not None:
        body = _read(job)
        if body.startswith(b"%PDF"):
            text = "\n".join(page.text for page in _pages(body))
        else:
            text = body.decode("utf-8-sig", "replace")
    if not text.strip():
        raise HTTPException(400, NO_JOB)
    return text[:MAX_JOB_CHARS]


@app.get("/")
def home() -> FileResponse:
    return FileResponse(HERE / "index.html")


@app.get("/api/packet/{name}")
def packet(name: str) -> Response:
    if name not in GOLD:
        raise HTTPException(404)
    return Response(build(name), media_type="application/pdf")


@app.get("/api/samples")
def samples() -> dict:
    replay = json.loads((HERE / "replay.json").read_text(encoding="utf-8"))
    stories = []
    for name, story in STORIES.items():
        runs = replay["stories"][name]
        ours, first = runs["ours"], runs["without"][0]
        wrong = [abs((run["claimed_years"] or 0) - ours["years"]) >= 0.5 for run in runs["without"]]
        comparison = compare(first, ours, story["job"])
        stories.append(
            {
                "id": name,
                **story,
                "without": first,
                "ours": ours,
                "comparison": comparison,
                "impact": impact(first, ours, comparison),
                "outreach": pack(comparison, story["job"]),
                "tries": {"wrong_years": sum(wrong), "of": len(wrong)},
            }
        )
    return {"recorded_at": replay["recorded_at"], "models": replay["models"], "stories": stories}


@app.post("/api/run")
def run_upload(
    response: Response,
    candidate: Annotated[UploadFile | None, File()] = None,
    job: Annotated[UploadFile | None, File()] = None,
    job_text: Annotated[str, Form()] = "",
) -> dict:
    if candidate is None:
        raise HTTPException(400, "חסר קובץ של קורות חיים.")
    pdf = _read(candidate)
    _pages(pdf)  # refuse a bad file before paying for a call
    text = _job_text(job, job_text)
    try:
        needs = cv.read_job(text, cv.call_model)
    except cv.ModelError as exc:
        raise HTTPException(502, MODEL_DOWN) from exc
    if not needs["skills"] and not needs["min_years"]:
        raise HTTPException(400, NO_NEEDS)
    without = cv.run(pdf, cv.call_model, needs, mask=True, force_vlm=True)
    ours = cv.run(pdf, cv.call_model, needs, mask=True)
    if "model_error" in (without["error"], ours["error"]):
        raise HTTPException(502, MODEL_DOWN)
    response.headers["cache-control"] = "no-store"
    comparison = compare(without, ours, needs)
    return {
        "job": needs,
        "models": cv.MODELS,
        "without": without,
        "ours": ours,
        "comparison": comparison,
        "impact": impact(without, ours, comparison),
        "outreach": pack(comparison, needs),
    }
