from datetime import date, timedelta

import pytest

import db
from app import STATUSES, app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "DATABASE", tmp_path / "tracker.sqlite3")
    monkeypatch.setitem(app.config, "TESTING", True)
    with app.app_context():
        db.init_db()
    return app.test_client()


def application_data(company="North Works", role="Software Intern", status="Saved", **extra):
    data = dict(company=company, role=role, status=status, location="Austin",
                posting_url="https://example.org/listing", applied_on="2026-12-01",
                expires_on="2027-01-01", hourly_salary="Not Listed", notes="Research the team")
    data.update(extra)
    return data


def submit(client, **extra):
    return client.post("/applications/new", data=application_data(**extra))


def test_save(client):
    response = submit(client, company=" North Works ", applied_on="")
    assert response.headers["Location"] == "/applications"
    assert b"North Works" in client.get("/applications").data
    with app.app_context():
        row = db.get_db().execute("SELECT * FROM applications").fetchone()
        assert (row["company"], row["applied_on"], row["expires_on"]) == ("North Works", None, "2027-01-01")


@pytest.mark.parametrize("invalid", [
    {"company": " "}, {"role": ""}, {"posting_url": "ftp://example.org"},
    {"status": "Unknown"}, {"status": ""}, {"expires_on": "2027-02-30"},
    {"location": ""}, {"posting_url": ""}, {"applied_on": "2027-02-30"}, {"expires_on": ""},
    {"hourly_salary": ""},
])
def test_validation(client, invalid):
    response = submit(client, notes="Keep these notes", **invalid)
    assert b'role="alert"' in response.data and b"Keep these notes" in response.data
    with app.app_context():
        assert db.get_db().execute("SELECT count(*) FROM applications").fetchone()[0] == 0


def test_edit_and_delete(client):
    submit(client)
    submit(client, company="West Works")
    assert b"North Works" in client.get("/applications/1/edit").data
    client.post("/applications/1/edit", data=application_data(status="Applied", applied_on="2026-12-15"))
    with app.app_context():
        rows = db.get_db().execute("SELECT status, applied_on FROM applications ORDER BY id")
        assert list(map(tuple, rows)) == [("Applied", "2026-12-15"), ("Saved", "2026-12-01")]
    assert b"Keep application" in client.get("/applications/1/delete").data
    assert b"North Works" in client.get("/applications").data
    client.post("/applications/1/delete")
    page = client.get("/applications").data
    assert b"West Works" in page and b"North Works" not in page
    for action in ("edit", "delete"):
        for method in (client.get, client.post):
            assert method(f"/applications/1/{action}").status_code == 404


def test_filters(client):
    submit(client, company="Texas Labs")
    submit(client, company="West Works", role="Texas Intern", status="Applied")
    submit(client, company="East Works", status="Applied")
    both = client.get("/applications?q=texas").data
    assert b"Texas Labs" in both and b"West Works" in both and b"East Works" not in both
    one = client.get("/applications?q=texas&status=Applied").data
    assert b"West Works" in one and b"Texas Labs" not in one and b"East Works" not in one
    assert b"No applications match" in client.get("/applications?q=absent").data


def test_expiring_soon(client):
    today = date.today()
    for company, status, offset in [
        ("End of Window", "Applied", 7), ("Today Deadline", "Interviewing", 0),
        ("Outside Window", "Applied", 8), ("Past Deadline", "Rejected", -1),
        ("Tomorrow Deadline", "Saved", 1),
    ]:
        submit(client, company=company, status=status, expires_on=(today + timedelta(days=offset)).isoformat())
    with app.app_context():
        connection = db.get_db()
        connection.execute("INSERT INTO applications (company, role) VALUES (?, ?)", ("No Deadline", "Intern"))
        connection.commit()
    page = client.get("/applications?view=expiring").get_data(as_text=True)
    assert '<span>Expiring Soon</span></h1>' in page
    assert page.index("Today Deadline") < page.index("Tomorrow Deadline") < page.index("End of Window")
    assert "Outside Window" not in page and "Past Deadline" not in page and "No Deadline" not in page
    assert client.get("/dashboard").status_code == 404


def test_sidebar_views(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    submit(client, company="Past Posting", favorite="on", expires_on=yesterday)
    submit(client, company="Current Posting", status="Applied", expires_on=date.today().isoformat())
    for view in ("favorites", "expired"):
        page = client.get("/applications", query_string={"view": view}).get_data(as_text=True)
        assert "<span>New Application</span>" not in page
        assert "Past Posting" in page and "Current Posting" not in page
        assert "Saved <strong>1</strong>" in page and "Applied <strong>1</strong>" in page
        assert "Offer <strong>0</strong>" in page
        assert "<strong>2</strong>" in page


def test_listing_details(client):
    response = submit(client, location="Austin, TX", expires_on="2027-01-05",
                      hourly_salary="25.5", posting_url="https://example.com/internship")
    assert response.status_code == 302
    page = client.get("/applications").get_data(as_text=True)
    assert all(f'scope="col">{label}</th>' in page for label in ("Location", "Deadline", "Salary", "Listing"))
    assert "Austin, TX" in page and "January 5, 2027" in page and "$25.50/hr" in page
    assert 'href="https://example.com/internship" class="with-icon listing-link"><span>View listing</span>' in page

    edit = client.get("/applications/1/edit").get_data(as_text=True)
    assert 'name="hourly_salary"' in edit and 'value="25.50"' in edit
    response = client.post("/applications/1/edit", data=application_data(hourly_salary="28"))
    assert response.status_code == 302
    assert b"$28.00/hr" in client.get("/applications").data


def test_invalid_hourly_salary(client):
    response = submit(client, hourly_salary="24.999")
    assert b"Enter a non-negative hourly salary" in response.data
    assert b"North Works" not in client.get("/applications").data


def test_notes_required(client):
    response = submit(client, notes=" ")
    assert b"Notes is required." in response.data
    assert b"North Works" not in client.get("/applications").data


def test_salary_not_listed(client):
    assert submit(client, hourly_salary="not listed").status_code == 302
    assert b"<span>Not Listed</span></td>" in client.get("/applications").data


def test_pagination_keeps_filters(client):
    for index in range(11):
        submit(client, company=f"Matching Company {index}", status="Applied")
    submit(client, company="Matching Saved")
    query = {"q": "Matching", "status": "Applied"}
    first = client.get("/applications", query_string=query).get_data(as_text=True)
    assert "Page 1 of 2" in first and 'aria-label="Next page"' in first
    assert first.count('<td role="cell">') == 70
    assert "Matching Company 0" not in first and "Matching Saved" not in first
    second = client.get("/applications", query_string={**query, "page": 2}).get_data(as_text=True)
    assert "Page 2 of 2" in second and 'aria-label="Previous page"' in second
    assert "Matching Company 0" in second and "Matching Company 10" not in second
