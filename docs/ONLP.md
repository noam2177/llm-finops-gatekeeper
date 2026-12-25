# מיפוי מאומת: כלי ONLP כשכבה שלישית

עדכון אימות: 25 בדצמבר 2026.

המסמך הזה ממפה כלים רשמיים של מעבדת ONLP. הוא לא מחבר אותם לליבה, ולא מוסיף תלות ל-`pip install -e .`.

הליבה נשארת: קובץ אחד מול משרה אחת, קבלה מהמסמך, בלי דירוג. כלי ONLP יכולים להיות שכבה אופציונלית בצד. פלט שלהם הוא רמז לאדם. הוא לא קבלה.

## מקורות רשמיים

| מקור | קישור | מה אומת ב-25.12.2026 |
| --- | --- | --- |
| עמוד המעבדה באוניברסיטה | https://cs.biu.ac.il/node/52 | פרופ' רעות צרפתי עומדת בראש ONLP Lab בבר-אילן |
| אתר המעבדה | https://nlp.biu.ac.il/~rtsarfaty/onlp | מופיע בעמוד האוניברסיטה. ביום האימות האתר החזיר 503 |
| ארגון GitHub | https://github.com/OnlpLab | 26 מאגרים ציבוריים |
| ארגון Hugging Face | https://huggingface.co/onlplab | מודל ציבורי אחד: `onlplab/alephbert-base` |

## הכלים המרכזיים

| כלי | מה הוא עושה | איך מריצים | רישיון ודגשים |
| --- | --- | --- | --- |
| [AlephBERT](https://github.com/OnlpLab/AlephBERT) · [מודל](https://huggingface.co/onlplab/alephbert-base) | מודל BERT לעברית. 12 שכבות, אוצר של 52,000. המשימה בכרטיס היא Fill-Mask. | `transformers`: `BertTokenizerFast` + `BertModel` מ-`onlplab/alephbert-base` | Apache-2.0 בקוד ובכרטיס המודל. זה מודל בסיס. הוא לא מזהה ישויות בלי אימון נוסף. הוא לא מחליף את כלל התחילית `בפייתון`. |
| [NEMO](https://github.com/OnlpLab/NEMO) · [NEMO-Corpus](https://github.com/OnlpLab/NEMO-Corpus) | NER בעברית ברמת מילה ומורפמה. תוויות כמו PER, LOC, ORG, GPE. | `docker-compose up` או התקנה מקומית + YAP. ה-API על פורט `8090`. תיעוד: http://localhost:8090/docs | קוד NEMO: Apache-2.0. הקורפוס ב-GitHub בלי קובץ רישיון. אומן על עיתונות הארץ. המימוש הוא NCRF++, לא AlephBERT. מילים שלא היו במטריצת ההטמעה מוויקיפדיה חלשות יותר על טקסט חופשי. |
| [YAP](https://github.com/OnlpLab/yap) | פילוח מורפולוגי, תיוג, וניתוח תחבירי לעברית. | Go 1.15, Git, bzip2, כ-6GB RAM. גם Windows. או דרך Docker של NEMO. | הקוד Apache-2.0. הנתונים והלקסיקון שייכים ל-MILA בטכניון. רישיון Apache לא חל על לקסיקון BGU. לשימוש production ה-README מבקש לבדוק תנאים מול הטכניון. ב-Windows: UTF-8 בלי BOM ובלי CRLF. |
| מאגרי מחקר | [Hebrew-Sentiment-Data](https://github.com/OnlpLab/Hebrew-Sentiment-Data), [HeSum](https://github.com/OnlpLab/HeSum), [HeTrue](https://github.com/OnlpLab/HeTrue), [he_treebanks](https://github.com/OnlpLab/he_treebanks) | קוד ונתונים ב-GitHub. HeSum גם ב-[biunlp/HeSum](https://huggingface.co/datasets/biunlp/HeSum) | ב-GitHub אין רישיון מסומן למאגרים האלה. כל מאגר עם תנאי שימוש נפרדים. מתאימים להערכה, לא לליבת הקבלות. |

### תיקונים למיפוי נפוץ

- ב-`docker-compose.yml` של NEMO, YAP רץ ברקע. פורט `8000` לא נפתח החוצה כברירת מחדל. צריך להסיר את ההערה משתי השורות האחרונות.
- נתיב YAP שמופיע ב-healthcheck של Docker הוא `/yap/heb/joint` על `localhost:8000` בתוך הרשת של compose.
- נקודות NEMO שאומתו ב-`api_main.py`: `/run_ncrf_model`, `/multi_to_single`, `/morph_yap`, `/multi_align_hybrid`, `/morph_hybrid`, `/morph_hybrid_align_tokens`.
- AlephBERT רץ עם `transformers`. הכרטיס הרשמי לא מחייב GPU להסקה. לא מדדנו כאן זמן על CPU.
- `pip install transformers torch` שייך רק לסביבת ONLP נפרדת. הוא לא נכנס לתלויות הליבה.

## גבול ארכיטקטוני

```text
ליבה, תמיד:
  PDF -> ניתוב עמוד -> קוד על טקסט נקי -> AI רק על השארית -> קבלה, לוח שנה, עין

שכבה שלישית, רק אם מדליקים אותה:
  טקסט עברי -> שירות מקומי ONLP -> רמז לאדם
```

כללים:

1. הליבה לא מייבאת `transformers`, `torch`, NEMO או YAP.
2. 224 הבדיקות רצות בלי Docker ובלי המודלים האלה.
3. השכבה השלישית היא תהליך נפרד: Docker של NEMO, או סביבת פייתון נפרדת ל-AlephBERT.
4. החיבור היחיד המתוכנן הוא HTTP מקומי, למשל `http://127.0.0.1:8090`, ורק תחת דגל כמו `--with-onlp` או `GATEKEEPER_ONLP=1`.
5. אם השירות כבוי, המערכת עובדת כמו היום.
6. פלט ONLP לא סוגר דרישה כ-`proven`. לכל היותר הוא מעביר לאדם, או מסמן שם לפני שליחה לענן.

שימוש אפשרי, בלי לממש עדיין:

- NEMO יכול להציע שמות, ארגונים ומקומות. זה רמז לפרטיות, לא הוכחת כישור.
- YAP יכול להראות פילוח של מילה כמו `בפייתון`. הכלל הקצר בקוד נשאר הבדיקה.
- AlephBERT יכול לשמש אחר כך לאימון מסווג על דאטה סינתטי. הוא לא בודק קבלה היום.

## מה לא נכנס לליבה

- התקנת המודלים כחלק מהדמו הרגיל
- החלפת בדיקת הציטוט במודל עברי
- דירוג מועמדים לפי ציון ONLP
- שליחת קורות חיים לשירות ONLP מרוחק

## איך להרים אחר כך, בלי לגעת בליבה

AlephBERT, בסביבה נפרדת:

```text
pip install transformers torch
```

NEMO + YAP ב-Windows, עם Docker Desktop או WSL2:

```text
git clone https://github.com/OnlpLab/NEMO.git
cd NEMO
docker-compose up
```

אחרי העלייה: http://localhost:8090/docs

בלי Docker צריך Go 1.15, bzip2, ו-YAP רץ בנפרד עם `./yap api`.

## כנות מול קורות חיים

NEMO ו-YAP נבנו בעיקר על טקסט עיתונות. הם מדגימים מורפולוגיה ו-NER עברי. הם עלולים לפספס מונחי הייטק באנגלית, וגם מבנה מקוטע של קורות חיים.

AlephBERT הוא בסיס טוב לאימון עתידי. הוא לא מחליף כלל דטרמיניסטי פשוט.

הכלים האלה לא רצים היום במוצר. המיפוי כאן הוא תוכנית לשכבה נפרדת.
