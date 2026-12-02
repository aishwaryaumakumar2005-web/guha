import hashlib
from datetime import datetime, timedelta

from app.extensions import db
from app.models import PasswordResetToken, User
from werkzeug.security import check_password_hash


def _token_for(app, username='admin', raw='raw-reset-token', **kwargs):
    with app.app_context():
        user = User.query.filter_by(username=username).one()
        token = PasswordResetToken(
            user_id=user.id,
            token_hash=hashlib.sha256(raw.encode()).hexdigest(),
            expires_at=kwargs.pop('expires_at', datetime.utcnow() + timedelta(minutes=30)),
            **kwargs,
        )
        db.session.add(token)
        db.session.commit()
    return raw


def test_forgot_password_page_renders(client):
    response = client.get('/forgot-password')

    assert response.status_code == 200
    assert b'Verify Identity' in response.data


def test_unknown_identity_returns_generic_response_without_token(app, client):
    response = client.post('/forgot-password', data={
        'username': 'does-not-exist',
        'email': 'nobody@guha.test',
    })

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/forgot-password')
    with app.app_context():
        assert PasswordResetToken.query.count() == 0


def test_matching_identity_creates_token_and_sends_email(app, client, monkeypatch):
    sent = []

    def fake_send(to_email, subject, html_body):
        sent.append((to_email, subject, html_body))
        return True

    monkeypatch.setattr(app.notifier, '_send_email', fake_send)
    response = client.post('/forgot-password', data={
        'username': 'admin',
        'email': 'ADMIN@GUHA.TEST',
    })

    assert response.status_code == 302
    with app.app_context():
        token = PasswordResetToken.query.filter_by(user_id=1).one()
        assert token.used_at is None
        assert token.expires_at > datetime.utcnow()
    assert sent and sent[0][0] == 'admin@guha.test'
    assert 'Reset your Guha Academy password' in sent[0][1]


def test_email_failure_does_not_turn_request_into_500(app, client, monkeypatch):
    def fail_send(*args, **kwargs):
        raise RuntimeError('SMTP unavailable')

    monkeypatch.setattr(app.notifier, '_send_email', fail_send)
    response = client.post('/forgot-password', data={
        'username': 'admin',
        'email': 'admin@guha.test',
    })

    assert response.status_code == 302
    with app.app_context():
        assert PasswordResetToken.query.filter_by(user_id=1).count() == 1


def test_reset_link_renders_account_and_password_form(app, client):
    raw = _token_for(app)

    response = client.get(f'/forgot-password?token={raw}')

    assert response.status_code == 200
    assert b'Save Password' in response.data
    assert b'value="admin"' in response.data
    assert b'value="admin@guha.test"' in response.data


def test_valid_reset_link_changes_password_without_identity_fields(app, client):
    raw = _token_for(app)

    response = client.post('/forgot-password', data={
        'reset_token': raw,
        'new_password': 'Resetpass123',
        'confirm_password': 'Resetpass123',
    })

    assert response.status_code == 302
    with app.app_context():
        user = User.query.filter_by(username='admin').one()
        token = PasswordResetToken.query.filter_by(user_id=user.id).one()
        assert check_password_hash(user.password_hash, 'Resetpass123')
        assert token.used_at is not None


def test_reset_rejects_weak_or_mismatched_password_and_keeps_token_valid(app, client):
    raw = _token_for(app)

    response = client.post('/forgot-password', data={
        'reset_token': raw,
        'new_password': 'weak',
        'confirm_password': 'different',
    })

    assert response.status_code == 200
    assert b'Password must be at least 8 characters' in response.data
    with app.app_context():
        assert PasswordResetToken.query.filter_by(used_at=None).count() == 1


def test_invalid_expired_and_used_tokens_are_rejected(app, client):
    invalid = client.get('/forgot-password?token=not-a-real-token')
    assert invalid.status_code == 200

    expired = _token_for(app, raw='expired-token', expires_at=datetime.utcnow() - timedelta(minutes=1))
    expired_response = client.post('/forgot-password', data={
        'reset_token': expired,
        'new_password': 'Resetpass123',
        'confirm_password': 'Resetpass123',
    })
    assert expired_response.status_code == 200
    with app.app_context():
        assert not check_password_hash(User.query.filter_by(username='admin').one().password_hash, 'Resetpass123')
        PasswordResetToken.query.filter_by(token_hash=hashlib.sha256(expired.encode()).hexdigest()).update({
            'used_at': datetime.utcnow(),
        })
        db.session.commit()

    used_response = client.post('/forgot-password', data={
        'reset_token': expired,
        'new_password': 'Resetpass123',
        'confirm_password': 'Resetpass123',
    })
    assert used_response.status_code == 200


def test_new_request_invalidates_previous_tokens(app, client):
    old = _token_for(app, raw='old-token')
    client.post('/forgot-password', data={
        'username': 'admin',
        'email': 'admin@guha.test',
    })

    with app.app_context():
        old_token = PasswordResetToken.query.filter_by(
            token_hash=hashlib.sha256(old.encode()).hexdigest()
        ).one()
        assert old_token.used_at is not None
        assert PasswordResetToken.query.filter_by(user_id=1, used_at=None).count() == 1


def test_forgot_password_rejects_invalid_csrf(app, client):
    app.config['TESTING'] = False
    try:
        response = client.post('/forgot-password', data={
            'username': 'admin',
            'email': 'admin@guha.test',
            'auth_csrf_token': 'invalid',
        })
    finally:
        app.config['TESTING'] = True

    assert response.status_code == 400
