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


def submit(client, company="North Works", role="Software Intern", status="Saved", **extra):
    return client.post("/applications/new", data=dict(company=company, role=role, status=status, **extra))


def test_save(client):
    response = submit(client, company=" North Works ")
    assert response.headers["Location"] == "/applications"
    assert b"North Works" in client.get("/applications").data
    with app.app_context():
        row = db.get_db().execute("SELECT * FROM applications").fetchone()
        assert (row["company"], row["applied_on"], row["follow_up_on"]) == ("North Works", None, None)


@pytest.mark.parametrize("invalid", [
    {"company": " "}, {"role": ""}, {"posting_url": "ftp://example.org"},
    {"status": "Unknown"}, {"follow_up_on": "2027-02-30"},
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
    client.post("/applications/1/edit", data=dict(company="North Works", role="Software Intern",
                                                 status="Applied", applied_on="2026-12-15"))
    with app.app_context():
        rows = db.get_db().execute("SELECT status, applied_on FROM applications ORDER BY id")
        assert list(map(tuple, rows)) == [("Applied", "2026-12-15"), ("Saved", None)]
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


def test_dashboard(client):
    today = date.today()
    for company, status, offset in [
        ("Due Today", "Applied", 0), ("Earlier", "Interviewing", -1),
        ("Upcoming", "Applied", 1), ("Inactive", "Rejected", -1)
    ]:
        submit(client, company=company, status=status, follow_up_on=(today + timedelta(days=offset)).isoformat())
    page = client.get("/dashboard").get_data(as_text=True)
    assert page.index("Earlier") < page.index("Due Today")
    assert "Upcoming" not in page and "Inactive" not in page
    assert "<dt>Offer</dt><dd>0</dd>" in page and "<dt>Applied</dt><dd>2</dd>" in page
