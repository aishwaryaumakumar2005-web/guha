import os
import hmac
from datetime import datetime
from flask import Blueprint, request, jsonify, flash, redirect, url_for, current_app
from flask_login import login_required, current_user
from app.helpers import admin_required, protect_admin_post
from app.extensions import db
from app.models import Notification
from app.services.audit_service import record_audit_event

notifications_bp = Blueprint('notifications', __name__)


@notifications_bp.before_request
def protect_notification_posts():
    protect_admin_post()

_INSECURE_CRON_SECRETS = {
    '', 'change-me-in-production', 'your-cron-secret-here',
    'your-cron-secret-here-change-this',
    'your-cron-secret-here-change-this-to-something-random',
}


def _cron_authorized():
    configured = (os.environ.get('CRON_SECRET') or '').strip()
    if configured.lower() in _INSECURE_CRON_SECRETS:
        current_app.logger.error('Scheduled notification endpoint is disabled: CRON_SECRET is missing or a placeholder.')
        return False, True

    supplied = request.headers.get('X-Cron-Secret', '').strip()
    authorization = request.headers.get('Authorization', '')
    if not supplied and authorization.lower().startswith('bearer '):
        supplied = authorization[7:].strip()
    # Keep the existing query parameter working while deployments migrate to a
    # request header, which avoids exposing the secret in routine URL logs.
    if not supplied:
        supplied = (request.args.get('key') or '').strip()
    return bool(supplied) and hmac.compare_digest(supplied, configured), False


def _run_cron_job(channel, runner):
    allowed, unavailable = _cron_authorized()
    if unavailable:
        return jsonify({'error': 'Scheduled notifications are disabled until a strong CRON_SECRET is configured.'}), 503
    if not allowed:
        return jsonify({'error': 'Invalid or missing secret key'}), 403
    results = runner()
    record_audit_event('NOTIFY', 'NotificationRun', changes={'channel': channel, 'results': results})
    return jsonify({'status': 'ok', 'results': results, 'completed_at': datetime.utcnow().isoformat()})

@notifications_bp.route('/api/notify/attendance', methods=['POST'])
@login_required
@admin_required
def notify_attendance():
    count = current_app.notifier.check_low_attendance()
    flash(f'Low attendance check complete. {count} alert(s) sent.', 'success')
    return redirect(url_for('admin.admin_console'))

@notifications_bp.route('/api/notify/fees', methods=['POST'])
@login_required
@admin_required
def notify_fees():
    count = current_app.notifier.check_fee_due()
    flash(f'Fee due check complete. {count} reminder(s) sent.', 'success')
    return redirect(url_for('admin.admin_console'))

@notifications_bp.route('/api/notify/enquiries', methods=['POST'])
@login_required
@admin_required
def notify_enquiries():
    count = current_app.notifier.check_enquiry_followups()
    flash(f'Enquiry follow-up check complete. {count} follow-up(s) sent.', 'success')
    return redirect(url_for('admin.admin_console'))

@notifications_bp.route('/api/notify/all', methods=['POST'])
@login_required
@admin_required
def notify_all():
    results = current_app.notifier.run_all_checks()
    record_audit_event('NOTIFY', 'NotificationRun', changes={'channel': 'email', 'results': results})
    flash(f"All checks complete. {sum(results.values())} notification(s) sent.", 'success')
    return redirect(url_for('admin.admin_console'))

@notifications_bp.route('/api/cron/notify')
def cron_notify():
    return _run_cron_job('email', current_app.notifier.run_all_checks)

@notifications_bp.route('/api/cron/whatsapp')
def cron_whatsapp():
    return _run_cron_job('whatsapp', current_app.messenger.run_all_batches)

@notifications_bp.route('/notifications/<int:id>/read', methods=['POST'])
@login_required
def mark_read(id):
    notification = Notification.query.filter_by(id=id, user_id=current_user.id).first_or_404()
    notification.read_at = notification.read_at or datetime.utcnow()
    db.session.commit()
    return redirect(url_for('tasks.list_tasks'))

@notifications_bp.route('/notifications/read-all', methods=['POST'])
@login_required
def mark_all_read():
    Notification.query.filter_by(user_id=current_user.id, read_at=None).update(
        {'read_at': datetime.utcnow()}, synchronize_session=False)
    db.session.commit()
    return redirect(request.referrer or url_for('dashboard.dashboard'))
