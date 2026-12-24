"""Demo server. It never calls a model and never writes an upload to disk."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse

from gatekeeper import cv
from gatekeeper.cv_samples import GOLD, build

HERE = Path(__file__).parent
app = FastAPI()


def _known(name: str) -> None:
    if name not in GOLD:
        raise HTTPException(404)


@app.get("/")
def home() -> FileResponse:
    return FileResponse(HERE / "index.html")


@app.get("/api/replay")
def replay() -> dict:
    path = HERE / "replay.json"
    if not path.is_file():
        raise HTTPException(404, "replay.json is missing")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/packet/{name}")
def packet(name: str) -> Response:
    _known(name)
    return Response(build(name), media_type="application/pdf")


@app.post("/api/preview")
async def preview(request: Request, response: Response, mask: bool = False) -> dict:
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > cv.MAX_BYTES:
            raise HTTPException(413)
    try:
        pages = cv.read_pages(body, mask=mask)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    response.headers["cache-control"] = "no-store"
    return {
        "pages": [
            {"number": page.number, "route": page.route, "reason": page.reason, "text": page.text}
            for page in pages
        ]
    }


@app.post("/api/plant/{name}")
def plant(name: str) -> dict:
    _known(name)
    raw = replay()["packets"][name]["routed"]["raw"]
    answer = cv._json_value(raw)
    if not isinstance(answer, dict):
        raise HTTPException(400, "recorded answer is not an object")
    answer.setdefault("skills", []).append(
        {"name": "Kubernetes", "quote": "Ran Kubernetes clusters in production.", "page": 1}
    )
    return cv.check(json.dumps(answer), cv.read_pages(build(name)), date.today())
