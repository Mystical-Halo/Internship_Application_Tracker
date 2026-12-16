import sqlite3
from pathlib import Path

import click
from flask import current_app, g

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
    connection.commit()


@click.command("init-db")
def init_db_command():
    init_db()
    click.echo("Initialized the database.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
