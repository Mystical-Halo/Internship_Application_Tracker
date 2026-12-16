# Internship Application Tracker

A single-user Flask app for keeping internship applications in one place. Save job postings, track your progress, and see which deadlines are coming up.

![Dark-mode Applications page showing fictional internship listings, status badges, and the application breakdown chart](docs/applications.png)

## What you can do

- Add, edit, and delete applications. Each record holds the company, role, location, listing link, deadline, hourly pay, status, and notes.
- Search by company or role and filter by status. The application table shows up to ten listings per page.
- Mark applications as favorites or open **Expiring Soon** to see postings with deadlines from today through seven days from now, earliest first. **Expired** shows deadlines that have passed.
- See the total application count and the count for each status in the sidebar. Switch between light and dark mode from the header. The browser remembers your theme choice.

## Run locally

Install Python 3, then run these commands from the repository root on macOS or Linux.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app init-db
python -m flask --app app run --port 5050
```

Open [the tracker on port 5050](http://127.0.0.1:5050). In a new terminal, activate the environment again before starting Flask. Press **Ctrl+C** to stop the server.

On Windows, create the environment with `py -m venv .venv` and activate it from PowerShell with `.\.venv\Scripts\Activate.ps1`. Then run the same install, database, and server commands.

The app starts with an empty database at `instance/tracker.sqlite3`. Listings persist across server restarts. Git ignores the entire `instance/` directory, so each clone starts with its own data. Run `init-db` after updating an older checkout to add any missing database columns.

## Track an application

1. On **Applications**, select **New Application**. Enter the posting details and notes. Choose **Saved** for a posting you haven’t applied to yet. You can leave **Application date** blank and enter **Not Listed** if the posting gives no hourly rate.
2. Select the company name to edit the record. Update the status as you hear back and use the **Favorite** checkbox to save it to **View Favorites**.
3. Choose **Withdrawn** to keep an application in your history, or use **Delete application** to remove it.

## Open it on another device

To access the same tracker from a phone or another computer on your Wi-Fi, stop the local server and start it with:

```sh
python -m flask --app app run --host 0.0.0.0 --port 5051
```

Open the host computer’s local IP address and port `5051` in the other device’s browser, for example `http://192.168.1.42:5051`. Keep the host computer awake and the server running. Use a trusted network because the tracker has no login and devices that connect share the same application list.

## Run the tests

```sh
python -m pytest
```

The tests use Flask’s test client and a temporary SQLite database. Flask handles routes and validation in `app.py`, SQLite setup lives in `db.py` and `schema.sql`, and the interface uses Jinja, CSS, and JavaScript.
