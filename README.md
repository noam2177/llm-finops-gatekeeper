# סינון מודעות לפני שמשלמים על מודל

מודעות מגיעות מעורבבות: ג'וניור, בכיר, ורעש. שער בלי מודל זורק את מה שהוא מזהה. מה שנשאר הולך לחילוץ JSON: קודם מודל מקומי, אם הסכמה נשברת — ענן, ואם גם זה נכשל — אין פלט.

המספר שאני מגן עליו הוא על `data/labeled_posts.csv`: מודעות שכתבתי ידנית, בלי שם חברה. לא גרידה, ולא נתוני לקוח. על 16 מודעות המבחן השער צודק ב-13. שלוש הטעויות הידועות נשארות.

65 אחוז פחות קריאות ענן הוא dry-run על קבצים סינתטיים עם מוק, לא דיוק של מודל. ראו docs/benchmark_results.md.

Same pipeline, in short: a CPU gate, then JSON extraction (local, cloud if the schema fails, no output if both fail). On 16 hand-labeled posts the gate is right on 13. The cloud-call cut is a mock, not accuracy.

## הרצה

```text
pip install -e ".[dev]"
python -m gatekeeper eval
python -m gatekeeper benchmark --dry-run
pytest
```

eval לא צריך Ollama ולא מפתח. בסוויטה יש 81 בדיקות.

## מבחן קפוא

40 שורות בקובץ. 16 מהן מבחן. השער צודק ב-13 מתוך 16.

על התווית send: 8 מתוך 10 שהשער העביר היו נכונות, ו-8 מתוך 9 שהיו צריכות לעבור.

| id | זהב | השער |
| --- | --- | --- |
| he_eight_years | drop_senior | send |
| he_mafteach_key | drop_noise | send |
| he_student_no_anchor | send | drop_noise |

«לא בכיר» ו«ולא בכיר» ו-not a senior עוברים. senior או בכיר בהמשך המודעה נשאר חסימה. שורת שמונה שנים עוברת כי אין בה senior או בכיר. מודעת סטודנט בלי מפתח, דאטה, אנליסט או ג'וניור נופלת כרעש. «מפתח המפה» עובר כי המילה מפתח נספרת כתפקיד. על שורות שכתבתי בעצמי זה לא מדגם שוק.

## חילוץ

השער לא נוגע בסכמה. מה שעובר אותה יוצא כ-JSON: כותרת, רמת בכירות, סטאק, דרישות, ואם המשרה מרחוק.

לפני הסכמה יורדים גדר, הקדמה, ופסיק נגרר מחוץ למחרוזת. כוכביות, גרש הפוך, ותחילית של סעיף יורדים מהערך. `mid-level` ו-`jr.` נכתבים לרמה מהרשימה. שדה חסר לא מומצא, ו-senior לא הופך לג'וניור. אם שתי השכבות נכשלות, אין פלט.

```text
python -m gatekeeper extract --file data/fixtures/sample_escalation.txt --dry-run --explain
```

MIT



