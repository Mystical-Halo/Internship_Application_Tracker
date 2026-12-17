# Internship Application Tracker

A single-user Flask app for tracking internship applications, deadlines, interviews, and offers.

![Light-mode tracker with fictional listings, favorite stars, deadline highlights, and the status chart](docs/applications.png)

## What you can do

| Tab | What it shows |
| --- | --- |
| **Applications** | All listings, sorted by company A–Z. Add a listing or click its company name to edit it. |
| **View Favorites** | Starred listings, sorted by company A–Z. Toggle the **Favorite** star directly in the table. |
| **Expiring Soon** | Expired Saved postings and unapplied Saved postings due from today through the next 14 days, earliest deadline first. The trash icon appears on expired rows and opens a confirmation. |
| **Upcoming Interviews** | Applications marked **Interviewing** with a scheduled date and time that has yet to pass, next interview first. |
| **Offers Received** | Applications marked **Offer**, newest offer first. Older offers without a recorded date have an **Add date** link. |

Search by company or role. Filter by status, saved role names, or work arrangement where available. Use the column arrows to change the sort order, or the **Sort by** menu on phones. Each page shows up to ten listings. The desktop table adjusts column widths when sorting or filtering so long values are easier to read.

Switching tabs, changing pages, and applying filters update the list in place. The header and theme stay visible, and your browser’s Back and Forward buttons let you revisit previous lists and filter settings.

The sidebar chart shows the total and counts by status. The app opens in **Light mode**, and your browser remembers any theme change. The deadline key shows yellow for 8–14 days left, orange for 0–7 days, and red for past deadlines on Saved postings without an application date.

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

A new installation starts with an empty database at `instance/tracker.sqlite3`. Listings persist across server restarts, and Git excludes the entire `instance/` directory. If you’re updating an older checkout, run `init-db` before starting Flask to add the interview and offer fields while keeping your existing listings.

## Track an application

1. On **Applications**, select **New Application**. Enter the company, role, location, work arrangement, listing URL, deadline, hourly pay, status, and notes. Choose **Saved** for a posting you haven’t applied to yet. **Application date** is optional. Enter **Not Listed** if the posting gives no hourly rate.
2. Select the company name to edit the record. When you choose **Interviewing**, pick the interview date in the calendar and set the hour, minute, and AM or PM in the time picker. Use the timezone of the computer running the tracker. Both selections are required to save.
3. When you choose **Offer**, select the date you received it. You can then find it in **Offers Received**.
4. Choose **Withdrawn** to keep a record in your history, or use **Delete application** to remove it after confirming.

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
