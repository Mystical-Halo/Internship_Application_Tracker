# Internship Application Tracker

A local, single-user Flask app for tracking internship applications. Save a posting, update its status and notes, and open Expiring Soon to see which deadlines are coming up.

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

1. Select **+ New Application** and complete the application details. You can leave the application date blank until you apply. Enter **Not Listed** if the posting gives no hourly rate.
2. Select a company from the list to edit its application, including the status and dates.
3. Search by company or role and filter by status. Open **Expiring Soon** for posting deadlines from today through the next seven days.
4. Choose **Withdrawn** to keep its history, or use **Delete application** and confirm to remove it.

## Test

```sh
python -m pytest
```

The tests use Flask’s test client and a temporary SQLite database. Routes and input validation live in app.py, database setup lives in db.py and schema.sql, and Jinja renders the HTML in templates/.
