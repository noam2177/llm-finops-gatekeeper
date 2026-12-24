# Gatekeeper · תיאור הפרויקט

עדכון: 24 בדצמבר 2026
ריפו: https://github.com/noam2177/llm-finops-gatekeeper

## עברית

### הרעיון

ה-AI טוען, קוד פשוט בודק, אדם מחליט. לכל דרישה של המשרה יש אחת משלוש תוצאות:

- `proven`: יש קבלה.
- `person`: אי אפשר לבדוק, אדם מסתכל.
- `missing`: אין קבלה. זו לא פסילה.

### איך זה עובד

```text
בלי:  PDF -> כל עמוד כתמונה -> AI -> התשובה כמו שהיא
עם:   PDF -> ניתוב כל עמוד -> AI -> קבלה, לוח שנה, עין -> תוצאה לכל דרישה
```

בשני הצדדים אותה הנחיה ואותן דרישות. מודל הטקסט ומודל התמונה שונים.

| קובץ | תפקיד |
| --- | --- |
| `src/gatekeeper/cv.py` | קריאת PDF, ניתוב, קריאה למודל, ארבע הבדיקות |
| `src/gatekeeper/compare.py` | השוואה טהורה. "בלי" קורא רק את התשובה הגולמית |
| `src/gatekeeper/app.py` | שרת הדמו |
| `src/gatekeeper/index.html` | המסך |
| `src/gatekeeper/cv_samples.py` | הדמויות המומצאות והמשרות |
| `src/gatekeeper/replay.json` | ההקלטה. לא נערכה ביד, ויש טסט לזה |
| `data/claims.csv` | 24 טענות נעולות |

### ניתוב עמוד

- פחות מ-40 תווים: אין שכבת טקסט, נשלח כתמונה. בהעלאה הוא לא נשלח בכלל.
- שני טורים: נשלח כתמונה.
- אחרת: נשלח כטקסט.
- תשובה שבורה ממסלול הטקסט: ניסיון אחד נוסף, הכול כתמונות.

### המשרה

גם הדרישות צריכות קבלה. כישור נשמר רק אם הוא כתוב במודעה כמילה שלמה. מספר שנים נשמר רק עם ציטוט שנמצא במודעה.

### מגבלות

- כל הדמויות מומצאות. קורות חיים אמיתיים לא נמדדו.
- קריאת המשרה נבדקה מול מודל מזויף בלבד. מול המודל האמיתי היא עוד לא נמדדה.
- אין זיהוי של מילים נרדפות: Postgres ו-PostgreSQL הם שני דברים.
- שלילה שמתפרסת על שתי שורות לא תיתפס.
- טקסט נסתר מאחורי תמונה לא ייתפס.
- מייל או טלפון שמופיעים בתוך תמונה בעמוד לא מוסתרים.
- PyMuPDF ברישיון AGPL.

### מה לא נכנס

ציון למועמד, דירוג, חשבונות, מסד נתונים, React, ופרסום לאינטרנט.

## English

### The idea

The AI claims, plain code checks, a person decides. Every job requirement ends as `proven` (has a receipt), `person` (cannot be checked) or `missing` (no receipt, which is not a rejection).

### How it works

```text
without:  PDF -> every page as a picture -> AI -> the answer as it is
with:     PDF -> route each page -> AI -> receipt, calendar, eye -> a result per requirement
```

Both sides get the same prompt and the same requirements. The text and vision models differ. The "without" side reads only the raw answer and never sees our checks.

A page with under 40 characters has no text layer: samples send it as a picture, uploads do not send it. Two columns go as a picture. Anything else goes as text. A broken answer from the text path is retried once, with every page as a picture.

Requirements need a receipt too: a skill must appear in the ad as a whole word, and years need a quote that is in the ad.

### Limits

- Every candidate is invented. Real resumes were not measured.
- Reading a job ad was tested with a fake model only, not yet with the live one.
- No synonyms: Postgres and PostgreSQL are two things.
- A negation split over two lines is missed, and so is hidden text behind an image.
- Email or phone inside an image on a page is not masked.
- PyMuPDF is AGPL.
