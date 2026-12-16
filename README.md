# Internship Application Tracker

A local, single-user Flask app for tracking Summer 2027 internship applications. Save a posting, update its status and notes, and open the dashboard to see who needs a follow-up.

![Applications list showing four fictional internship postings](docs/applications.png)

## Run locally

From the repository root on macOS or Linux, create and activate a Python 3 environment, install the dependencies, and initialize SQLite.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app init-db
python -m flask --app app run --debug
```

Open http://127.0.0.1:5000. In a fresh terminal, activate the environment again before running Flask. The database persists across restarts in the Git-ignored instance/ folder.

## Track an application

1. Select **Add application** and enter a company and role. A saved posting can have blank dates.
2. Select the company from the list to edit it. After applying, choose **Applied**, enter the application date, and optionally schedule a follow-up.
3. Search by company or role and filter by status. Open **Dashboard** for counts and follow-ups due today or earlier on Applied or Interviewing records.
4. Select a due application to reschedule or clear its follow-up. Choose **Withdrawn** to keep its history, or use **Delete application** and confirm to remove it.

## Test

```sh
python -m pytest
```

The tests use Flask’s test client and a temporary SQLite database. Routes and input validation live in app.py, database setup lives in db.py and schema.sql, and Jinja renders the HTML in templates/.
