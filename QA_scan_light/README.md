# QA Scan Light

## How It Works

This app is built with Python and Streamlit. Most of the app lives in app.py.

Streamlit turns the Python file into a web app that runs in  browser. So the app is written mostly in Python, Streamlit takes care of the browser interface.

The data is stored locally in a small SQLite database called `qa_scan_light.db`. This database contains the users, scan sessions, assigned participants, saved drafts, final submissions and audit log entries.

Passwords are not stored as plain text. When a password is created, the app stores a secure hash with a salt. When someone logs in, the app hashes the password they entered and compares it with the stored hash. That means you cannot open the database and read the actual passwords.

There are two user roles:

- **Admin**: can create sessions, manage participants, assign people, view results and export reports.
- **Participant**: can log in, enter a session code and complete the scan.

A scan session works with a session code. The admin creates a session, assigns the right participants and shares the code. Only assigned participants can open that session with the code.

While filling in the scan, participants can save a draft. When they submit, the app checks that every question has a score and a note of at least 10 characters. After that, the submission is saved and the admin can use it in the reporting screen.

Under the hood the app uses:

- **Python**  main logic
- **Streamlit** for the web app
- **SQLite** for local storage
- **Pandas** for working with tables and data
- **Plotly** for charts
- **ReportLab** for PDF export
- **HTML/CSS** for the custom styling


It gives you:

- scan sessions per client, team and date
- participant accounts managed by an admin
- session codes you can share with the right people
- draft saving for participants
- one submission per participant per session
- admin-only reporting, export and audit log
- radar charts, category scorecards and top improvement priorities
- PDF mini reports

## Run It

On Windows:

```bash
cd qa_scan_light
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

If PowerShell blocks activation, use this instead:

```bash
.venv\Scripts\python.exe -m streamlit run app.py
```

On Mac/Linux:

```bash
cd qa_scan_light
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Then open:

```text
http://localhost:8501
```

All local data is stored in `qa_scan_light.db`.

## Login

On first start, the app creates an admin account:

- `admin` / `admin`

The admin can create real participant accounts in **Session management**. For each participant, add:

- participant name
- team role, like Tester, Developer, PO, Scrum Master
- temporary password

The participant name is also the login name and display name.

## Demo Accounts

For quick local testing, these demo participant accounts are created by default:

- `user1` / `user1`
- `user2` / `user2`
- `user3` / `user3`

For normal use, just create real participant accounts as admin.

## Basic Flow

1. Log in as `admin`.
2. Create participant accounts.
3. Create a scan session and assign the right participants.
4. Copy the session code from **Share session code**.
5. Send the code to the participants.
6. Participants log in, enter the code and fill in the scan.
7. Admin checks the reporting page and downloads the report/export when needed.
