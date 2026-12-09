"""
database/db.py - everything needed to talk to the SQLite database.

Other files never open the database themselves. They call these functions:

    get_connection()        -> open a connection (foreign keys switched ON)
    initialize_database()   -> create all tables if they do not exist yet
    read_table(sql, params) -> run a SELECT and get a pandas DataFrame back
    run_sql(sql, params)    -> run one INSERT / UPDATE / DELETE and save it

All SQL uses "?" placeholders (parameterized queries). This stops bad input
from breaking the SQL and protects against SQL injection.
"""

import os
import sqlite3
from pathlib import Path

import pandas as pd

# Folder that contains the whole project (the folder above "database").
PROJECT_FOLDER = Path(__file__).resolve().parent.parent
SCHEMA_FILE = PROJECT_FOLDER / "database" / "schema.sql"
DEFAULT_DATABASE_FILE = PROJECT_FOLDER / "medistock.db"


def get_database_path():
    """Return the database file path.

    Normally this is medistock.db in the project folder.
    The automated tests set the MEDISTOCK_DB_PATH environment variable so they
    use a temporary database and never touch your real data.
    """
    custom_path = os.environ.get("MEDISTOCK_DB_PATH")
    if custom_path:
        return Path(custom_path)
    return DEFAULT_DATABASE_FILE


def get_connection():
    """Open a connection to the database.

    - foreign_keys = ON makes SQLite refuse rows that point to a missing medicine.
    - row_factory = sqlite3.Row lets us read columns by name, e.g. row["medicine_id"].
    """
    connection = sqlite3.connect(get_database_path())
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    """Create all tables from schema.sql (safe to call many times)."""
    with open(SCHEMA_FILE, "r", encoding="utf-8") as schema_file:
        schema_sql = schema_file.read()
    connection = get_connection()
    try:
        connection.executescript(schema_sql)
        connection.commit()
    finally:
        connection.close()


def read_table(sql, params=()):
    """Run a SELECT query and return the result as a pandas DataFrame."""
    connection = get_connection()
    try:
        result = pd.read_sql_query(sql, connection, params=params)
    finally:
        connection.close()
    return result


def read_one(sql, params=()):
    """Run a SELECT query and return only the first row (or None)."""
    connection = get_connection()
    try:
        row = connection.execute(sql, params).fetchone()
    finally:
        connection.close()
    return row


def run_sql(sql, params=()):
    """Run one INSERT, UPDATE or DELETE statement and save (commit) it.

    Returns the id of the last inserted row (useful after an INSERT).
    """
    connection = get_connection()
    try:
        cursor = connection.execute(sql, params)
        connection.commit()
        new_id = cursor.lastrowid
    finally:
        connection.close()
    return new_id


def clear_all_data():
    """Delete every row from every table (tables themselves are kept).

    Child tables are emptied first so foreign keys are never broken.
    """
    table_order = [
        "sale_allocations",
        "forecast_values",
        "forecast_runs",
        "sales",
        "batches",
        "holidays",
        "medicines",
    ]
    connection = get_connection()
    try:
        for table_name in table_order:
            connection.execute(f"DELETE FROM {table_name}")
        connection.commit()
    finally:
        connection.close()


def count_rows(table_name):
    """Return how many rows a table has (table name comes from our own code only)."""
    row = read_one(f"SELECT COUNT(*) AS total FROM {table_name}")
    return row["total"]
