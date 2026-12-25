from app.extensions import db
from app.models import GoogleSyncConnection, SystemSetting


def test_manual_email_all_checks_have_one_post_entry_point(admin_client, app, monkeypatch):
    calls = []
    monkeypatch.setattr(app.notifier, 'run_all_checks', lambda: calls.append(True) or {
        'attendance_alerts': 0, 'fee_reminders': 0, 'enquiry_followups': 0,
    })

    assert admin_client.get('/api/notify/all').status_code == 405
    response = admin_client.post('/api/notify/all')

    assert response.status_code == 302
    assert calls == [True]


def test_manual_sms_and_whatsapp_actions_use_post_routes(admin_client, app, monkeypatch):
    sms_calls = []
    wa_calls = []
    monkeypatch.setattr(app.sms_service, 'batch_fee_reminders', lambda: sms_calls.append(True) or {'sent': 0, 'failed': 0})
    monkeypatch.setattr(app.messenger, 'batch_fee_reminders', lambda: wa_calls.append(True) or {'sent': 0, 'failed': 0})

    assert admin_client.get('/api/sms/fee-reminders').status_code == 405
    assert admin_client.get('/api/whatsapp/fee-reminders').status_code == 405
    assert admin_client.post('/api/sms/fee-reminders').status_code == 302
    assert admin_client.post('/api/whatsapp/fee-reminders').status_code == 302
    assert sms_calls == [True]
    assert wa_calls == [True]


def test_google_sync_settings_save_to_one_canonical_connection(admin_client, app):
    sheet_id = 'B' * 30
    response = admin_client.post('/api/google-sync/save-sheet', json={
        'sheet_id': sheet_id,
        'form_url': 'https://docs.google.com/forms/d/example',
        'worksheet': 'Responses',
        'sync_limit': 500,
    })

    assert response.status_code == 200
    with app.app_context():
        connection = GoogleSyncConnection.query.filter_by(active=True).one()
        assert connection.sheet_id == sheet_id
        assert connection.worksheet == 'Responses'
        assert connection.sync_limit == 500
        assert SystemSetting.query.filter_by(key='enquiry_sheet_id').first() is None
        assert SystemSetting.query.filter_by(key='enquiry_worksheet').first() is None


def test_google_sync_promotes_legacy_settings_once(admin_client, app):
    with app.app_context():
        db.session.add_all([
            SystemSetting(key='enquiry_sheet_id', value='C' * 30),
            SystemSetting(key='enquiry_worksheet', value='Old Responses'),
            SystemSetting(key='enquiry_form_url', value='https://forms.gle/example'),
            SystemSetting(key='enquiry_sync_limit', value='750'),
        ])
        db.session.commit()

    response = admin_client.get('/google-sync')

    assert response.status_code == 200
    with app.app_context():
        connection = GoogleSyncConnection.query.filter_by(active=True).one()
        assert connection.sheet_id == 'C' * 30
        assert connection.worksheet == 'Old Responses'
        assert connection.form_url == 'https://forms.gle/example'
        assert connection.sync_limit == 750
