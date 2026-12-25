from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User, Student


def _operator_client(app):
    with app.app_context():
        db.session.add(User(
            username='legacy_operator',
            password_hash=generate_password_hash('operator123'),
            role='Operator',
            name='Legacy Operator',
            email='operator@guha.test',
        ))
        db.session.commit()
    client = app.test_client()
    response = client.post('/login', data={
        'username': 'legacy_operator', 'password': 'operator123',
    })
    assert response.status_code == 302
    return client


def test_operator_uses_business_admin_permission_policy(app):
    client = _operator_client(app)

    response = client.post('/students', data={
        'name': 'Operator-created Student',
        'phone': '9000000199',
        'status': 'Active',
    })

    assert response.status_code == 302
    with app.app_context():
        assert Student.query.filter_by(name='Operator-created Student').one()


def test_operator_remains_blocked_from_admin_console(app):
    client = _operator_client(app)

    response = client.get('/admin')

    assert response.status_code == 302
    assert '/admin' not in response.headers['Location']
