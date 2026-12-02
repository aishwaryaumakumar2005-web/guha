from app.extensions import db
from app.models import AuditLog, User


def test_admin_can_delete_user_account(admin_client, app):
    with app.app_context():
        user = User(
            username='delete-me',
            password_hash='not-used',
            role='Staff',
            name='Delete Me',
            email='delete-me@guha.test',
        )
        db.session.add(user)
        db.session.commit()
        user_id = user.id

    response = admin_client.post('/admin', data={
        'action': 'delete_user',
        'user_id': user_id,
    })

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/admin#users')
    with app.app_context():
        assert db.session.get(User, user_id) is None
        audits = AuditLog.query.filter_by(
            action='DELETE', entity_type='User', entity_id=user_id
        ).all()
        assert audits
        assert any('delete-me' in (audit.changes or '') for audit in audits)
