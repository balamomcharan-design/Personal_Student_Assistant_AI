# StudyMate — Personal Student Assistant AI

StudyMate is a beginner-friendly Django web app that helps college students organize coursework, plan study sessions, create revision material, and explore technology careers. The interface is responsive and stores timetable, assignment, and attendance data in a local SQLite database.

## Features

- **Study chatbot:** asks and answers academic questions. Without an API key it uses helpful built-in responses; with an OpenAI API key it uses the configured model.
- **Study planner:** creates a daily or weekly study plan for the subjects and hours entered.
- **Timetable manager:** add, list, and remove weekly classes with day, time, and room.
- **Assignment manager:** add and edit deadlines and details, mark work complete, reopen it, or remove it.
- **Notes generator:** turns pasted material into concise revision notes.
- **Quiz generator:** creates interactive multiple-choice revision questions, checks submitted answers, and saves scores to SQLite.
- **Attendance tracker:** saves each subject's attended and held classes and calculates its percentage.
- **Career guidance:** provides a starting roadmap based on the student's interests.

The app runs locally without an AI account. Its built-in mode is designed for demonstrations and study practice. For provider-generated chatbot, notes, quiz, and career responses, configure an OpenAI API key in `.env`. Never commit a real key.

## Folder structure

```text
Personal_Student_Assistant_AI/
├── assistant/                 # App models, views, study helpers, and tests
│   ├── apps.py
│   ├── models.py
│   ├── services.py
│   ├── tests.py
│   ├── urls.py
│   ├── views.py
│   └── migrations/
│       ├── 0001_initial.py
│       └── 0002_quizattempt.py
├── assistant_site/            # Django project configuration
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── static/assistant/          # CSS and browser JavaScript
│   ├── app.js
│   └── style.css
├── templates/assistant/
│   └── dashboard.html
├── .env.example
├── .gitignore
├── manage.py
├── README.md
└── requirements.txt
```

`db.sqlite3` is created locally after migrations; it is intentionally excluded from version control.

## Installation (Windows / VS Code)

1. Open this folder in VS Code (`File → Open Folder`).
2. Open the integrated terminal (`Terminal → New Terminal`) and make a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use the VS Code Command Prompt terminal, or run `.\.venv\Scripts\python.exe` in place of `python` in the commands below.

3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. (Optional) Enable AI-provider responses. Copy `.env.example` to `.env`, then put your own key in `OPENAI_API_KEY`. Keep `.env` private; it is ignored by Git. The app uses `gpt-4o-mini` by default; change `AI_MODEL` in `.env` if needed. Provider usage may incur charges.
5. Create the local database tables:

   ```powershell
   python manage.py migrate
   ```

6. Start the development server:

   ```powershell
   python manage.py runserver
   ```

7. Open <http://127.0.0.1:8000/> in a browser. Stop the server with `Ctrl+C`.

No separate database server, Node.js installation, or API key is required for local demo mode.

## Try the features

- Add an assignment and a future due date in **Assignment tracker**.
- Add classes under **Timetable manager** and compare the day/time/room in the class list.
- Track a subject (for example, 18 attended out of 20 held) in **Attendance tracker**; the result is 90%.
- Try **Study planner** with `Biology, History` and `3` hours; switch between Today and This week.
- Ask the chatbot: “How can I revise for an exam?”
- Paste at least two sentences about a topic into Notes or Quiz. Notes produces a short summary; Quiz makes MCQs from the material.
- Enter interests such as “I like solving puzzles and working with data” in Career guidance.

Assignment, timetable, and attendance changes persist in SQLite across server restarts. The app is a local single-student demo; it does not have user accounts or multi-user data separation.

Assignment rows have an edit control; update the fields and choose **Save changes**. For quizzes, generate the questions, select one option for each, and choose **Check my answers**. The app reveals the correct options, calculates your score, and saves the result in **Recent scores** and SQLite. Generate a new quiz to make another scored attempt.

## Sample outputs (built-in mode)

**Study planner — daily, Biology and History, 3 hours**

```text
Today's study plan
09:00 — Biology: 90 min, then take a 10-minute break
10:40 — History: 90 min
```

**Attendance — 18 attended / 20 held**

```text
Biology: 90.0%
```

**Chatbot — “How can I revise for an exam?”**

```text
Break revision into small topics, practise questions without looking at notes,
and protect your sleep. If exam stress feels overwhelming, talk to someone you
trust or your campus support service.
```

## Tests and checks

Run the app's focused tests and Django configuration checks:

```powershell
python manage.py test assistant
python manage.py check
```

## How it works

1. Django routes the dashboard and form submissions to `assistant/views.py`.
2. `assistant/models.py` defines the SQLite-backed assignment, timetable, and attendance records.
3. AI tools submit JSON to `/api/assistant/`. `assistant/services.py` validates input, creates built-in study responses and structured MCQs, and optionally calls the OpenAI Chat Completions API when a key is configured. Quiz attempts and scores are saved by the `QuizAttempt` model.
4. `templates/assistant/dashboard.html` renders the dashboard; `static/assistant/style.css` styles it and `app.js` handles assistant requests without reloading the page.

## Troubleshooting

- **`python` not found:** install Python 3.10+ and select that interpreter in VS Code (`Ctrl+Shift+P` → **Python: Select Interpreter**).
- **Port already in use:** run `python manage.py runserver 8001` and open <http://127.0.0.1:8001/>.
- **Changes do not appear in the database:** rerun `python manage.py migrate`.
- **AI provider error:** built-in responses need no key. For provider mode, check the key, model name, internet connection, and account access; provider errors are shown in the tool's result area.
