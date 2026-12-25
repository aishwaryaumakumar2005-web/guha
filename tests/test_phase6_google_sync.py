import json
import sys
from types import SimpleNamespace

from app.extensions import db
from app.models import Enquiry, Student, SystemSetting, GoogleSyncRow


class _Worksheet:
    def __init__(self, rows):
        self.rows = rows

    def get_all_records(self):
        return list(self.rows)


class _Book:
    def __init__(self, rows):
        self.sheet1 = _Worksheet(rows)

    def worksheet(self, name):
        return self.sheet1


def _configure_sheet(app, rows):
    with app.app_context():
        db.session.add_all([
            SystemSetting(key='sa_key', value=json.dumps({
                'type': 'service_account', 'client_email': 'sync@guha.test',
                'private_key': 'fake', 'token_uri': 'https://example.test/token',
            })),
            SystemSetting(key='enquiry_sheet_id', value='A' * 30),
        ])
        db.session.commit()
    fake_gspread = SimpleNamespace(
        service_account_from_dict=lambda *args, **kwargs: SimpleNamespace(
            open_by_key=lambda sheet_id: _Book(rows)
        )
    )
    return fake_gspread


def _sync(client):
    return client.post('/api/google-sync/sync', json={
        'mapping': {'name': 'Name', 'email': 'Email', 'phone': 'Phone', 'notes': 'Notes'}
    })


def test_changed_sheet_response_updates_same_enquiry(admin_client, app, monkeypatch):
    rows = [{
        'Timestamp': '2025-01-01 10:00:00', 'Name': 'First Name',
        'Email': 'sheet@guha.test', 'Phone': '9000000801', 'Notes': 'original',
    }]
    fake = _configure_sheet(app, rows)
    monkeypatch.setitem(sys.modules, 'gspread', fake)

    first = _sync(admin_client)
    assert first.status_code == 200
    with app.app_context():
        original = Enquiry.query.filter_by(email='sheet@guha.test').one()
        enquiry_id = original.id
        ledger = GoogleSyncRow.query.one()
        assert ledger.enquiry_id == enquiry_id

    rows[0]['Name'] = 'Updated Name'
    rows[0]['Notes'] = 'updated response'
    second = _sync(admin_client)

    assert second.status_code == 200
    assert second.get_json()['imported'] == 1
    with app.app_context():
        assert Enquiry.query.filter_by(email='sheet@guha.test').count() == 1
        updated = Enquiry.query.get(enquiry_id)
        assert updated.student_name == 'Updated Name'
        assert updated.notes == '[Google Form] original\n[Google Form update] updated response'
        assert GoogleSyncRow.query.one().enquiry_id == enquiry_id


def test_changed_sheet_response_does_not_rewrite_converted_lead(admin_client, app, monkeypatch):
    rows = [{
        'Timestamp': '2025-01-02 10:00:00', 'Name': 'Converted Lead',
        'Email': 'converted-sheet@guha.test', 'Phone': '9000000802', 'Notes': 'before conversion',
    }]
    fake = _configure_sheet(app, rows)
    monkeypatch.setitem(sys.modules, 'gspread', fake)
    assert _sync(admin_client).status_code == 200

    with app.app_context():
        lead = Enquiry.query.filter_by(email='converted-sheet@guha.test').one()
        student = Student.query.filter_by(email='student@guha.test').one()
        lead.status = 'Converted'
        lead.converted_student_id = student.id
        lead_id = lead.id
        student_id = student.id
        db.session.commit()

    rows[0]['Name'] = 'Sheet Changed Name'
    rows[0]['Notes'] = 'later response'
    response = _sync(admin_client)

    assert response.status_code == 200
    assert response.get_json()['skipped'] == 1
    with app.app_context():
        lead = Enquiry.query.get(lead_id)
        assert lead.status == 'Converted'
        assert lead.student_name == 'Converted Lead'
        assert lead.converted_student_id == student_id
