# סינון מודעות לפני שמשלמים על מודל

מודעות מגיעות מעורבבות: ג'וניור, בכיר, ורעש. שער בלי מודל זורק את מה שהוא מזהה. מה שנשאר הולך לחילוץ JSON: קודם מודל מקומי, אם הסכמה נשברת — ענן, ואם גם זה נכשל — אין פלט.

המספר שאני מגן עליו הוא על `data/labeled_posts.csv`: מודעות שכתבתי ידנית, בלי שם חברה. לא גרידה, ולא נתוני לקוח. האימון רואה רק את שורות ה-train. על שורות המבחן השער מפספס שלוש, וגם מודל המילים מפספס שלוש.

65 אחוז פחות קריאות ענן הוא dry-run על קבצים סינתטיים עם מוק, לא דיוק של מודל. ראו docs/benchmark_results.md.

Same pipeline, in short: a CPU gate, then JSON extraction (local, cloud if the schema fails, no output if both fail). On the held-out posts the gate and the word model each miss three. The cloud-call cut is a mock, not accuracy.

## הרצה

```text
pip install -e ".[dev]"
python -m gatekeeper eval
python -m gatekeeper benchmark --dry-run
pytest
```

eval לא צריך Ollama ולא מפתח. בסוויטה יש 59 בדיקות.

## מבחן קפוא

40 שורות בקובץ. 24 לאימון, 16 למבחן. השער צודק ב-13 מתוך 16. מודל המילים (TF-IDF, גרמים של שתיים, רגרסיה לוגיסטית) צודק ב-13 מתוך 16.

על התווית send, שניהם: 8 מתוך 10 שהעבירו היו נכונות, ו-8 מתוך 9 שהיו צריכות לעבור.

| id | זהב | השער |
| --- | --- | --- |
| he_eight_years | drop_senior | send |
| he_mafteach_key | drop_noise | send |
| he_student_no_anchor | send | drop_noise |

«לא בכיר» ו«ולא בכיר» ו-not a senior עוברים. senior או בכיר בהמשך המודעה נשאר חסימה. שורת שמונה שנים עוברת כי אין בה senior או בכיר. מודעת סטודנט בלי מפתח, דאטה, אנליסט או ג'וניור נופלת כרעש. «מפתח המפה» עובר כי המילה מפתח נספרת כתפקיד.

מודל המילים גם מפספס שלוש. את senior שבגוף המודעה הוא מעביר, ואת משרת הסטודנט הוא קורא כבכירה. על שורות שכתבתי בעצמי זה לא מדגם שוק.

## חילוץ

השער לא נוגע בסכמה. מה שעובר אותה יוצא כ-JSON: כותרת, רמת בכירות, סטאק, דרישות, ואם המשרה מרחוק. אם שתי השכבות נכשלות, אין פלט.

```text
python -m gatekeeper extract --file data/fixtures/sample_escalation.txt --dry-run --explain
```

MIT



