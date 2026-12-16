from datetime import date, timedelta
from decimal import Decimal
from math import tau
import re
from urllib.parse import urlsplit

from flask import Flask, abort, redirect, render_template, request, url_for

import db

app = Flask(__name__)
db.init_app(app)

STATUSES = ("Saved", "Applied", "Interviewing", "Offer", "Rejected", "Withdrawn")
FIELDS = (
    "company", "role", "location", "posting_url", "status", "applied_on",
    "notes", "expires_on", "hourly_salary",
)


@app.template_filter("display_date")
def display_date(value):
    parsed = date.fromisoformat(value)
    return f"{parsed:%B} {parsed.day}, {parsed.year}"


def read_form():
    values = {field: request.form.get(field, "").strip() for field in FIELDS}
    values["favorite"] = request.form.get("favorite") == "on"
    errors = {}
    required_fields = {
        "company": "Company", "role": "Role", "location": "Location",
        "posting_url": "Listing URL", "expires_on": "Deadline",
        "hourly_salary": "Salary", "notes": "Notes",
    }
    for field, label in required_fields.items():
        if not values[field]:
            errors[field] = f"{label} is required."
    if values["status"] not in STATUSES:
        errors["status"] = "Select a listed status."
    salary = values["hourly_salary"]
    if salary:
        if salary.casefold() == "not listed":
            values["hourly_salary"] = "Not Listed"
        elif re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", salary):
            values["hourly_salary"] = f"{Decimal(salary):.2f}"
        else:
            errors["hourly_salary"] = "Enter a non-negative hourly salary with up to two decimal places, or Not Listed."
    for field in ("applied_on", "expires_on"):
        if values[field]:
            try:
                parsed = date.fromisoformat(values[field])
                if parsed.isoformat() != values[field]:
                    raise ValueError
            except ValueError:
                label = {"applied_on": "application date", "expires_on": "deadline"}[field]
                errors[field] = f"Enter a valid {label} (YYYY-MM-DD)."
    if values["posting_url"]:
        try:
            url = urlsplit(values["posting_url"])
            if url.scheme not in ("http", "https") or not url.hostname or any(
                char.isspace() for char in url.netloc
            ):
                raise ValueError
            url.port  # Reading the port also validates its range.
        except ValueError:
            errors["posting_url"] = "Enter an http or https posting URL with a hostname."
    return values, errors


@app.get("/")
def home():
    return redirect(url_for("applications"))


@app.get("/applications")
def applications():
    query = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    conditions = []
    params = []
    view = request.args.get("view", "")
    if view == "favorites":
        conditions.append("favorite = 1")
    elif view == "expired":
        conditions.append("expires_on < ?")
        params.append(date.today().isoformat())
    elif view == "expiring":
        today = date.today()
        conditions.append("expires_on BETWEEN ? AND ?")
        params.extend((today.isoformat(), (today + timedelta(days=7)).isoformat()))
    if query:
        pattern = "%" + query.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        conditions.append("(company LIKE ? ESCAPE '!' OR role LIKE ? ESCAPE '!')")
        params.extend((pattern, pattern))
    if status:
        conditions.append("status = ?")
        params.append(status)
    sql = "SELECT * FROM applications"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    connection = db.get_db()
    page_size = 10
    count = connection.execute(sql.replace("SELECT *", "SELECT COUNT(*)", 1), params).fetchone()[0]
    page_count = max(1, (count + page_size - 1) // page_size)
    page = min(page_count, max(1, request.args.get("page", 1, type=int)))
    order = "expires_on, id" if view == "expiring" else "created_at DESC, id DESC"
    rows = connection.execute(
        f"{sql} ORDER BY {order} LIMIT ? OFFSET ?",
        (*params, page_size, (page - 1) * page_size),
    ).fetchall()
    return render_template("applications.html", rows=rows, view=view, query=query,
                           status=status, statuses=STATUSES, page=page, page_count=page_count,
                           full_page=len(rows) == page_size)


@app.route("/applications/new", methods=["GET", "POST"])
def new_application():
    return application_form()


def find_application(application_id):
    row = db.get_db().execute("SELECT * FROM applications WHERE id = ?", (application_id,)).fetchone()
    if row is None:
        abort(404)
    return row


@app.route("/applications/<int:application_id>/edit", methods=["GET", "POST"])
def edit_application(application_id):
    return application_form(find_application(application_id))


def application_form(row=None):
    values = row if row is not None else {}
    errors = {}
    if request.method == "POST":
        values, errors = read_form()
        if not errors:
            connection = db.get_db()
            params = tuple(values[field] or None for field in FIELDS) + (values["favorite"],)
            if row is None:
                connection.execute(
                    """INSERT INTO applications
                       (company, role, location, posting_url, status, applied_on,
                        notes, expires_on, hourly_salary, favorite)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", params)
            else:
                connection.execute(
                    """UPDATE applications SET company=?, role=?, location=?, posting_url=?,
                       status=?, applied_on=?, notes=?, expires_on=?,
                       hourly_salary=?, favorite=? WHERE id=?""",
                    (*params, row["id"]))
            connection.commit()
            return redirect(url_for("applications"))
    return render_template("application_form.html", values=values, errors=errors,
                           statuses=STATUSES, row=row, title="Edit application" if row else "Add application")


@app.route("/applications/<int:application_id>/delete", methods=["GET", "POST"])
def delete_application(application_id):
    row = find_application(application_id)
    if request.method == "POST":
        connection = db.get_db()
        connection.execute("DELETE FROM applications WHERE id = ?", (application_id,))
        connection.commit()
        return redirect(url_for("applications"))
    return render_template("confirm_delete.html", row=row, title="Delete application")


@app.context_processor
def application_summary():
    counts = dict.fromkeys(STATUSES, 0)
    counts.update(db.get_db().execute("SELECT status, COUNT(*) FROM applications GROUP BY status"))
    total = sum(counts.values())
    segments = []
    running = 0
    multiple_statuses = sum(count > 0 for count in counts.values()) > 1
    for status, count in counts.items():
        if count:
            start = running * 100 / total
            running += count
            share = count * 100 / total
            # Leave room for the rounded caps, even on very small slices.
            circumference = tau * 45
            width = min(8, share * circumference / 200)
            gap = width * 100 / circumference + min(0.8, share / 4) if multiple_statuses else 0
            segments.append({
                "status": status.lower(), "offset": -(start + gap / 2),
                "length": share - gap, "width": width,
            })
    return dict(counts=counts, total=total, segments=segments)
