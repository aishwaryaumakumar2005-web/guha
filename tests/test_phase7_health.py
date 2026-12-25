import app.routes.health as health_routes


def test_liveness_probe_does_not_require_database(client, monkeypatch):
    def fail_if_called():
        raise AssertionError('liveness must not query the database')

    monkeypatch.setattr(health_routes, '_database_ready', fail_if_called)

    response = client.get('/health/live')

    assert response.status_code == 200
    assert response.get_json() == {'status': 'alive'}
    assert response.headers['Cache-Control'] == 'no-store'


def test_readiness_probe_reports_database_ready(client):
    response = client.get('/health/ready')

    assert response.status_code == 200
    assert response.get_json() == {'status': 'ready', 'checks': {'database': 'ok'}}
    assert response.headers['Cache-Control'] == 'no-store'


def test_readiness_probe_fails_without_exposing_database_error(client, monkeypatch):
    monkeypatch.setattr(health_routes, '_database_ready', lambda: False)

    response = client.get('/health/ready')

    assert response.status_code == 503
    assert response.get_json() == {
        'status': 'not_ready', 'checks': {'database': 'unavailable'},
    }
