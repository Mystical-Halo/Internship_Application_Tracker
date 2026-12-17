# Internship Application Tracker

A single-user Flask app for keeping internship applications in one place. Save job postings, track your progress, and see which deadlines are coming up.

![Light-mode Applications page showing fictional internship listings, status badges, and the application breakdown chart](docs/applications.png)

## What you can do

- Add, edit, and delete applications. Each record holds the company, role, location, work arrangement, listing link, deadline, hourly pay, status, and notes.
- Search by company or role and filter by status, saved role names, or work arrangement. Use the column controls to sort by status, company, deadline, or salary. On phones, use the sort menu. Applications and Favorites default to company A–Z. Expiring Soon defaults to earliest deadline first. Upcoming Interviews shows the next interview first, and Offers Received shows the newest offer first. Each page shows up to ten listings.
- When you filter or sort by a column, the desktop table gives that column more room and wraps long values.
- Open **Expiring Soon** to see expired Saved postings and unapplied Saved postings due within fourteen days. Expired rows have a trash icon for deleting the posting after confirmation.
- See the total application count and the count for each status in the sidebar. The app opens in Light mode by default. Switch themes from the header and the browser remembers your choice.
- Save a listing as **Interviewing** to record its required interview date and time. Use the tracker host’s local timezone. Save it as **Offer** to record the required date you received the offer.
- Saved postings without an application date show yellow deadlines when due in eight to fourteen days, orange when due within seven days, and red after the deadline passes.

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
2. Select the company name to edit the record and update its status. Check or uncheck **Favorite** directly in the table to add or remove it from **View Favorites**.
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
