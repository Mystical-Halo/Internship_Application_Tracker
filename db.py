import sqlite3
from pathlib import Path

import click
from flask import current_app, g

WORK_MODES = ("In office", "Hybrid", "Remote")
LEGACY_MODE_NAMES = {
    "in office": "In office", "in-office": "In office",
    "on-site": "In office", "onsite": "In office", "on site": "In office",
    "hybrid": "Hybrid", "remote": "Remote",
}


def split_legacy_location(location):
    text = (location or "").strip()
    normalized = text.casefold()
    for label, mode in LEGACY_MODE_NAMES.items():
        if normalized == label:
            return "", mode
        if normalized.endswith(f" ({label})"):
            return text[:-len(label) - 3].rstrip(), mode
        if normalized.startswith(f"{label} (") and text.endswith(")"):
            return text[len(label) + 2:-1].strip(), mode
    return text, None


def get_db():
    if "db" not in g:
        database_path = Path(current_app.instance_path) / "tracker.sqlite3"

        g.db = sqlite3.connect(current_app.config.get("DATABASE", database_path))
        g.db.row_factory = sqlite3.Row

    return g.db

def close_db(error=None):
    connection = g.pop("db", None)

    if connection is not None:
        connection.close()

def init_db():
    Path(current_app.instance_path).mkdir(parents=True, exist_ok=True)

    connection = get_db()

    with current_app.open_resource("schema.sql") as schema_file:
        connection.executescript(schema_file.read().decode("utf-8"))

    # CREATE TABLE IF NOT EXISTS leaves older installations intact.
    connection.execute("BEGIN IMMEDIATE")
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(applications)")}
    if "favorite" not in columns:
        connection.execute("ALTER TABLE applications ADD COLUMN favorite INTEGER NOT NULL DEFAULT 0")
    if "expires_on" not in columns:
        connection.execute("ALTER TABLE applications ADD COLUMN expires_on TEXT")
    if "hourly_salary" not in columns:
        connection.execute("ALTER TABLE applications ADD COLUMN hourly_salary TEXT")
    if "interview_at" not in columns:
        connection.execute("ALTER TABLE applications ADD COLUMN interview_at TEXT")
    if "offer_received_on" not in columns:
        connection.execute("ALTER TABLE applications ADD COLUMN offer_received_on TEXT")
    if "work_mode" not in columns:
        connection.execute(
            "ALTER TABLE applications ADD COLUMN work_mode TEXT "
            "CHECK (work_mode IN ('In office', 'Hybrid', 'Remote'))"
        )
        updates = []
        for row in connection.execute("SELECT id, location FROM applications"):
            _, mode = split_legacy_location(row["location"])
            if mode:
                updates.append((mode, row["id"]))
        connection.executemany("UPDATE applications SET work_mode = ? WHERE id = ?", updates)
    connection.commit()


@click.command("init-db")
def init_db_command():
    init_db()
    click.echo("Initialized the database.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
