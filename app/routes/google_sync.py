import json
import json
import uuid
import hashlib
import re
import secrets
from collections import Counter
from datetime import datetime
from flask import Blueprint, render_template, request, jsonify, flash, session, current_app
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Enquiry, Course, SystemSetting, GoogleSyncRow, GoogleSyncConnection, AuditLog
from app.helpers import admin_required

google_sync_bp = Blueprint('google_sync', __name__)

@google_sync_bp.before_request
def google_sync_security():
    if 'admin_csrf_token' not in session:
        session['admin_csrf_token'] = secrets.token_urlsafe(32)
    if request.method == 'POST' and not current_app.testing:
        token = request.headers.get('X-CSRFToken') or (request.form.get('admin_csrf_token') if request.form else '')
        if not token or not secrets.compare_digest(token, session['admin_csrf_token']):
            return jsonify({'error': 'Security token expired. Reload the page and try again.'}), 400

def _safe_error(exc):
    current_app.logger.exception('Google Sync error')
    return 'Google Sheets could not be reached. Check sharing, credentials, and API access.'

def _valid_sheet_id(value):
    return bool(re.fullmatch(r'[A-Za-z0-9_-]{20,120}', value or ''))

def _valid_form_url(value):
    return not value or bool(re.match(r'^https://(docs\.google\.com/forms/|forms\.gle/)', value))


def _legacy_setting(key, default=''):
    setting = SystemSetting.query.filter_by(key=key).first()
    return setting.value if setting and setting.value is not None else default


def _get_sync_connection():
    """Return the active sync config, promoting legacy settings on first use."""
    connection = GoogleSyncConnection.query.filter_by(active=True).order_by(
        GoogleSyncConnection.id.desc()
    ).first()
    if connection:
        return connection

    sheet_id = _legacy_setting('enquiry_sheet_id').strip()
    if not sheet_id:
        return None
    connection = GoogleSyncConnection.query.filter_by(sheet_id=sheet_id).first()
    if not connection:
        try:
            sync_limit = max(100, min(int(_legacy_setting('enquiry_sync_limit', '1000')), 10000))
        except (TypeError, ValueError):
            sync_limit = 1000
        connection = GoogleSyncConnection(
            name='Google Form Enquiries', sheet_id=sheet_id,
            worksheet=_legacy_setting('enquiry_worksheet')[:100],
            form_url=_legacy_setting('enquiry_form_url') or None,
            sync_limit=sync_limit, active=True,
        )
        db.session.add(connection)
    else:
        connection.active = True
    db.session.commit()
    return connection

def _audit(action, changes):
    db.session.add(AuditLog(user_id=current_user.id, username=current_user.username,
                            action=action, entity_type='GoogleSync', changes=json.dumps(changes, default=str)))

@google_sync_bp.route('/google-sync')
@login_required
@admin_required
def google_sync():
    sa_setting = SystemSetting.query.filter_by(key='sa_key').first()
    connection = _get_sync_connection()
    last_sync_setting = SystemSetting.query.filter_by(key='enquiry_last_sync').first()
    has_key = bool(sa_setting and sa_setting.value)
    sheet_id = connection.sheet_id if connection else ''
    form_url = connection.form_url or '' if connection else ''
    last_sync = (connection.last_sync_at.strftime('%d %b %Y %H:%M') if connection and connection.last_sync_at
                 else (last_sync_setting.value if last_sync_setting else ''))
    synced_enquiries = Enquiry.query.filter(Enquiry.notes.ilike('[Google Form]%')).order_by(Enquiry.id.desc()).limit(50).all()
    return render_template('google_sync.html', has_key=has_key, sheet_id=sheet_id, last_sync=last_sync,
        form_url=form_url, synced_enquiries=synced_enquiries, courses=Course.query.all(),
        admin_csrf_token=session['admin_csrf_token'])

@google_sync_bp.route('/api/google-sync/upload-key', methods=['POST'])
@login_required
@admin_required
def google_sync_upload_key():
    payload = request.get_json(silent=True) or {}
    key_json = payload.get('key_json', '').strip()
    if len(key_json) > 20000:
        return jsonify({'error': 'Credential file is too large.'}), 413
    if not key_json:
        return jsonify({'error': 'No key provided'}), 400
    try:
        key_data = json.loads(key_json)
    except json.decoder.JSONDecodeError:
        return jsonify({'error': 'Invalid JSON'}), 400
    required = ('type', 'client_email', 'private_key', 'token_uri')
    if key_data.get('type') != 'service_account' or any(not key_data.get(k) for k in required[1:]):
        return jsonify({'error': 'This is not a complete Google service-account key.'}), 400
    setting = SystemSetting.query.filter_by(key='sa_key').first()
    if setting:
        setting.value = key_json
    else:
        db.session.add(SystemSetting(key='sa_key', value=key_json))
    db.session.commit()
    _audit('UPDATE', {'credential_uploaded': True, 'service_account_email': key_data.get('client_email')})
    db.session.commit()
    return jsonify({'status': 'ok'}), 200

@google_sync_bp.route('/api/google-sync/save-sheet', methods=['POST'])
@login_required
@admin_required
def google_sync_save_sheet():
    payload = request.get_json(silent=True) or {}
    sheet_id = payload.get('sheet_id', '').strip()
    form_url = payload.get('form_url', '').strip()
    worksheet = (payload.get('worksheet') or '').strip()[:100]
    try:
        sync_limit = max(100, min(int(payload.get('sync_limit', 1000)), 10000))
    except (TypeError, ValueError):
        return jsonify({'error': 'Sync limit must be a number between 100 and 10,000.'}), 400
    if not _valid_sheet_id(sheet_id):
        return jsonify({'error': 'Enter a valid Google Sheet ID.'}), 400
    if not _valid_form_url(form_url):
        return jsonify({'error': 'Form URL must be a Google Forms HTTPS URL.'}), 400
    GoogleSyncConnection.query.filter_by(active=True).update({'active': False}, synchronize_session=False)
    connection = GoogleSyncConnection.query.filter_by(sheet_id=sheet_id).first()
    if not connection:
        connection = GoogleSyncConnection(name='Google Form Enquiries', sheet_id=sheet_id, active=True)
        db.session.add(connection)
    connection.active = True
    connection.worksheet = worksheet
    connection.form_url = form_url
    connection.sync_limit = sync_limit
    db.session.commit()
    _audit('UPDATE', {'sheet_id_changed': True, 'form_url_configured': bool(form_url)})
    db.session.commit()
    return jsonify({'status': 'ok'}), 200

@google_sync_bp.route('/api/google-sync/status')
@login_required
@admin_required
def google_sync_status():
    try:
        import gspread
    except ImportError:
        return jsonify({'connected': False, 'error': 'Google Sheets integration is not installed.'}), 503
    sa_setting = SystemSetting.query.filter_by(key='sa_key').first()
    connection = _get_sync_connection()
    if not (sa_setting and sa_setting.value):
        return jsonify({'connected': False, 'error': 'Service account key not found. Complete Step 1 first.'})
    if not connection:
        return jsonify({'connected': False, 'error': 'Sheet ID not found. Complete Step 2 first.'})
    try:
        key_dict = json.loads(sa_setting.value)
        if 'client_email' not in key_dict:
            return jsonify({'connected': False, 'error': 'Invalid service account JSON - missing client_email field.'})
        gc = gspread.service_account_from_dict(key_dict, scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
        book = gc.open_by_key(connection.sheet_id)
        sheet = book.worksheet(connection.worksheet) if connection.worksheet else book.sheet1
        headers = sheet.row_values(1)
        return jsonify({'connected': True, 'headers': headers, 'row_count': len(sheet.get_all_values())})
    except Exception as e:
        return jsonify({'connected': False, 'error': _safe_error(e)})

@google_sync_bp.route('/api/google-sync/preview', methods=['POST'])
@login_required
@admin_required
def google_sync_preview():
    """Fetch a bounded preview without writing enquiries."""
    payload = request.get_json(silent=True) or {}
    mapping = payload.get('mapping') or {}
    connection = _get_sync_connection()
    sa_setting = SystemSetting.query.filter_by(key='sa_key').first()
    if not (sa_setting and sa_setting.value and connection):
        return jsonify({'error': 'Configure credentials and a Sheet ID first.'}), 400
    try:
        import gspread
        gc = gspread.service_account_from_dict(json.loads(sa_setting.value), scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
        book = gc.open_by_key(connection.sheet_id)
        ws = book.worksheet(connection.worksheet) if connection.worksheet else book.sheet1
        rows = ws.get_all_records()
    except Exception as e:
        return jsonify({'error': _safe_error(e)}), 400
    rows = rows[:100]
    preview = []
    for number, row in enumerate(rows, start=2):
        name = str(row.get(mapping.get('name', 'Student Name')) or '').strip()
        email = str(row.get(mapping.get('email', 'Email')) or '').strip()
        preview.append({'row': number, 'name': name, 'email': email,
                        'valid': bool(name) and (not email or bool(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email)))})
    return jsonify({'total': len(rows), 'preview': preview})

@google_sync_bp.route('/api/google-sync/sync', methods=['POST'])
@login_required
@admin_required
def google_sync_sync():
    payload = request.get_json(silent=True) or {}
    mapping = payload.get('mapping', {})
    if not isinstance(mapping, dict) or not mapping.get('name'):
        return jsonify({'error': 'Map the required Name column before syncing.'}), 400
    sa_setting = SystemSetting.query.filter_by(key='sa_key').first()
    connection = _get_sync_connection()
    if not (sa_setting and sa_setting.value and connection):
        return jsonify({'error': 'Service account key or Sheet ID not configured'}), 400
    try:
        import gspread
        gc = gspread.service_account_from_dict(json.loads(sa_setting.value), scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
        limit = max(100, min(int(connection.sync_limit or 1000), 10000))
        book = gc.open_by_key(connection.sheet_id)
        ws = book.worksheet(connection.worksheet) if connection.worksheet else book.sheet1
        rows = ws.get_all_records()[:limit]
    except Exception as e:
        return jsonify({'error': _safe_error(e)}), 400
    if len(rows) > 10000:
        return jsonify({'error': 'This sheet exceeds the 10,000-row safety limit. Use incremental sync first.'}), 413
    imported = 0
    skipped = 0
    invalid = []
    batch_id = uuid.uuid4().hex
    if connection:
        connection.last_sync_status = 'running'
        connection.last_sync_error = None
        db.session.commit()
    all_courses = {c.name.lower(): c for c in Course.query.all()}
    for row_number, r in enumerate(rows, start=2):
        source_key = str(r.get('Timestamp') or r.get('Response ID') or row_number).strip()
        row_hash = hashlib.sha256(json.dumps(r, sort_keys=True, default=str).encode()).hexdigest()
        existing_row = GoogleSyncRow.query.filter_by(sheet_id=connection.sheet_id, source_key=source_key).first()
        if existing_row and existing_row.source_hash == row_hash:
            existing_row.last_seen_at = datetime.utcnow()
            skipped += 1
            continue
        name = r.get(mapping.get('name', 'Student Name')) or r.get(mapping.get('name', '')) or ''
        email = r.get(mapping.get('email', 'Email')) or ''
        phone = str(r.get(mapping.get('phone', 'Phone')) or '')
        course_str = r.get(mapping.get('course', 'Course')) or ''
        source = r.get(mapping.get('source', 'Source')) or 'Google Form'
        notes = r.get(mapping.get('notes', 'Notes')) or ''
        if not name or len(str(name).strip()) > 100:
            invalid.append({'row': row_number, 'error': 'Name is missing or too long'})
            skipped += 1
            continue
        if email and (not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', str(email).strip()) or len(str(email).strip()) > 100):
            invalid.append({'row': row_number, 'error': 'Invalid email'})
            skipped += 1
            continue
        existing_enquiry = Enquiry.query.get(existing_row.enquiry_id) if existing_row and existing_row.enquiry_id else None
        if existing_enquiry and existing_enquiry.status in ('Converted', 'Archived'):
            # Preserve terminal lead history and converted-student links.
            existing_row.source_hash = row_hash
            existing_row.last_seen_at = datetime.utcnow()
            existing_row.batch_id = batch_id
            existing_row.status = 'protected'
            skipped += 1
            continue
        course = all_courses.get(course_str.strip().lower())
        if not course and course_str.strip():
            course = Course(name=course_str.strip(), code=f'AUTO-{uuid.uuid4().hex[:6].upper()}', description='Auto-created from Google Form', duration_weeks=0, duration_unit='weeks', fees=0)
            db.session.add(course)
            all_courses[course.name.lower()] = course
        if existing_enquiry:
            enq = existing_enquiry
            enq.student_name = str(name).strip()
            enq.email = str(email).strip() or None
            enq.phone = phone.strip()
            enq.course_id = course.id if course else None
            enq.source = str(source).strip()[:50] or 'Google Form'
            imported_note = str(notes).strip()
            prior_notes = (enq.notes or '').strip()
            if imported_note and imported_note not in prior_notes:
                update_note = f'[Google Form update] {imported_note}'
                enq.notes = f'{prior_notes}\n{update_note}'.strip() if prior_notes else update_note
        else:
            enq = Enquiry(student_name=str(name).strip(), email=str(email).strip() or None, phone=phone.strip(),
                course_id=course.id if course else None, source=str(source).strip()[:50] or 'Google Form', status='New',
                notes=f'[Google Form] {str(notes).strip()}'.strip())
            db.session.add(enq)
        db.session.flush()
        if existing_row:
            existing_row.source_hash = row_hash
            existing_row.enquiry_id = enq.id
            existing_row.batch_id = batch_id
            existing_row.status = 'imported'
            existing_row.last_seen_at = datetime.utcnow()
        else:
            db.session.add(GoogleSyncRow(sheet_id=connection.sheet_id, source_key=source_key,
                                         source_hash=row_hash, enquiry_id=enq.id, batch_id=batch_id))
        imported += 1
    db.session.commit()
    _audit('SYNC', {'batch_id': batch_id, 'imported': imported, 'skipped': skipped, 'invalid': len(invalid)})
    if connection:
        connection.last_sync_at = datetime.utcnow()
        connection.last_sync_status = 'completed'
    db.session.commit()
    return jsonify({'status': 'ok', 'batch_id': batch_id, 'imported': imported,
                    'skipped': skipped, 'invalid': invalid}), 200
