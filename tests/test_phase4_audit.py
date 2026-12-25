import json
from datetime import datetime, timedelta

import app.routes.extras as extras_routes
from app.extensions import db
from app.models import AuditLog


def _log(app, username, action, entity_type, changes, age_days=0):
    with app.app_context():
        row = AuditLog(
            username=username,
            action=action,
            entity_type=entity_type,
            changes=json.dumps(changes),
            timestamp=datetime.utcnow() - timedelta(days=age_days),
        )
        db.session.add(row)
        db.session.commit()
        return row.id


def test_audit_log_filters_user_text_and_dates(admin_client, app):
    _log(app, 'finance-user', 'VOID', 'FeeRecord', {'reason': 'duplicate receipt'})
    _log(app, 'other-user', 'UPDATE', 'Student', {'name': 'Different change'}, age_days=12)

    response = admin_client.get(
        '/admin/audit-log?username=finance&search=duplicate&from_date='
        f'{datetime.utcnow().date().isoformat()}&to_date={datetime.utcnow().date().isoformat()}'
    )

    assert response.status_code == 200
    assert b'finance-user' in response.data
    assert b'duplicate receipt' in response.data
    assert b'other-user' not in response.data


def test_audit_csv_export_uses_same_filters(admin_client, app):
    _log(app, 'export-match', 'RESTORE', 'Database', {'filename': 'snapshot.json'})
    _log(app, 'export-other', 'UPDATE', 'Student', {'filename': 'student'})

    response = admin_client.get('/admin/audit-log/export?action=RESTORE&search=snapshot.json')

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'export-match' in body
    assert 'export-other' not in body


def test_extras_backup_creation_is_audited(admin_client, app, tmp_path, monkeypatch):
    monkeypatch.setattr(extras_routes, 'get_backup_dir', lambda app: str(tmp_path))
    monkeypatch.setattr(extras_routes, '_db_is_sqlite', lambda: False)

    def write_snapshot(path):
        with open(path, 'w', encoding='utf-8') as snapshot:
            json.dump({'student': []}, snapshot)
        return True, None

    monkeypatch.setattr(extras_routes, '_dump_postgres', write_snapshot)
    response = admin_client.post('/extras/backup/create', headers={'X-Requested-With': 'fetch'})

    assert response.status_code == 200
    filename = response.get_json()['filename']
    with app.app_context():
        audit = AuditLog.query.filter_by(action='BACKUP', entity_type='DatabaseBackup').one()
        assert filename in audit.changes
        assert audit.username == 'admin'
