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
    "notes", "expires_on", "hourly_salary", "work_mode",
)
SORT_COLUMNS = {
    "status": "status COLLATE NOCASE",
    "company": "company COLLATE NOCASE",
    "deadline": "expires_on",
    "salary": "CASE WHEN hourly_salary <> 'Not Listed' THEN CAST(hourly_salary AS REAL) END",
}


@app.template_filter("display_date")
def display_date(value):
    parsed = date.fromisoformat(value)
    return f"{parsed:%B} {parsed.day}, {parsed.year}"


@app.template_filter("work_mode_label")
def work_mode_label(work_mode):
    return "On site" if work_mode == "In office" else work_mode


@app.template_filter("display_location")
def display_location(location, work_mode):
    if not work_mode:
        return location or "—"
    city, _ = db.split_legacy_location(location)
    return " · ".join(part for part in (city, work_mode_label(work_mode)) if part)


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
    if values["work_mode"] not in db.WORK_MODES:
        errors["work_mode"] = "Select On site, Hybrid, or Remote."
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
    view = request.args.get("view", "")
    status = request.args.get("status", "") if view not in ("expired", "expiring") else ""
    work_mode = request.args.get("work_mode")
    if work_mode not in db.WORK_MODES:
        work_mode = None
    role_filter = request.args.get("role", "").strip() or None
    today = date.today()
    today_iso = today.isoformat()
    week_end = (today + timedelta(days=7)).isoformat()
    highlight_end = (today + timedelta(days=14)).isoformat()
    conditions = []
    params = []
    if view == "favorites":
        conditions.append("favorite = 1")
    elif view == "expired":
        conditions.append("status = ? AND expires_on < ?")
        params.extend(("Saved", today_iso))
    elif view == "expiring":
        conditions.append("status = ? AND NULLIF(applied_on, '') IS NULL AND expires_on BETWEEN ? AND ?")
        params.extend(("Saved", today_iso, highlight_end))
    if query:
        pattern = "%" + query.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        conditions.append("(company LIKE ? ESCAPE '!' OR role LIKE ? ESCAPE '!')")
        params.extend((pattern, pattern))
    if status:
        conditions.append("status = ?")
        params.append(status)
    if work_mode:
        conditions.append("work_mode = ?")
        params.append(work_mode)
    if role_filter:
        conditions.append("role = ? COLLATE NOCASE")
        params.append(role_filter)
    sql = "SELECT * FROM applications"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    connection = db.get_db()
    roles = [row[0] for row in connection.execute(
        "SELECT MIN(role) FROM applications GROUP BY role COLLATE NOCASE ORDER BY 1 COLLATE NOCASE"
    )]
    page_size = 10
    count = connection.execute(sql.replace("SELECT *", "SELECT COUNT(*)", 1), params).fetchone()[0]
    page_count = max(1, (count + page_size - 1) // page_size)
    page = min(page_count, max(1, request.args.get("page", 1, type=int)))
    default_sort = "deadline" if view in ("expiring", "expired") else "company"
    requested_sort = request.args.get("sort")
    sort_args = {}
    if requested_sort in SORT_COLUMNS:
        sort_args = {
            "sort": requested_sort,
            "direction": "desc" if request.args.get("direction") == "desc" else "asc",
        }
    sort_column = sort_args.get("sort", default_sort)
    direction = sort_args.get("direction", "asc")
    sort_expression = SORT_COLUMNS[sort_column]
    rows = connection.execute(
        f"{sql} ORDER BY ({sort_expression}) IS NULL, {sort_expression} {direction}, id LIMIT ? OFFSET ?",
        (*params, page_size, (page - 1) * page_size),
    ).fetchall()
    return render_template("applications.html", rows=rows, view=view, query=query,
                           status=status, statuses=STATUSES, page=page, page_count=page_count,
                           full_page=len(rows) == page_size, today_iso=today_iso,
                           highlight_end=highlight_end, week_end=week_end,
                           columns=SORT_COLUMNS.keys(), sort_column=sort_column,
                           direction=direction, sort_args=sort_args,
                           work_mode=work_mode, work_modes=db.WORK_MODES,
                           role_filter=role_filter, roles=roles)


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


@app.post("/applications/<int:application_id>/favorite")
def set_favorite(application_id):
    connection = db.get_db()
    updated = connection.execute(
        "UPDATE applications SET favorite = ? WHERE id = ?",
        (request.form.get("favorite") == "on", application_id),
    )
    if not updated.rowcount:
        abort(404)
    connection.commit()
    list_args = {
        key: request.args[key]
        for key in ("view", "q", "status", "work_mode", "role", "sort", "direction", "page")
        if request.args.get(key)
    }
    return redirect(url_for("applications", **list_args))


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
                        notes, expires_on, hourly_salary, work_mode, favorite)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", params)
            else:
                connection.execute(
                    """UPDATE applications SET company=?, role=?, location=?, posting_url=?,
                       status=?, applied_on=?, notes=?, expires_on=?,
                       hourly_salary=?, work_mode=?, favorite=? WHERE id=?""",
                    (*params, row["id"]))
            connection.commit()
            return redirect(url_for("applications"))
    return render_template("application_form.html", values=values, errors=errors,
                           statuses=STATUSES, work_modes=db.WORK_MODES, row=row,
                           title="Edit application" if row else "Add application")


@app.route("/applications/<int:application_id>/delete", methods=["GET", "POST"])
def delete_application(application_id):
    row = find_application(application_id)
    expired_view = request.args.get("view") == "expired"
    list_url = url_for("applications")
    if expired_view:
        list_url = url_for("applications", view="expired", q=request.args.get("q", ""),
                           page=request.args.get("page", 1, type=int),
                           sort=request.args.get("sort"), direction=request.args.get("direction"),
                           work_mode=request.args.get("work_mode"), role=request.args.get("role"))
    if request.method == "POST":
        connection = db.get_db()
        connection.execute("DELETE FROM applications WHERE id = ?", (application_id,))
        connection.commit()
        return redirect(list_url)
    cancel_url = list_url if expired_view else url_for("edit_application", application_id=application_id)
    return render_template("confirm_delete.html", row=row, title="Delete application",
                           cancel_url=cancel_url)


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
