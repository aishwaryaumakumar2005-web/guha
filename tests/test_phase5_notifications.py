from app.extensions import db
from app.models import AuditLog


def test_cron_notifications_fail_closed_without_secret(client, app, monkeypatch):
    monkeypatch.delenv('CRON_SECRET', raising=False)
    calls = []
    monkeypatch.setattr(app.notifier, 'run_all_checks', lambda: calls.append(True) or {})

    response = client.get('/api/cron/notify')

    assert response.status_code == 503
    assert calls == []


def test_cron_notifications_reject_placeholder_secret(client, app, monkeypatch):
    monkeypatch.setenv('CRON_SECRET', 'change-me-in-production')
    calls = []
    monkeypatch.setattr(app.notifier, 'run_all_checks', lambda: calls.append(True) or {})

    response = client.get('/api/cron/notify?key=change-me-in-production')

    assert response.status_code == 503
    assert calls == []


def test_cron_notifications_accept_header_secret_and_audit_run(client, app, monkeypatch):
    monkeypatch.setenv('CRON_SECRET', 'phase-five-secret')
    expected = {'attendance_alerts': 1, 'fee_reminders': 0, 'enquiry_followups': 2}
    monkeypatch.setattr(app.notifier, 'run_all_checks', lambda: expected)

    response = client.get('/api/cron/notify', headers={'X-Cron-Secret': 'phase-five-secret'})

    assert response.status_code == 200
    assert response.get_json()['results'] == expected
    assert response.get_json()['completed_at']
    with app.app_context():
        event = AuditLog.query.filter_by(action='NOTIFY', entity_type='NotificationRun').one()
        assert 'email' in event.changes
        assert 'attendance_alerts' in event.changes


def test_cron_notifications_accept_bearer_header(client, app, monkeypatch):
    monkeypatch.setenv('CRON_SECRET', 'phase-five-secret')
    monkeypatch.setattr(app.messenger, 'run_all_batches', lambda: {'sent': 3, 'failed': 0})

    response = client.get('/api/cron/whatsapp', headers={
        'Authorization': 'Bearer phase-five-secret',
    })

    assert response.status_code == 200
    assert response.get_json()['results'] == {'sent': 3, 'failed': 0}
