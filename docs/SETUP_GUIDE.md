# מדריך הקמה -- KnowledgeArch

מדריך מתומצת להקמת המערכת על מחשב חדש.

---

## דרישות מוקדמות

- **Python 3.12 ומעלה** -- [להורדה מכאן](https://www.python.org/downloads/)
- **חשבון טלגרם** פעיל
- **חשבון Google** (לצורך Gemini API)
- חיבור לאינטרנט

---

## שלב 1: יצירת בוט טלגרם

1. פתח את טלגרם וחפש את **@BotFather** (עם סימן האימות הכחול)
2. שלח `/start` ואחר כך `/newbot`
3. הקלד שם תצוגה, למשל: `KnowledgeArch`
4. הקלד username שמסתיים ב-`bot`, למשל: `knowledge_arch_bot`
5. BotFather ישלח לך טוקן בפורמט: `123456789:AAxxxxxxxxxxxxxxxxxxxxxxxx`
6. **שמור את הטוקן** -- הוא סודי. אסור לפרסם אותו או לשמור אותו בקוד

**קישור ישיר**: [t.me/BotFather](https://t.me/BotFather)

---

## שלב 2: מפתח Gemini API (חינם)

1. הכנס ל-[aistudio.google.com](https://aistudio.google.com/)
2. התחבר עם חשבון Google שלך
3. לחץ על **"Get API Key"** בתפריט השמאלי
4. לחץ על **"Create API key in new project"**
5. **העתק את המפתח** (מתחיל ב-`AIza...`)

**מה כלול בחינם**: גישה ל-Gemini 2.5 Flash ו-Gemini 2.0 Flash-Lite. לא נדרש כרטיס אשראי. אין תאריך תפוגה.

**שים לב**: ב-free tier יש מגבלת קצב לדקה ולא גבולות חודשיים. מספיק לשימוש קל.

---

## שלב 3: מפתח Tavily API (חינם)

Tavily הוא שירות חיפוש ברשת מותאם לסוכני AI.

1. הכנס ל-[app.tavily.com](https://app.tavily.com/)
2. הירשם עם אימייל, Google או GitHub
3. **העתק את המפתח** מהדשבורד (מתחיל ב-`tvly-`)

**מה כלול בחינם**: 1,000 קרדיטים לחודש (כל חיפוש = קרדיט 1). לא נדרש כרטיס אשראי.

---

## שלב 4: התקנה

פתח טרמינל בתיקיית הפרויקט והרץ:

```bash
# התקנת כל הספריות
pip install -r requirements.txt

# התקנת דפדפן Chromium עבור Playwright (fallback לרשתות חברתיות)
playwright install chromium
```

**הערה לגבי yt-dlp**: yt-dlp מותקן אוטומטית דרך requirements.txt. אם יש בעיה עם חילוץ מיוטיוב, ודא שהגרסה עדכנית:
```bash
pip install --upgrade yt-dlp
```

---

## שלב 5: קונפיגורציה

צור קובץ `.env` מתוך הדוגמה:

```bash
# ב-Windows:
copy .env.example .env

# ב-Linux/Mac:
cp .env.example .env
```

ערוך את קובץ `.env` עם הערכים שהשגת:

```env
TELEGRAM_BOT_TOKEN=123456789:AAxxxxxxxxxxxxxxxxxxxxxxxx
GEMINI_API_KEY=AIzaxxxxxxxxxxxxxxxxxxxxxxxx
TAVILY_API_KEY=tvly-xxxxxxxxxxxxxxxxxxxxxxxx
DIGEST_DAYS=sunday,wednesday
DIGEST_HOUR=09:00
AUTHORIZED_USER_ID=
```

### הסבר על הפרמטרים:

| פרמטר | הסבר | דוגמה |
|--------|-------|--------|
| `TELEGRAM_BOT_TOKEN` | הטוקן מ-BotFather | `123456789:AA...` |
| `GEMINI_API_KEY` | המפתח מ-Google AI Studio | `AIza...` |
| `TAVILY_API_KEY` | המפתח מ-Tavily | `tvly-...` |
| `DIGEST_DAYS` | ימים לשליחת דייג'סט אוטומטי (מופרד בפסיקים) | `sunday,wednesday` |
| `DIGEST_HOUR` | שעת שליחה (בפורמט 24 שעות) | `09:00` |
| `AUTHORIZED_USER_ID` | (אופציונלי) Telegram User ID שלך. אם ריק -- כל אחד יכול להשתמש | `123456789` |

### איך למצוא את ה-Telegram User ID שלך:
1. חפש את הבוט **@userinfobot** בטלגרם
2. שלח לו `/start`
3. הוא יחזיר לך את ה-ID שלך (מספר)

---

## שלב 6: הפעלה

```bash
python main.py
```

הבוט יתחיל לעבוד ולהקשיב להודעות. תראה בטרמינל:

```
HH:MM:SS | INFO    | Starting KnowledgeArch bot...
HH:MM:SS | INFO    | Database initialized at ...
HH:MM:SS | INFO    | Bot started — polling for messages
HH:MM:SS | INFO    | Scheduler started — digests on sun,wed at 09:00
```

**שלח הודעה לבוט בטלגרם כדי לבדוק שהכל עובד!**

---

## בדיקה מהירה

1. שלח לבוט קישור ליוטיוב -- צריך להגיב "נשמר קישור לדייג'סט הבא"
2. שלח טקסט חופשי -- צריך להגיב "נשמר לדייג'סט הבא"
3. שלח `/status` -- צריך להציג כמה פריטים ממתינים
4. שלח `/digest` -- צריך להתחיל ליצר דייג'סט (דורש לפחות פריט אחד שמור)

---

## פתרון בעיות נפוצות

| בעיה | פתרון |
|-------|--------|
| `TELEGRAM_BOT_TOKEN` שגוי | ודא שהעתקת את הטוקן המלא מ-BotFather. אפשר ליצור טוקן חדש עם `/revoke` |
| `GEMINI_API_KEY` לא עובד | ודא שנוצר דרך [AI Studio](https://aistudio.google.com/) ולא דרך Google Cloud Console |
| Playwright לא מצליח | הרץ `playwright install chromium` שוב. ב-Windows ודא שיש הרשאות |
| yt-dlp כושל | עדכן: `pip install --upgrade yt-dlp` |
| הבוט לא מגיב | ודא ש-`python main.py` רץ ולא נסגר. בדוק את הלוג ב-`data/knowledgearch.log` |
| שגיאת rate limit | ב-free tier של Gemini יש מגבלת קצב. המתן דקה ונסה שוב |

---

## ריצה ברקע (אופציונלי)

כדי שהבוט ימשיך לרוץ גם כשסוגרים את הטרמינל:

**Windows** -- משתמשים ב-Task Scheduler או nssm:
```bash
# פשוט אפשר להריץ בחלון PowerShell נפרד
Start-Process python -ArgumentList "main.py" -WindowStyle Hidden
```

**Linux/Mac** -- משתמשים ב-systemd או screen:
```bash
screen -S knowledgearch python main.py
# Ctrl+A, D לניתוק
```
