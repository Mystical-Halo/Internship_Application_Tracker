from datetime import date, datetime, timedelta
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
    "notes", "expires_on", "hourly_salary", "work_mode", "interview_at", "offer_received_on",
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


@app.template_filter("display_datetime")
def display_datetime(value):
    parsed = datetime.fromisoformat(value)
    time = f"{parsed.hour % 12 or 12}:{parsed.minute:02d} {'AM' if parsed.hour < 12 else 'PM'}"
    return f"{display_date(parsed.date().isoformat())} · {time}"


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
    if values["status"] == "Interviewing":
        if "interview_date" in request.form or "interview_time" in request.form:
            values["interview_date"] = request.form.get("interview_date", "").strip()
            values["interview_time"] = request.form.get("interview_time", "").strip()
            values["interview_at"] = (
                f"{values['interview_date']}T{values['interview_time']}"
                if values["interview_date"] and values["interview_time"] else ""
            )
        interview = values["interview_at"]
        if not interview:
            errors["interview_at"] = "Enter the interview date and time."
        else:
            try:
                parsed = datetime.fromisoformat(interview)
                if parsed.isoformat(timespec="minutes") != interview:
                    raise ValueError
            except ValueError:
                errors["interview_at"] = "Enter a valid interview date and time."
    else:
        values["interview_at"] = ""
    if values["status"] == "Offer":
        if not values["offer_received_on"]:
            errors["offer_received_on"] = "Enter the date you received the offer."
    else:
        values["offer_received_on"] = ""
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
    date_labels = {"applied_on": "application date", "expires_on": "deadline",
                   "offer_received_on": "offer received date"}
    for field, label in date_labels.items():
        if values[field]:
            try:
                parsed = date.fromisoformat(values[field])
                if parsed.isoformat() != values[field]:
                    raise ValueError
            except ValueError:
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
    if view == "expired":
        return redirect(url_for("applications", view="expiring", q=query,
                                page=request.args.get("page"), sort=request.args.get("sort"),
                                direction=request.args.get("direction"), work_mode=request.args.get("work_mode"),
                                role=request.args.get("role")))
    fixed_status = view in ("expiring", "interviews", "offers")
    status = "" if fixed_status else request.args.get("status", "")
    work_mode = request.args.get("work_mode")
    if work_mode not in db.WORK_MODES:
        work_mode = None
    role_filter = request.args.get("role", "").strip() or None
    now = datetime.now()
    today = now.date()
    today_iso = today.isoformat()
    week_end = (today + timedelta(days=7)).isoformat()
    highlight_end = (today + timedelta(days=14)).isoformat()
    conditions = []
    params = []
    if view == "favorites":
        conditions.append("favorite = 1")
    elif view == "expiring":
        conditions.append("status = ? AND expires_on <= ? AND (expires_on < ? OR NULLIF(applied_on, '') IS NULL)")
        params.extend(("Saved", highlight_end, today_iso))
    elif view == "interviews":
        conditions.append("status = ? AND interview_at >= ?")
        params.extend(("Interviewing", now.isoformat(timespec="minutes")))
    elif view == "offers":
        conditions.append("status = ?")
        params.append("Offer")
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
    sort_columns = SORT_COLUMNS.copy()
    date_column = "deadline"
    if view in ("interviews", "offers"):
        date_column = "interview" if view == "interviews" else "offer"
        sort_columns.pop("deadline")
        sort_columns[date_column] = "interview_at" if view == "interviews" else "offer_received_on"
    default_sort = date_column if fixed_status else "company"
    default_direction = "desc" if view == "offers" else "asc"
    requested_sort = request.args.get("sort")
    sort_args = {}
    if requested_sort in sort_columns:
        sort_args = {
            "sort": requested_sort,
            "direction": "desc" if request.args.get("direction") == "desc" else "asc",
        }
    sort_column = sort_args.get("sort", default_sort)
    direction = sort_args.get("direction", default_direction)
    sort_expression = sort_columns[sort_column]
    rows = connection.execute(
        f"{sql} ORDER BY ({sort_expression}) IS NULL, {sort_expression} {direction}, id LIMIT ? OFFSET ?",
        (*params, page_size, (page - 1) * page_size),
    ).fetchall()
    return render_template("applications.html", rows=rows, view=view, query=query,
                           status=status, statuses=STATUSES, page=page, page_count=page_count,
                           full_page=len(rows) == page_size, today_iso=today_iso,
                           highlight_end=highlight_end, week_end=week_end,
                           columns=sort_columns.keys(), sort_column=sort_column,
                           direction=direction, sort_args=sort_args,
                           work_mode=work_mode, work_modes=db.WORK_MODES,
                           role_filter=role_filter, roles=roles, date_column=date_column,
                           fixed_status=fixed_status)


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
                        notes, expires_on, hourly_salary, work_mode, interview_at, offer_received_on, favorite)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", params)
            else:
                connection.execute(
                    """UPDATE applications SET company=?, role=?, location=?, posting_url=?,
                       status=?, applied_on=?, notes=?, expires_on=?,
                       hourly_salary=?, work_mode=?, interview_at=COALESCE(?, interview_at),
                       offer_received_on=COALESCE(?, offer_received_on), favorite=? WHERE id=?""",
                    (*params, row["id"]))
            connection.commit()
            return redirect(url_for("applications"))
    return render_template("application_form.html", values=values, errors=errors,
                           statuses=STATUSES, work_modes=db.WORK_MODES, row=row,
                           title="Edit application" if row else "Add application")


@app.route("/applications/<int:application_id>/delete", methods=["GET", "POST"])
def delete_application(application_id):
    connection = db.get_db()
    if request.method == "POST":
        connection.execute("BEGIN IMMEDIATE")
    row = find_application(application_id)
    deadline_view = request.args.get("view") in ("expiring", "expired")
    list_url = url_for("applications")
    if deadline_view:
        if row["status"] != "Saved" or not row["expires_on"] or row["expires_on"] >= date.today().isoformat():
            abort(409, "Only expired saved listings can be deleted from Expiring Soon.")
        list_url = url_for("applications", view="expiring", q=request.args.get("q", ""),
                           page=request.args.get("page", 1, type=int),
                           sort=request.args.get("sort"), direction=request.args.get("direction"),
                           work_mode=request.args.get("work_mode"), role=request.args.get("role"))
    if request.method == "POST":
        connection.execute("DELETE FROM applications WHERE id = ?", (application_id,))
        connection.commit()
        return redirect(list_url)
    cancel_url = list_url if deadline_view else url_for("edit_application", application_id=application_id)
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
