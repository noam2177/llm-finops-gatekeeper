# Gatekeeper: לפני הגשה

בודקים אילו דרישות של המשרה באמת כתובות בקורות החיים. כל טענה צריכה קבלה. אין קבלה, היא לא נספרת. אי אפשר לבדוק, אדם מחליט.

קבלה מוכיחה שזה כתוב במסמך. היא לא מוכיחה שזה נכון.

## ארבע בדיקות שהן לא AI

| בדיקה | מה היא עושה |
| --- | --- |
| קבלה | מחפשת את הציטוט בעמוד. שורה עם "לא" או "אין" עוברת לאדם |
| לוח שנה | סופרת חודשי עבודה. חודש חופף נספר פעם אחת |
| עין | בודקת בפיקסלים אם רואים את הטקסט. לבן על לבן לא נספר |
| הדרך הזולה | עמוד עם טקסט נקי לא נשלח כתמונה |

## מה נמדד

חמש דמויות מומצאות. ההקלטה הנוכחית היא מ-25.12.2026. טקסט: `glm-5.3-flash`. תמונה: `glm-4.6v`.

| | פייפליין רגיל | עם הכלים |
| --- | --- | --- |
| דנה, 3 שנות ניסיון | הדרישות לא מתקיימות | לכל דרישה יש קבלה |
| נועה, תיק מעורב | הדרישות מתקיימות | לכל דרישה יש קבלה |
| עומרי, סריקה | הדרישות מתקיימות | צריך לבדוק |
| רון, טקסט נסתר | הדרישות לא מתקיימות | חסרה קבלה, והתרעה |
| יעל, עברית הפוכה | תלוי בתשובת המודל | העמוד העברי עובר לבדיקה |

- **דנה:** ה-AI טעה במספר השנים ב-3 מתוך 3 הרצות. לוח השנה מתקן את שלושתן. הסף של 3 שנים נבחר כדי להמחיש. במסלול שלנו הקוד סוגר את הקובץ בלי קריאה למודל.
- **בנק טענות:** 24 טענות ב-`data/claims.csv`, ננעלו לפני התיקון. הגרסה הקודמת אישרה 5 מתוך 12 השקריות. עכשיו 0 מתוך 12.
- **המחיר:** 3 מתוך 12 הטענות הנכונות לא קיבלו קבלה.
- **עלות וזמן בהקלטה של 25.12:** בארבע הדוגמאות הראשונות כ-51% פחות עלות, שברי סנט. הזמן היה 18.7 שניות מול 20.6. דנה לבדה נסגרת בקוד.
- **שער לפני המודל:** על טקסט נקי הקוד סוגר דרישה רק עם שורה מלאה ובלי שלילה. אם הכל נסגר, אין קריאה למודל. כרטיס דנה במסך מראה את זה.
- **קריאת משרה:** הרצה חיה אחת מול Z.AI על מודעה עם Python, SQL, Tableau ו-3 שנים החזירה את ארבע הדרישות. זו בדיקה אחת, לא מדגם.

זה לא מדגם שוק. קורות חיים אמיתיים עוד לא נמדדו.

## הרצה

```text
pip install -e ".[dev]"
pytest
uvicorn gatekeeper.app:app --port 8765
```

הדמו: http://127.0.0.1:8765

הדוגמאות מוקלטות ולא צריכות מפתח. העלאה של קורות חיים ומשרה רצה חי וצריכה `GATEKEEPER_CLOUD_API_KEY`. הקובץ לא נשמר, אבל הוא נשלח ל-Z.AI. מייל וטלפון שכתובים כטקסט מוסתרים, השם לא. עמוד סרוק לא נשלח. עמוד עם עברית הפוכה לא נשלח כטקסט.

יש 224 בדיקות. `tests/test_idea.py` בודק את הרעיון עצמו: האם ההחלטה משתנה, האם טענה שקרית עוברת, והאם כל בדיקה מצדיקה את מקומה. פסקת הפנייה נבנית רק מעובדות עם קבלה, והקוד חוסם כישור בלי קבלה.

עוד: [איך מסבירים את זה](docs/PITCH.md) · [תיאור מלא](docs/PROJECT.md)

## v1: סינון מודעות

החלק הראשון של הפרויקט, ועדיין עובד. שער בלי מודל זורק משרות Senior ורעש. מה שנשאר הולך לחילוץ JSON: קודם מודל מקומי, ענן רק אם הסכמה נשברת, ואם גם זה נכשל אין פלט.

```text
python -m gatekeeper eval
python -m gatekeeper benchmark --dry-run
python -m gatekeeper extract --file data/fixtures/sample_escalation.txt --dry-run --explain
```

על 16 מודעות מבחן שכתבתי ידנית השער צודק ב-13. שלוש הטעויות הידועות:

| id | זהב | השער |
| --- | --- | --- |
| he_eight_years | drop_senior | send |
| he_mafteach_key | drop_noise | send |
| he_student_no_anchor | send | drop_noise |

65 אחוז פחות קריאות ענן הוא dry-run עם מוק, לא דיוק של מודל. ראו [docs/benchmark_results.md](docs/benchmark_results.md).

---

# Gatekeeper: every claim needs a receipt

An AI reads a resume and makes claims. Here, every claim has to show where it is written. No receipt, it does not count. Cannot be checked, a person decides.

A receipt proves the file says it. It does not prove it is true.

**For engineers:** model output is untrusted input. Deterministic checks validate it against the source document: quote matching, a union of worked months, a pixel contrast check for hidden text, and per-page routing between text and vision. Each requirement ends as `proven`, `person` or `missing`.

**Measured** on invented candidates. The current recording is from 25.12.2026:

- The vision model got Dana's years wrong in 3 of 3 runs. The calendar fixes all three, and the answer flips. The 3-year threshold was chosen to illustrate this. On our path, code closes Dana's file with no model call.
- 24 claims were locked before the fix. The previous version approved 5 of the 12 false ones. Now 0 of 12. The price: 3 of the 12 true ones get no receipt.
- On the first four samples, about 51% lower cost, in fractions of a cent. Time was 18.7 s against 20.6 s.

This is not a market sample. Real resumes have not been measured.

Samples are recorded and need no key. An upload runs live, is sent to Z.AI, and is not stored. Email and phone in the text layer are removed first; the name is not. Scanned pages are not sent. A page with reversed Hebrew is not trusted as clean text.

PyMuPDF is AGPL. The rest of the repo is MIT.
