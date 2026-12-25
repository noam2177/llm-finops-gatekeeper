"""Read a PDF page by page: hide mail and phone, drop unseen text, pick text or picture."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass

import pymupdf

MAX_BYTES, MAX_PAGES = 5 * 1024 * 1024, 5
# Phone class uses a plain space, not \s: \s would swallow a year on the line above.
_PII = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|\+?\d[\d ()-]{7,}\d")
_DATEISH = re.compile(r"(19|20)\d\d")
MIN_TEXT = 40  # characters; a page with less has no usable text layer
MIN_CONTRAST = 24  # of 255; a flatter area shows no letters
DPI = 100
_HEBREW_WORD = re.compile(r"[\u0590-\u05ff]+")
_FINAL = set("ךםןףץ")


def reversed_hebrew(text: str) -> bool:
    """True when Hebrew words start with a final letter, like םולש. Do not reverse the string."""
    words = _HEBREW_WORD.findall(text)
    hits = [word for word in words if word[0] in _FINAL]
    return len(hits) >= 2 or (len(hits) == 1 and len(words) <= 3)


@dataclass(frozen=True)
class Page:
    number: int
    route: str
    reason: str
    text: str
    png: bytes | None = None
    hidden: str = ""  # text that is in the file but cannot be seen


def _is_phone_or_mail(hit: str) -> bool:
    return "@" in hit or (len(re.sub(r"\D", "", hit)) >= 9 and not _DATEISH.match(hit))


def _is_hidden(box: pymupdf.Rect, pixels: bytes, width: int, height: int) -> bool:
    """True when the area where the letters should be is one flat color, or off the page."""
    scale = DPI / 72
    trim = box.height / 4  # skip the edges, where the next line may touch
    left, right = max(0, int(box.x0 * scale)), min(width, int(box.x1 * scale) + 1)
    top = max(0, int((box.y0 + trim) * scale))
    bottom = min(height, int((box.y1 - trim) * scale) + 1)
    if left >= right or top >= bottom:
        return True
    rows = [pixels[y * width + left : y * width + right] for y in range(top, bottom)]
    return max(map(max, rows)) - min(map(min, rows)) < MIN_CONTRAST


def _lines(page: pymupdf.Page) -> tuple[list[tuple[tuple, str]], list[str]]:
    """Visible lines with their boxes, and the hidden pieces of text."""
    picture = page.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY)
    pixels = picture.samples
    visible, hidden = [], []
    for block in page.get_text("dict")["blocks"]:
        # Walk lines, not blocks: a block can glue two columns into one box.
        for line in block.get("lines", []):
            seen = ""
            for span in line["spans"]:
                box = pymupdf.Rect(span["bbox"]) * page.rotation_matrix
                if span["text"].strip() and _is_hidden(box, pixels, picture.width, picture.height):
                    hidden.append(span["text"].strip())
                else:
                    seen += span["text"]
            if seen.strip():
                visible.append((line["bbox"], seen))
    return visible, hidden


def _columns(lines: list[tuple[tuple, str]]) -> bool:
    side = 0
    for box, text in lines:
        if _DATEISH.search(text):
            continue
        if any(
            other[2] + 15 < box[0] and other[1] < box[3] and box[1] < other[3] for other, _ in lines
        ):
            side += 1
    return side >= 3


def read_pages(pdf: bytes, *, mask: bool = False, force_vlm: bool = False) -> list[Page]:
    if not pdf.startswith(b"%PDF") or len(pdf) > MAX_BYTES:
        raise ValueError("not a PDF, or larger than 5MB")
    try:
        doc = pymupdf.open(stream=pdf, filetype="pdf")
    except Exception as exc:
        raise ValueError("unreadable PDF") from exc
    if doc.needs_pass or not 1 <= len(doc) <= MAX_PAGES:
        raise ValueError("locked, empty, or more than 5 pages")
    pages: list[Page] = []
    for number, page in enumerate(doc, start=1):
        if mask:
            for hit in {match.group(0).strip() for match in _PII.finditer(page.get_text())}:
                if _is_phone_or_mail(hit):
                    for box in page.search_for(hit):
                        page.add_redact_annot(box, fill=(0, 0, 0))
            page.apply_redactions()
        lines, hidden = _lines(page)
        text = "\n".join(line for _, line in lines) if hidden else page.get_text().strip()
        if len(text) < MIN_TEXT:
            route, reason = ("withheld" if mask else "vlm"), "no text layer"
        elif reversed_hebrew(text):
            route, reason = ("withheld" if mask else "vlm"), "reversed hebrew"
        elif _columns(lines):
            route, reason = "vlm", "two columns"
        elif force_vlm:
            route, reason = "vlm", "forced"
        else:
            route, reason = "text", "clean text"
        png = page.get_pixmap(dpi=DPI).tobytes("png") if route == "vlm" else None
        pages.append(Page(number, route, reason, text, png, " ".join(hidden)))
    return pages


def build_content(pages: list[Page]) -> list[dict]:
    out: list[dict] = []
    for page in pages:
        if page.route == "text":
            out.append({"type": "text", "text": f"Page {page.number}:\n{page.text}"})
        elif page.route == "vlm":
            out.append({"type": "text", "text": f"Page {page.number} is the next picture."})
            blob = base64.b64encode(page.png or b"").decode()
            out.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{blob}"}})
        else:
            out.append({"type": "text", "text": f"Page {page.number} was withheld."})
    return out
