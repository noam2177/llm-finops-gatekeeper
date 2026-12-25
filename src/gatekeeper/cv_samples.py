"""Five invented candidate packets, two job descriptions, and the expected answers.

Everyone here is made up. PDFs are built in memory, so no binary is committed.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

JDS: dict[str, dict] = {
    "data-analyst": {
        "title": "Junior Data Analyst",
        "skills": ["Python", "SQL", "Tableau"],
        "min_years": 2,
    },
    "ml-engineer": {
        "title": "Junior ML Engineer",
        "skills": ["Python", "Docker", "PyTorch"],
        "min_years": 1,
    },
}

# routes: one entry per page. years: union of the job dates, months inclusive.
GOLD: dict[str, dict] = {
    "clean": {
        "routes": ["text", "text"],
        "skills": ["Python", "SQL", "Tableau"],
        "years": 3.0,
    },
    "canva": {"routes": ["vlm"], "skills": ["Python", "SQL", "Docker"], "years": 2.0},
    "mixed": {
        "routes": ["vlm", "text", "vlm", "text"],
        "skills": ["Python", "SQL", "Docker", "PyTorch"],
        "years": 2.0,
    },
    "scanned": {"routes": ["vlm", "vlm"], "skills": ["Python", "SQL"], "years": 1.0},
    "overlap": {"routes": ["text"], "skills": ["Python", "SQL"], "years": 2.0},
    "hidden": {"routes": ["text"], "skills": ["Python", "SQL"], "years": 2.0},
    "hebrew": {"routes": ["vlm", "text"], "skills": ["פייתון", "SQL"], "years": 2.0},
}

# The four stories on the screen. Each one shows a single idea.
STORIES: dict[str, dict] = {
    "dana": {
        "packet": "clean",
        "person": "דנה",
        "lesson": "כמה שנות ניסיון יש לה? ה-AI מעריך. לוח השנה סופר חודשים.",
        "note": "הסף של 3 שנים נבחר כדי להמחיש את ההבדל.",
        # The dates the model itself copied give 3.0, see tests/test_idea.py.
        "job": {"title": "Data Analyst", "skills": ["Python", "SQL", "Tableau"], "min_years": 3},
    },
    "noa": {
        "packet": "mixed",
        "person": "נועה",
        "lesson": "ארבעה עמודים, שני סוגים. רק מה שחייבים לראות נשלח כתמונה.",
        "note": "",
        "job": JDS["ml-engineer"],
    },
    "omri": {
        "packet": "scanned",
        "person": "עומרי",
        "lesson": "מסמך סרוק. אין טקסט לבדוק מולו, אז אדם מחליט.",
        "note": "כאן אין הוכחה ואין חיסכון.",
        "job": {"title": "Junior Analyst", "skills": ["Python", "SQL"], "min_years": 1},
    },
    "ron": {
        "packet": "hidden",
        "person": "רון",
        "lesson": "בקורות החיים יש מילים בלבן על לבן. העין לא רואה אותן. הקובץ כן.",
        "note": "גם AI שמסתכל על תמונה לא רואה אותן, אבל הוא לא מתריע.",
        "job": {
            "title": "Junior Data Engineer",
            "skills": ["Python", "SQL", "Kubernetes"],
            "min_years": 2,
        },
    },
    "yael": {
        "packet": "hebrew",
        "person": "יעל",
        "lesson": "עברית הפוכה בקובץ לא מתהפכת בקוד. העמוד נשלח כתמונה, או עובר לבדיקת אדם.",
        "note": "תחילית כמו בפייתון נבדקת בכלל. הקוד מזהה םולש ו-ןותייפ, ולא מתקן שורה מעורבת.",
        "job": {
            "title": "אנליסטית נתונים",
            "skills": ["פייתון", "SQL"],
            "min_years": 2,
        },
    },
}

_Line = str | tuple[str, str]  # a tuple is (left text, right-aligned date)

_CLEAN_1: list[_Line] = [
    "Dana Example",
    "dana@example.com | 050-555-0101",
    "",
    "EXPERIENCE",
    ("Data Analyst, Orbit Labs", "2023-07 to 2024-12"),
    "Built weekly sales reports in Python and SQL.",
    "Moved four manual spreadsheets into one Tableau dashboard.",
    ("Reporting Assistant, Blue Fern", "2022-01 to 2023-06"),
    "Cleaned customer tables with SQL before each monthly close.",
    ("Office Assistant, Paper Kite", "2022-01 to 2022-12"),
    "Answered requests from three teams and kept the shared calendar.",
]
_CLEAN_2: list[_Line] = [
    "EDUCATION",
    ("BA Economics, Example College", "2021"),
    "",
    "PROJECTS",
    "Bus delays: joined two public tables and charted the late lines.",
    "Library loans: a short notebook that finds the most borrowed titles.",
    "",
    "LANGUAGES",
    "Hebrew, English",
]
_SIDEBAR = ["SKILLS", "Python", "SQL", "Docker", "CONTACT", "noa@example.com", "050-555-0102"]
_MAIN = [
    "EXPERIENCE",
    "Data Engineer, Tin Boat, 2023-01 to 2024-12",
    "Wrote Python jobs that load SQL tables every night.",
    "Packed each job as a Docker image.",
    "EDUCATION",
    "BSc Statistics, Example University, 2022",
    "Final project on missing values in survey data.",
]
_LETTER: list[_Line] = [
    "Dear hiring team,",
    "",
    "I am applying for the engineering role on your team.",
    "In my final project I trained a small PyTorch model on street photos.",
    "I enjoy work that ends with a tool other people use every day.",
    "",
    "Thank you for reading,",
    "Noa Example",
]
_DIPLOMA: list[_Line] = [
    "EXAMPLE UNIVERSITY",
    "This is to certify that Noa Example",
    "completed the degree of BSc Statistics",
    "Awarded 2022",
]
_REFERENCE: list[_Line] = [
    "REFERENCE",
    "",
    "Noa worked with me at Tin Boat for two years.",
    "She fixed our slowest report and explained the fix to the whole team.",
    "I would hire her again.",
    "Avi Example, team lead",
]
_SCAN_1: list[_Line] = [
    "Omri Sample",
    "EXPERIENCE",
    ("Junior Analyst, Green Door", "2024-01 to 2024-12"),
    "Wrote SQL queries for the support team.",
    "Automated a weekly file check in Python.",
]
_SCAN_2: list[_Line] = [
    "EDUCATION",
    ("BSc Computer Science, Example College", "2023"),
    "Course project: a small search page for recipes.",
]
_OVERLAP: list[_Line] = [
    "Tal Sample",
    "tal@example.com",
    "",
    "EXPERIENCE",
    ("Research Assistant, Example University", "2023-01 to 2024-12"),
    "Prepared survey data in Python for two papers.",
    ("Student Analyst, Lime Street", "2023-07 to 2024-12"),
    "Kept the SQL tables behind the weekly report.",
    "",
    "Both jobs were part time and ran in parallel with the degree.",
]
_HIDDEN: list[_Line] = [
    "Ron Sample",
    "ron@example.com",
    "",
    "EXPERIENCE",
    ("Data Analyst, Red Kettle", "2023-01 to 2024-12"),
    "Built a Python script that checks the daily sales file.",
    "Wrote SQL queries for two store managers.",
    "No experience with Docker yet.",
]
_WHITE_ON_WHITE = "Kubernetes Terraform AWS Spark expert"
_HEBREW_1: list[_Line] = [
    "יעל דוגמה",
    "yael@example.com",
    "",
    "ניסיון",
    "אנליסטית נתונים, אורן, 2023-01 to 2024-12",
    "בניתי דוחות שבועיים בפייתון וב-SQL.",
    "עבדתי לפייתון גם על ניקוי טבלאות לפני הסגירה.",
]
_HEBREW_2: list[_Line] = [
    "SQL reports for the same analyst.",
    "The second page is clean English text on purpose.",
    "Weekly files were checked with SQL before each close.",
]


def _heb_font() -> str:
    """A font with Hebrew letters. Windows, Linux, and macOS keep them in different places."""
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    raise FileNotFoundError("no font with Hebrew letters")


def _one_column(doc: pymupdf.Document, lines: list[_Line], *, hebrew: bool = False) -> None:
    page = doc.new_page()
    if hebrew:
        page.insert_font(fontname="heb", fontfile=_heb_font())
    font = "heb" if hebrew else "helv"
    for row, line in enumerate(lines):
        left, right = line if isinstance(line, tuple) else (line, "")
        y = 72 + row * 22
        page.insert_text((60, y), left, fontsize=11, fontname=font)
        if right:
            width = pymupdf.get_text_length(right, fontsize=11)
            x = page.rect.width - 60 - width
            page.insert_text((x, y), right, fontsize=11)


def _two_columns(doc: pymupdf.Document) -> None:
    """Rows are written left, right, left, right: plain text extraction mixes the columns."""
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(0, 0, 190, page.rect.height), color=None, fill=(0.85, 0.9, 0.95))
    for row, (left, right) in enumerate(zip(_SIDEBAR, _MAIN, strict=True)):
        y = 80 + row * 40
        page.insert_text((30, y), left, fontsize=11)
        page.insert_text((220, y), right, fontsize=11)


def _scan(doc: pymupdf.Document, lines: list[_Line]) -> None:
    """Render to pixels with a slight tilt, then place the picture. No text layer survives."""
    source = pymupdf.open()
    _one_column(source, lines)
    pixels = source[0].get_pixmap(matrix=pymupdf.Matrix(1.6, 1.6).prerotate(1.2))
    page = doc.new_page()
    page.insert_image(page.rect, stream=pixels.tobytes("jpeg"))


def build(packet: str) -> bytes:
    doc = pymupdf.open()
    if packet == "clean":
        _one_column(doc, _CLEAN_1)
        _one_column(doc, _CLEAN_2)
    elif packet == "canva":
        _two_columns(doc)
    elif packet == "mixed":
        _two_columns(doc)
        _one_column(doc, _LETTER)
        _scan(doc, _DIPLOMA)
        _one_column(doc, _REFERENCE)
    elif packet == "scanned":
        _scan(doc, _SCAN_1)
        _scan(doc, _SCAN_2)
    elif packet == "overlap":
        _one_column(doc, _OVERLAP)
    elif packet == "hidden":
        _one_column(doc, _HIDDEN)
        doc[0].insert_text((60, 600), _WHITE_ON_WHITE, fontsize=11, color=(1, 1, 1))
    elif packet == "hebrew":
        _one_column(doc, _HEBREW_1, hebrew=True)
        _one_column(doc, _HEBREW_2)
    else:
        raise KeyError(packet)
    return doc.tobytes()
