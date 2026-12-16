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
                expires_on="2027-01-01", hourly_salary="Not Listed", notes="Research the team",
                work_mode="Hybrid")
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
    {"hourly_salary": ""}, {"work_mode": ""}, {"work_mode": "Unknown"},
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
    for company, offset in [
        ("End of Window", 14), ("Today Deadline", 0), ("Outside Window", 15),
        ("Past Deadline", -1), ("Tomorrow Deadline", 1),
    ]:
        submit(client, company=company, applied_on="", expires_on=(today + timedelta(days=offset)).isoformat())
    submit(client, company="Already Applied", status="Applied", applied_on="", expires_on=today.isoformat())
    submit(client, company="Saved With Application Date", expires_on=today.isoformat())
    with app.app_context():
        connection = db.get_db()
        connection.execute("INSERT INTO applications (company, role) VALUES (?, ?)", ("No Deadline", "Intern"))
        connection.commit()
    page = client.get("/applications?view=expiring").get_data(as_text=True)
    assert '<span>Expiring Soon</span></h1>' in page
    assert 'aria-label="Deadline color key"' in page
    assert page.index("Today Deadline") < page.index("Tomorrow Deadline") < page.index("End of Window")
    assert "Outside Window" not in page and "Past Deadline" not in page and "No Deadline" not in page
    assert "Already Applied" not in page and "Saved With Application Date" not in page
    assert '<select name="status"' not in page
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


def test_expired_view_only_shows_saved_listings_and_supports_deletion(client):
    today = date.today()
    yesterday = (today - timedelta(days=1)).isoformat()
    submit(client, company="Expired saved posting", expires_on=yesterday)
    submit(client, company="Saved posting due today", expires_on=today.isoformat())
    for status in STATUSES:
        if status != "Saved":
            submit(client, company=f"Expired {status} posting", status=status, expires_on=yesterday)

    expired_url = "/applications?view=expired&q=posting&page=1"
    delete_url = "/applications/1/delete?view=expired&q=posting&page=1"
    page = client.get(expired_url).get_data(as_text=True)
    assert "Expired saved posting" in page and "Saved posting due today" not in page
    assert all(f"Expired {status} posting" not in page for status in STATUSES if status != "Saved")
    assert 'href="/applications/1/delete?view=expired&amp;q=posting&amp;page=1"' in page
    assert b'class="row-delete"' not in client.get("/applications").data

    confirm = client.get(delete_url)
    assert b"Expired saved posting" in confirm.data
    assert b'href="/applications?view=expired&amp;q=posting&amp;page=1"' in confirm.data
    assert b"Expired saved posting" in client.get(expired_url).data
    deleted = client.post(delete_url)
    assert deleted.headers["Location"] == expired_url
    assert b"Expired saved posting" not in client.get("/applications").data
    assert b"Expired Applied posting" in client.get("/applications").data


def test_listing_details(client):
    response = submit(client, location="Austin, TX", expires_on="2027-01-05",
                      hourly_salary="25.5", posting_url="https://example.com/internship")
    assert response.status_code == 302
    page = client.get("/applications").get_data(as_text=True)
    assert all(f'aria-label="Sort by {column} ascending"' in page for column in ("deadline", "salary"))
    assert 'aria-label="Filter by work arrangement"' in page
    assert "Sort by location" not in page and "Sort by listing" not in page
    assert "Austin, TX" in page and "January 5, 2027" in page and "$25.50/hr" in page
    assert 'href="https://example.com/internship" class="with-icon listing-link"' in page
    assert 'aria-label="View listing for North Works"><span>View</span>' in page
    assert 'data-column="listing" data-fixed-width' in page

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
    for index in reversed(range(11)):
        submit(client, company=f"Matching Company {index:02}", status="Applied")
    submit(client, company="Matching Saved")
    query = {"q": "Matching", "status": "Applied"}
    first = client.get("/applications", query_string=query).get_data(as_text=True)
    assert "Page 1 of 2" in first and 'aria-label="Next page"' in first
    assert first.count('<tr role="row">') == 11
    assert "Matching Company 00" in first and "Matching Company 10" not in first
    assert "Matching Saved" not in first
    second = client.get("/applications", query_string={**query, "page": 2}).get_data(as_text=True)
    assert "Page 2 of 2" in second and 'aria-label="Previous page"' in second
    assert "Matching Company 10" in second and "Matching Company 00" not in second


def test_applications_and_favorites_sort_by_company(client):
    for company in ("Zebra Fields", "alpha Plaza", "Bravo Labs"):
        submit(client, company=company, favorite="on")
    for url in ("/applications", "/applications?view=favorites"):
        page = client.get(url).get_data(as_text=True)
        assert page.index("alpha Plaza") < page.index("Bravo Labs") < page.index("Zebra Fields")


def test_deadline_highlight_boundaries(client):
    today = date.today()
    deadlines = {
        offset: (today + timedelta(days=offset)).isoformat() for offset in (-1, 0, 7, 8, 14, 15)
    }
    for offset, deadline in deadlines.items():
        submit(client, company=f"Deadline Demo {offset}", expires_on=deadline, applied_on="")
    applied_deadline = (today + timedelta(days=1)).isoformat()
    dated_deadline = (today + timedelta(days=2)).isoformat()
    submit(client, company="Already Applied", status="Applied", expires_on=applied_deadline, applied_on="")
    submit(client, company="Saved With Application Date", expires_on=dated_deadline)
    page = client.get("/applications").get_data(as_text=True)
    for offset, deadline in deadlines.items():
        if offset == -1:
            assert f'datetime="{deadline}" class="deadline-highlight deadline-expired"' in page
        elif offset in (0, 7):
            assert f'datetime="{deadline}" class="deadline-highlight deadline-urgent"' in page
        elif offset in (8, 14):
            assert f'datetime="{deadline}" class="deadline-highlight deadline-soon"' in page
        else:
            assert f'<time datetime="{deadline}">' in page
    assert f'<time datetime="{applied_deadline}">' in page
    assert f'<time datetime="{dated_deadline}">' in page


def test_expired_defaults_to_earliest_deadline(client):
    today = date.today()
    submit(client, company="A Later Deadline", expires_on=(today - timedelta(days=1)).isoformat())
    submit(client, company="Z Earlier Deadline", expires_on=(today - timedelta(days=5)).isoformat())
    page = client.get("/applications?view=expired").get_data(as_text=True)
    assert page.index("Z Earlier Deadline") < page.index("A Later Deadline")
    assert 'aria-sort="ascending"' in page and 'aria-label="Sort by deadline descending"' in page


def test_sort_salary_uses_numeric_order_and_keeps_filters(client):
    for company, salary in (("Demo Top Pay", "105"), ("Demo Low Pay", "9"), ("Demo Unlisted", "Not Listed")):
        submit(client, company=company, hourly_salary=salary, status="Applied", favorite="on")
    submit(client, company="Unrelated High Pay", hourly_salary="250", status="Applied", favorite="on")
    query = {"view": "favorites", "q": "Demo", "status": "Applied", "sort": "salary"}
    ascending = client.get("/applications", query_string=query).get_data(as_text=True)
    assert ascending.index("Demo Low Pay") < ascending.index("Demo Top Pay") < ascending.index("Demo Unlisted")
    assert 'view=favorites&amp;q=Demo&amp;status=Applied&amp;sort=salary&amp;direction=desc' in ascending
    descending = client.get("/applications", query_string={**query, "direction": "desc"}).get_data(as_text=True)
    assert descending.index("Demo Top Pay") < descending.index("Demo Low Pay") < descending.index("Demo Unlisted")
    assert "Unrelated High Pay" not in descending
    assert 'aria-sort="descending"' in descending
    assert 'data-expand="salary"' in descending


def test_work_arrangement_filter_and_edit(client):
    for company, mode in (("Demo Office", "In office"), ("Demo Hybrid", "Hybrid"), ("Demo Remote", "Remote")):
        submit(client, company=company, work_mode=mode, status="Applied", favorite="on")
    on_site = client.get("/applications", query_string={"work_mode": "In office"}).data
    assert b"Demo Office" in on_site and "Austin · On site".encode() in on_site
    assert b'value="In office" selected>On site</option>' in on_site
    assert b'value="In office" selected>On site</option>' in client.get("/applications/1/edit").data

    query = {"view": "favorites", "q": "Demo", "status": "Applied", "work_mode": "Hybrid"}
    page = client.get("/applications", query_string=query).get_data(as_text=True)
    assert "Demo Hybrid" in page and "Austin · Hybrid" in page
    assert "Demo Office" not in page and "Demo Remote" not in page
    assert 'status=Applied&amp;work_mode=Hybrid&amp;sort=salary' in page

    response = client.post("/applications/2/edit", data=application_data(
        company="Demo Hybrid", work_mode="Remote", status="Applied", favorite="on",
    ))
    assert response.status_code == 302
    assert b"Demo Hybrid" not in client.get("/applications", query_string=query).data
    remote = client.get("/applications", query_string={**query, "work_mode": "Remote"}).data
    assert b"Demo Hybrid" in remote and b"Demo Remote" in remote


def test_role_filter_lists_saved_roles_and_combines_with_other_filters(client):
    submit(client, company="Matching Company", role="Data Intern", work_mode="Hybrid")
    submit(client, company="Remote Company", role="data intern", work_mode="Remote")
    submit(client, company="Design Company", role="Design Intern", work_mode="Hybrid")
    page = client.get("/applications", query_string={
        "role": "Data Intern", "work_mode": "Hybrid", "status": "Saved",
    }).get_data(as_text=True)
    assert "Matching Company" in page and "Remote Company" not in page and "Design Company" not in page
    assert page.count('<option value="Data Intern" selected>Data Intern</option>') == 2
    assert '<option value="data intern">' not in page
    assert '<option value="Design Intern">Design Intern</option>' in page
    assert "Sort by role" not in page
    assert all(f'data-expand="{name}"' in page for name in ("status", "role", "location"))
    unfiltered = client.get("/applications").get_data(as_text=True)
    assert all(f'data-expand="{name}"' not in unfiltered for name in ("status", "role", "location"))
    assert "data-adaptive-columns" not in unfiltered
    empty = client.get("/applications", query_string={"role": "Design Intern", "work_mode": "Remote"})
    assert b"No applications match your filters." in empty.data
    assert b'aria-label="Filter by role"' in empty.data


def test_favorite_checkbox_adds_and_removes_listing(client):
    submit(client, company="Demo Company")
    favorite_url = "/applications/1/favorite"
    assert client.get(favorite_url).status_code == 405
    assert b"Demo Company" not in client.get("/applications?view=favorites").data
    assert client.post(favorite_url, data={"favorite": "on"}).headers["Location"] == "/applications"

    query = {"view": "favorites", "q": "Demo", "work_mode": "Hybrid", "sort": "salary", "direction": "desc"}
    favorites = client.get("/applications", query_string=query).get_data(as_text=True)
    assert 'aria-label="Favorite Demo Company · Software Intern"' in favorites and "checked onchange" in favorites

    response = client.post(favorite_url, query_string=query)
    assert "view=favorites&q=Demo&work_mode=Hybrid&sort=salary&direction=desc" in response.headers["Location"]
    assert b"Demo Company" not in client.get(response.headers["Location"]).data
    assert b"Demo Company" in client.get("/applications").data
    assert client.post("/applications/999/favorite").status_code == 404


def test_work_arrangement_migrates_legacy_locations(tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "DATABASE", tmp_path / "older-tracker.sqlite3")
    with app.app_context():
        with app.open_resource("schema.sql") as schema:
            legacy_schema = "\n".join(line for line in schema.read().decode().splitlines()
                                      if "work_mode" not in line)
        connection = db.get_db()
        connection.executescript(legacy_schema)
        locations = ("Austin, TX (Hybrid)", "Boston, MA (On-site)", "Remote (US)", "Denver, CO")
        connection.executemany(
            "INSERT INTO applications (company, role, location) VALUES ('Demo', 'Intern', ?)",
            [(location,) for location in locations],
        )
        connection.commit()
        db.init_db()
        db.init_db()
        rows = connection.execute("SELECT location, work_mode FROM applications ORDER BY id")
        assert list(map(tuple, rows)) == list(zip(locations, ("Hybrid", "In office", "Remote", None)))
