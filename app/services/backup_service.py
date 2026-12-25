"""Shared database backup and restore helpers.

The route modules keep their existing endpoints and delegate their JSON
snapshot operations here so the Admin and Extras screens apply the same
validation before replacing database rows.
"""

import json
import os
import shutil
import sqlite3
from datetime import date, datetime
from decimal import Decimal

from flask import current_app
from sqlalchemy import inspect, text

from app.extensions import db


def _json_safe(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.decode('utf-8', errors='replace')
    if isinstance(value, (int, float, str, bool)) or value is None:
        return value
    return str(value)


def dump_postgres(backup_path):
    """Write the JSON format accepted by both restore screens.

    A plain ``pg_dump`` file was previously written with a ``.json`` suffix,
    so the UI offered it for restore even though it could not be parsed.
    """
    try:
        inspector = inspect(db.engine)
        snapshot = {}
        for table_name in inspector.get_table_names():
            columns = [column['name'] for column in inspector.get_columns(table_name)]
            rows = db.session.execute(text(f'SELECT * FROM "{table_name}"')).fetchall()
            snapshot[table_name] = [
                dict(zip(columns, (_json_safe(value) for value in row))) for row in rows
            ]
        with open(backup_path, 'w', encoding='utf-8') as backup_file:
            json.dump(snapshot, backup_file, indent=1)
        return True, None
    except Exception as exc:
        return False, f'JSON snapshot failed: {exc}'


def validate_sqlite_backup(backup_path):
    """Return a useful error unless a file is a readable, consistent SQLite DB."""
    if not os.path.isfile(backup_path) or os.path.getsize(backup_path) == 0:
        return False, 'SQLite backup is missing or empty.'
    try:
        connection = sqlite3.connect(os.path.abspath(backup_path))
        try:
            result = connection.execute('PRAGMA integrity_check').fetchone()
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
        finally:
            connection.close()
        if not result or result[0] != 'ok':
            return False, 'SQLite backup failed its integrity check.'
        if 'user' not in tables:
            return False, 'SQLite backup does not contain the application user table.'
        return True, None
    except sqlite3.DatabaseError as exc:
        return False, f'Invalid SQLite backup: {exc}'


def restore_sqlite(backup_path, database_path):
    """Validate then atomically replace the SQLite database file."""
    valid, error = validate_sqlite_backup(backup_path)
    if not valid:
        return False, error
    temporary_path = f'{database_path}.restore-tmp'
    try:
        os.makedirs(os.path.dirname(os.path.abspath(database_path)), exist_ok=True)
        shutil.copy2(backup_path, temporary_path)
        os.replace(temporary_path, database_path)
        return True, None
    except OSError as exc:
        try:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)
        except OSError:
            pass
        return False, str(exc)


def _load_and_validate_json_snapshot(backup_path):
    """Validate the complete JSON shape and identifiers before any DB writes."""
    try:
        with open(backup_path, 'r', encoding='utf-8') as backup_file:
            snapshot = json.load(backup_file)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return None, f'Backup is not valid JSON: {exc}'

    if not isinstance(snapshot, dict) or not snapshot:
        return None, 'Backup must contain a non-empty table snapshot.'

    inspector = inspect(db.engine)
    schema = {
        table_name: {column['name'] for column in inspector.get_columns(table_name)}
        for table_name in inspector.get_table_names()
    }
    for table_name, rows in snapshot.items():
        if table_name not in schema:
            return None, f'Backup contains an unknown table: {table_name}.'
        if not isinstance(rows, list):
            return None, f'Backup rows for {table_name} must be a list.'
        expected_columns = None
        for row in rows:
            if not isinstance(row, dict):
                return None, f'Backup contains an invalid row for {table_name}.'
            if not set(row).issubset(schema[table_name]):
                return None, f'Backup contains unknown columns for {table_name}.'
            row_columns = frozenset(row)
            if expected_columns is None:
                expected_columns = row_columns
            elif row_columns != expected_columns:
                return None, f'Backup rows for {table_name} have inconsistent columns.'
    return snapshot, None


def restore_json(backup_path):
    """Restore a validated JSON snapshot inside one transaction."""
    snapshot, error = _load_and_validate_json_snapshot(backup_path)
    if error:
        return False, error

    try:
        inspector = inspect(db.engine)
        table_names = inspector.get_table_names()
        with db.engine.begin() as connection:
            if str(current_app.config.get('SQLALCHEMY_DATABASE_URI', '')).startswith('sqlite'):
                connection.execute(text('PRAGMA defer_foreign_keys = ON'))
            else:
                connection.execute(text('SET LOCAL session_replication_role = replica'))

            for table_name in table_names:
                if table_name in snapshot:
                    connection.execute(text(f'DELETE FROM "{table_name}"'))

            for table_name, rows in snapshot.items():
                if not rows:
                    continue
                columns = list(rows[0])
                column_sql = ', '.join(f'"{column}"' for column in columns)
                parameter_sql = ', '.join(f':v{index}' for index in range(len(columns)))
                statement = text(
                    f'INSERT INTO "{table_name}" ({column_sql}) VALUES ({parameter_sql})'
                )
                for row in rows:
                    connection.execute(statement, {
                        f'v{index}': row[column] for index, column in enumerate(columns)
                    })
        return True, None
    except Exception as exc:
        return False, str(exc)
