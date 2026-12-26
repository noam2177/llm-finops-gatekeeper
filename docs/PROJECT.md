# Gatekeeper · תיאור הפרויקט

עדכון: 25 בדצמבר 2026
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
עם:   PDF -> ניתוב כל עמוד -> קוד על טקסט נקי -> AI רק על השארית -> קבלה, לוח שנה, עין
```

על טקסט נקי הקוד סוגר דרישה רק עם שורה מלאה ובלי שלילה. אם כל הדרישות והתאריכים נסגרים, אין קריאה למודל. פסקת הפנייה נבנית רק מעובדות עם קבלה.

בשני הצדדים אותה הנחיה ואותן דרישות. מודל הטקסט ומודל התמונה שונים.

| קובץ | תפקיד |
| --- | --- |
| `src/gatekeeper/pages.py` | קריאת PDF, הסתרה, ניתוב, עברית הפוכה |
| `src/gatekeeper/checks.py` | קבלה, שלילה, לוח שנה, סגירה בקוד |
| `src/gatekeeper/model.py` | הקריאה למודל |
| `src/gatekeeper/cv.py` | הדלת הציבורית והריצה |
| `src/gatekeeper/compare.py` | השוואה טהורה. "בלי" קורא רק את התשובה הגולמית |
| `src/gatekeeper/outreach.py` | פסקת פנייה רק מקבלות, עם חסימה בקוד |
| `src/gatekeeper/app.py` | שרת הדמו |
| `src/gatekeeper/index.html` | המסך |
| `src/gatekeeper/cv_samples.py` | הדמויות המומצאות והמשרות |
| `src/gatekeeper/replay.json` | ההקלטה. לא נערכה ביד, ויש טסט לזה |
| `data/claims.csv` | 24 טענות נעולות |

### ניתוב עמוד

- פחות מ-40 תווים: אין שכבת טקסט, נשלח כתמונה. בהעלאה הוא לא נשלח בכלל.
- עברית הפוכה: לא מתהפכת בקוד. נשלחת כתמונה, ובהעלאה לא נשלחת.
- שני טורים: נשלח כתמונה.
- אחרת: נשלח כטקסט.
- תשובה שבורה ממסלול הטקסט: ניסיון אחד נוסף, הכול כתמונות.

### המשרה

גם הדרישות צריכות קבלה. כישור נשמר רק אם הוא כתוב במודעה כמילה שלמה. מספר שנים נשמר רק עם ציטוט שנמצא במודעה.

### מה נמדד

חמש דמויות מומצאות. ההקלטה מ-25.12.2026. יש 224 בדיקות.

- דנה: ה-AI אמר 2 שנות ניסיון ב-3 מתוך 3 הרצות. לפי התאריכים יש 3. במסלול שלנו הקוד סוגר את הקובץ בלי קריאה למודל.
- בארבע הדוגמאות הראשונות העלות ירדה בכ-51%, שברי סנט. הזמן היה 18.7 שניות מול 20.6.
- זה לא מדגם שוק. קורות חיים אמיתיים לא נמדדו.

### מגבלות

- כל הדמויות מומצאות. קורות חיים אמיתיים לא נמדדו.
- ההקלטה במסך היא מ-25.12.2026. אצל דנה הקוד סוגר את הקובץ בלי קריאה למודל.
- קריאת משרה נבדקה פעם אחת מול Z.AI, על מודעה אחת. זו לא מדידת דיוק.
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
with:     PDF -> route each page -> code on clean text -> AI only on the remainder -> receipt, calendar, eye
```

Both sides get the same prompt and the same requirements. The text and vision models differ. The "without" side reads only the raw answer and never sees our checks.

A page with under 40 characters has no text layer: samples send it as a picture, uploads do not send it. Reversed Hebrew is not flipped in code: samples send it as a picture, uploads do not send it. Two columns go as a picture. Anything else goes as text. A broken answer from the text path is retried once, with every page as a picture. On clean text, code closes a requirement only with a full line and no negation. If every requirement and the dates close in code, the model is not called.

Requirements need a receipt too: a skill must appear in the ad as a whole word, and years need a quote that is in the ad.

### Measured

Five invented candidates. Recording from 25.12.2026. 224 tests.

- Dana: the AI said 2 years in 3 of 3 runs. The dates give 3. On our path, code closes the file with no model call.
- On the first four samples, cost fell by about 51%, in fractions of a cent. Time was 18.7 s against 20.6 s.
- This is not a market sample. Real resumes were not measured.

### Limits

- Every person in the samples is invented. Real resumes were not measured.
- The sample cards use the 25.12.2026 recording. On Dana, code closes the file with no model call.
- Reading a job ad was checked once against Z.AI, on one ad. That is not an accuracy measurement.
- No synonyms: Postgres and PostgreSQL are two things.
- A negation split over two lines is missed, and so is hidden text behind an image.
- Email or phone inside an image on a page is not masked.
- PyMuPDF is AGPL.
