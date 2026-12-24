# Gatekeeper · תיאור הפרויקט

עדכון: 24 בדצמבר 2026  
ריפו: https://github.com/noam2177/llm-finops-gatekeeper  
ענף: `project/llm-finops-gatekeeper`

## עברית

### מה זה

Gatekeeper הוא מסנן לפני מודל. קודם כלל זול על המעבד או על מבנה הקובץ. רק מה שנשאר הולך למודל. טענה שהמקור לא תומך בה לא עוברת הלאה.

יש שתי שכבות:

1. **v1 — מודעות דרושים.** טקסט נכנס. שער זורק משרות Senior ורעש. מודל מקומי מחלץ JSON. ענן רק אם הסכמה נשברת. אם שתי השכבות נכשלות, אין פלט.
2. **v2 — תיק מועמד ב-PDF.** כל עמוד נבדק לבד. עמוד עם טקסט נקי נשלח כטקסט. עמוד בשני טורים, או סריקה בלי שכבת טקסט, נשלח כתמונה. אחר כך שני שערים: ציטוט לכל כישור, וספירת חודשים מהתאריכים.

המשתמש של הדמו הוא מגייסת. היא בוחרת תיק סינתטי ומשרה, ורואה Baseline מול Routed.

### מה רץ היום

- חמישה תיקי PDF סינתטיים: נקי, Canva בשני טורים, תיק מעורב, סריקה, ושתי משרות חופפות.
- שני תיאורי משרה קבועים.
- מסך מקומי: `uvicorn gatekeeper.app:app --port 8765`.
- השרת הציבורי/המקומי של הדמו לא קורא למודל. הוא מציג הקלטה.
- העלאת PDF מראה רק ניתוב עמודים. הקובץ לא נשמר ולא נשלח למודל.
- כפתור "שתול טענה שקרית" מוסיף Kubernetes עם ציטוט שלא קיים. השער חוסם.

### מספרים

**v1, נעול בטסטים**

- השער צודק ב-13 מתוך 16 מודעות מבחן שכתבתי ידנית.
- 65% פחות קריאות ענן הוא dry-run עם מוק על 20 קבצי טקסט. זה לא דיוק של מודל.

**v2, הקלטה על חמישה תיקים סינתטיים, 24.12.2026**

| | Baseline | Routed |
| --- | --- | --- |
| טוקנים | 13,873 | 8,618 |
| זמן | 28.89 שנ׳ | 28.01 שנ׳ |
| עלות | $0.004515 | $0.002899 |

Routed חסך כ-38% טוקנים וכ-36% עלות. הזמן כמעט לא זז. בתיק סרוק אין חיסכון.

בתיק הנקי, מסלול התמונה טען 2.5 שנות ניסיון. התאריכים נותנים 3.0. השער סימן את הפער.

בסריקה אין טקסט להשוות אליו. הכישורים יוצאים `unverified` והולכים לבדיקת אדם.

אסור לכתוב "0 הזיות". מותר לכתוב: טענה בלי ציטוט תואם נחסמת, וטענה מסריקה הולכת לבדיקת אדם.

### איך v2 עובד

```text
PDF → ניתוב עמוד → קריאה אחת למודל → שערי ראיה וזמן → תוצאה
                 text / vlm / withheld
                 נכשל? פעם אחת שוב, כל העמודים כתמונות. נכשל שוב? abstain
```

Baseline הוא אותו קוד עם `force_vlm=True`.

קבצים חדשים:

- `src/gatekeeper/cv.py` — ניתוב, קריאה, שערים
- `src/gatekeeper/app.py` — שרת הדמו
- `src/gatekeeper/index.html` — המסך
- `src/gatekeeper/cv_samples.py` — התיקים הסינתטיים
- `src/gatekeeper/replay.json` — ההקלטה
- `tests/test_cv.py`, `tests/test_app.py`

v1 לא השתנה. 81 הבדיקות הישנות נשארו. סה״כ 149.

### מגבלות

- הנתונים מומצאים. אין קורות חיים של אנשים אמיתיים.
- במסמך סרוק המסלול הזול לא חוסך.
- הסתרת מייל וטלפון עובדת על שכבת טקסט. עמוד סרוק עם הסתרה לא נשלח.
- PyMuPDF ברישיון AGPL.
- הדמו המקומי לא מעלה את עצמו לאינטרנט.

### מה לא נכנס

- אין React.
- אין שמירת קורות חיים שהועלו.
- `senior_role_gate` של v1 לא רץ על קורות חיים. הוא היה חוסם מועמד Senior לפני חילוץ.

---

## English

### What it is

Gatekeeper is a filter in front of a model. A cheap check runs first. Only what remains goes to the model. A claim the source does not support does not pass.

Two layers:

1. **v1 — job postings.** Text in. A CPU gate drops Senior roles and noise. A local model extracts JSON. Cloud is used only when the schema fails. If both fail, there is no output.
2. **v2 — candidate PDF.** Each page is routed on its own. Clean text stays text. Two-column pages and scans go to a vision model. Two gates follow: a quote for every skill, and month counts from the dates.

The demo user is a recruiter. She picks a synthetic packet and a job, and sees Baseline next to Routed.

### What runs today

- Five synthetic PDF packets: clean, two-column Canva, mixed, scanned, overlapping jobs.
- Two fixed job descriptions.
- Local screen: `uvicorn gatekeeper.app:app --port 8765`.
- The demo server does not call a model. It plays a recording.
- PDF upload shows page routing only. The file is not stored and not sent to a model.
- "Plant a false claim" adds Kubernetes with a quote that is not in the file. The gate blocks it.

### Numbers

**v1, locked by tests**

- The gate is right on 13 of 16 hand-labeled test posts.
- The 65% cloud-call cut is a dry-run with a mock on 20 text files. It is not model accuracy.

**v2, recording of five synthetic packets, 24 Dec 2026**

| | Baseline | Routed |
| --- | --- | --- |
| Tokens | 13,873 | 8,618 |
| Time | 28.89 s | 28.01 s |
| Cost | $0.004515 | $0.002899 |

Routed saved about 38% tokens and 36% cost. Time barely moved. A scanned packet saves nothing.

On the clean packet the image path claimed 2.5 years. The dates give 3.0. The gate flagged the gap.

A scan has no text to check against. Those skills come out `unverified` and go to a person.

Do not write "0 hallucinations". Write: a claim without a matching quote is blocked, and a claim from a scan goes to a person.

### How v2 works

```text
PDF → page route → one model call → evidence and timeline gates → result
                 text / vlm / withheld
                 fail? retry once with every page as a picture. Fail again? abstain
```

Baseline is the same code with `force_vlm=True`.

New files: `cv.py`, `app.py`, `index.html`, `cv_samples.py`, `replay.json`, `tests/test_cv.py`, `tests/test_app.py`.

v1 is unchanged. The old 81 tests still pass. Total: 149.

### Limits

- The packets are invented. No real resumes.
- A fully scanned document does not get the cheap path.
- Email and phone masking works on a text layer. A scanned page with masking is withheld.
- PyMuPDF is AGPL.
- This local demo is not deployed.

### Out of scope

- No React.
- Uploaded resumes are not stored.
- The v1 `senior_role_gate` is not applied to resumes. It would drop a Senior candidate before extraction.
