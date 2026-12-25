import json
import sqlite3

import app.routes.extras as extras_routes
from app.extensions import db
from app.models import Student
from app.services.backup_service import dump_postgres, restore_json, restore_sqlite


def test_invalid_json_backup_is_rejected_before_database_changes(app, tmp_path):
    snapshot = tmp_path / 'invalid.json'
    snapshot.write_text(json.dumps({'not_an_application_table': []}), encoding='utf-8')
    with app.app_context():
        before = Student.query.count()

        ok, error = restore_json(str(snapshot))

        assert not ok
        assert 'unknown table' in error
        assert Student.query.count() == before


def test_valid_json_snapshot_restores_data_transactionally(app, tmp_path):
    snapshot = tmp_path / 'valid.json'
    with app.app_context():
        original = Student.query.filter_by(email='student@guha.test').one()
        original_name = original.name
        ok, error = dump_postgres(str(snapshot))
        assert ok, error
        original.name = 'Changed after backup'
        db.session.commit()

        ok, error = restore_json(str(snapshot))
        assert ok, error
        db.session.expire_all()
        assert Student.query.filter_by(email='student@guha.test').one().name == original_name


def test_sqlite_restore_rejects_non_database_file_without_replacing_target(tmp_path):
    backup = tmp_path / 'bad.db'
    backup.write_text('not sqlite', encoding='utf-8')
    target = tmp_path / 'live.db'
    target.write_text('keep this file', encoding='utf-8')

    ok, error = restore_sqlite(str(backup), str(target))

    assert not ok
    assert 'Invalid SQLite backup' in error
    assert target.read_text(encoding='utf-8') == 'keep this file'


def test_sqlite_restore_atomically_replaces_with_valid_application_database(tmp_path):
    backup = tmp_path / 'good.db'
    target = tmp_path / 'live.db'
    with sqlite3.connect(backup) as connection:
        connection.execute('CREATE TABLE user (id INTEGER PRIMARY KEY, name TEXT)')
        connection.execute("INSERT INTO user (id, name) VALUES (1, 'backup')")
    target.write_text('old database', encoding='utf-8')

    ok, error = restore_sqlite(str(backup), str(target))

    assert ok, error
    with sqlite3.connect(target) as connection:
        assert connection.execute('SELECT name FROM user').fetchone()[0] == 'backup'


def test_upload_auto_restore_requires_server_confirmation(admin_client, app, tmp_path, monkeypatch):
    monkeypatch.setattr(extras_routes, 'get_backup_dir', lambda app: str(tmp_path))
    restored = []
    monkeypatch.setattr(extras_routes, '_restore_from_json', lambda path: restored.append(path) or (True, None))

    response = admin_client.post('/extras/backup/upload', data={
        'auto_restore': '1',
        'backup_file': (bytes_file('{}'), 'uploaded.json'),
    }, content_type='multipart/form-data')

    assert response.status_code == 302
    assert restored == []


def bytes_file(value):
    from io import BytesIO
    return BytesIO(value.encode('utf-8'))
