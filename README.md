# Gatekeeper — סינון לפני שמשלמים על מודל

שתי שכבות באותו ריפו.

**v1** מסנן מודעות דרושים בטקסט. שער בלי מודל זורק Senior ורעש. מה שנשאר הולך לחילוץ JSON: קודם מודל מקומי, אם הסכמה נשברת — ענן, ואם גם זה נכשל — אין פלט.

**v2** קורא תיק מועמד ב-PDF. כל עמוד מקבל מסלול: טקסט זול, או תמונה למודל ראייה. טענת כישור בלי ציטוט תואם נחסמת. טענה מסריקה הולכת לבדיקת אדם. שנות ניסיון נספרות מהתאריכים, וחפיפה נספרת פעם אחת.

המספרים של v2 הם הקלטה על **חמישה תיקים סינתטיים**. הם לא מדגם שוק, ולא דיוק של מודל על קורות חיים אמיתיים.

## v2 במספרים שנמדדו

הקלטה מ-24.12.2026, מודלים `glm-5.3-flash` לטקסט ו-`glm-4.6v` לראייה.

| | Baseline · כל עמוד כתמונה | Routed · ניתוב ושערים |
| --- | --- | --- |
| טוקנים | 13,873 | 8,618 |
| זמן | 28.89 שנ׳ | 28.01 שנ׳ |
| עלות | $0.004515 | $0.002899 |

על חמשת התיקים: כ-38% פחות טוקנים, כ-36% פחות עלות. הזמן כמעט זהה, כי מודל הטקסט עדיין חושב.

בתיק סרוק אין חיסכון: שני המסלולים שולחים תמונות. בתיק הנקי, Baseline טען 2.5 שנים והתאריכים נתנו 3.0 — השער סימן את הפער.

מה מותר להגיד: טענה בלי ציטוט תואם נחסמת, וטענה מסריקה הולכת לבדיקת אדם. לא "0 הזיות".

## הרצה

```text
pip install -e ".[dev]"
python -m gatekeeper eval
python -m gatekeeper benchmark --dry-run
pytest
uvicorn gatekeeper.app:app --port 8765
```

הדמו: http://127.0.0.1:8765  
השרת לא קורא למודל. הוא מציג את `src/gatekeeper/replay.json`. העלאת PDF מראה ניתוב בלבד, בלי שמירה לדיסק.

eval ו-pytest לא צריכים מפתח. בסוויטה יש 149 בדיקות.

הקלטה מחדש דורשת `GATEKEEPER_CLOUD_API_KEY`:

```text
python -m gatekeeper.cv src/gatekeeper/replay.json
```

## v1 · מבחן קפוא

40 שורות בקובץ. 16 מהן מבחן. השער צודק ב-13 מתוך 16.

65 אחוז פחות קריאות ענן הוא dry-run על קבצים סינתטיים עם מוק, לא דיוק של מודל. ראו docs/benchmark_results.md.

| id | זהב | השער |
| --- | --- | --- |
| he_eight_years | drop_senior | send |
| he_mafteach_key | drop_noise | send |
| he_student_no_anchor | send | drop_noise |

«לא בכיר» ו«ולא בכיר» ו-not a senior עוברים. senior או בכיר בהמשך המודעה נשאר חסימה. שורת שמונה שנים עוברת כי אין בה senior או בכיר. מודעת סטודנט בלי מפתח, דאטה, אנליסט או ג'וניור נופלת כרעש. «מפתח המפה» עובר כי המילה מפתח נספרת כתפקיד.

```text
python -m gatekeeper extract --file data/fixtures/sample_escalation.txt --dry-run --explain
```

תיאור מלא בעברית ובאנגלית: [docs/PROJECT.md](docs/PROJECT.md).

PyMuPDF ברישיון AGPL. שאר הריפו MIT, כמו קודם.

---

# Gatekeeper — filter before you pay for a model

Two layers in one repo.

**v1** filters job-posting text. A CPU gate drops Senior roles and noise. Remaining text goes to JSON extraction: local model first, cloud only if the schema fails, no output if both fail.

**v2** reads a candidate PDF. Each page is routed to cheap text or to a vision model. A skill claim without a matching quote is blocked. A claim from a scan goes to a person. Years of experience come from the dates; overlap is counted once.

v2 numbers are a recording of **five synthetic packets**. They are not a market sample.

## Measured v2 recording

24 Dec 2026. Text: `glm-5.3-flash`. Vision: `glm-4.6v`.

On five packets, Routed used about 38% fewer tokens and 36% less cost than sending every page as an image. Wall time was almost the same. A fully scanned packet saves nothing. On the clean packet the vision baseline claimed 2.5 years; the dates give 3.0.

Allowed claim: a skill without a matching quote is blocked, and a claim from a scan goes to a person.

## Run

```text
pip install -e ".[dev]"
pytest
uvicorn gatekeeper.app:app --port 8765
```

The demo server does not call a model. Upload shows routing only, and the file is not stored.

Full write-up: [docs/PROJECT.md](docs/PROJECT.md).

PyMuPDF is AGPL. The rest of the repo stays MIT.
