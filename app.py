from datetime import date
from urllib.parse import urlsplit

from flask import Flask, abort, redirect, render_template, request, url_for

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
    query = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    conditions = []
    params = []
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
    rows = db.get_db().execute(sql + " ORDER BY created_at DESC, id DESC", params).fetchall()
    return render_template("applications.html", rows=rows, query=query, status=status, statuses=STATUSES)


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
    values = row if row is not None else {"status": "Saved"}
    errors = []
    if request.method == "POST":
        values, errors = read_form()
        if not errors:
            connection = db.get_db()
            params = tuple(values[field] or None for field in FIELDS)
            if row is None:
                connection.execute(
                    """INSERT INTO applications
                       (company, role, location, posting_url, status, applied_on, follow_up_on, notes)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", params)
            else:
                connection.execute(
                    """UPDATE applications SET company=?, role=?, location=?, posting_url=?,
                       status=?, applied_on=?, follow_up_on=?, notes=? WHERE id=?""",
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


@app.get("/dashboard")
def dashboard():
    connection = db.get_db()
    counts = dict.fromkeys(STATUSES, 0)
    counts.update(connection.execute("SELECT status, COUNT(*) FROM applications GROUP BY status"))
    due = connection.execute(
        """SELECT * FROM applications WHERE status IN (?, ?) AND follow_up_on <= ?
           ORDER BY follow_up_on, id""", ("Applied", "Interviewing", date.today().isoformat())
    ).fetchall()
    return render_template("dashboard.html", title="Dashboard", counts=counts, due=due)
