from datetime import date
from urllib.parse import urlsplit

from flask import Flask, redirect, render_template, request, url_for

import db

app = Flask(__name__)
db.init_app(app)

STATUSES = ("Saved", "Applied", "Interviewing", "Offer", "Rejected", "Withdrawn")
FIELDS = ("company", "role", "location", "posting_url", "status", "applied_on", "follow_up_on", "notes")


def read_form():
    values = {field: request.form.get(field, "").strip() for field in FIELDS}
    errors = []
    for field in ("company", "role"):
        if not values[field]:
            errors.append(f"{field.capitalize()} is required.")
    if values["status"] not in STATUSES:
        errors.append("Select a listed status.")
    for field in ("applied_on", "follow_up_on"):
        if values[field]:
            try:
                parsed = date.fromisoformat(values[field])
                if parsed.isoformat() != values[field]:
                    raise ValueError
            except ValueError:
                errors.append(f"Enter a valid {field.replace('_', ' ')} date (YYYY-MM-DD).")
    if values["posting_url"]:
        try:
            url = urlsplit(values["posting_url"])
            if url.scheme not in ("http", "https") or not url.hostname or any(
                char.isspace() for char in url.netloc
            ):
                raise ValueError
            url.port  # Reading the port also validates its range.
        except ValueError:
            errors.append("Enter an http or https posting URL with a hostname.")
    return values, errors


@app.get("/")
def home():
    return redirect(url_for("applications"))


@app.get("/applications")
def applications():
    rows = db.get_db().execute("SELECT * FROM applications ORDER BY created_at DESC, id DESC")
    return render_template("applications.html", rows=rows.fetchall())


@app.route("/applications/new", methods=["GET", "POST"])
def new_application():
    values = {"status": "Saved"}
    errors = []
    if request.method == "POST":
        values, errors = read_form()
        if not errors:
            connection = db.get_db()
            connection.execute(
                """INSERT INTO applications
                   (company, role, location, posting_url, status, applied_on, follow_up_on, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                tuple(values[field] or None for field in FIELDS),
            )
            connection.commit()
            return redirect(url_for("applications"))
    return render_template("application_form.html", values=values, errors=errors,
                           statuses=STATUSES, title="Add application")
