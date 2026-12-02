from app.extensions import db
from app.models import AuditLog, Task, Tutor, User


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


def test_admin_can_delete_user_with_assigned_task(admin_client, app):
    with app.app_context():
        user = User.query.filter_by(username='staff').one()
        tutor = Tutor.query.filter_by(email='staff@guha.test').one()
        task = Task(tutor_id=tutor.id, title='Historical task', assigned_by=user.id)
        db.session.add(task)
        db.session.commit()
        user_id = user.id
        task_id = task.id

    response = admin_client.post('/admin', data={
        'action': 'delete_user',
        'user_id': user_id,
    })

    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(User, user_id) is None
        assert db.session.get(Task, task_id).assigned_by == User.query.filter_by(username='admin').one().id
