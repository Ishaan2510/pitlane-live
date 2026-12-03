from unittest.mock import patch

from app.config import Config


def _client():
    Config.SQLALCHEMY_DATABASE_URI = 'sqlite://'
    from app import create_app
    return create_app().test_client()


def test_health_get_and_head_without_touching_the_database():
    c = _client()
    with patch('app.models.db.session.execute') as execute:
        r = c.get('/health')
        h = c.head('/health')
    assert r.status_code == 200 and r.json == {'status': 'ok'}
    assert h.status_code == 200 and h.data == b''
    assert c.head('/api/health').status_code == 200
    execute.assert_not_called()


def test_health_is_not_rate_limited():
    c = _client()
    codes = {c.get('/health', headers={'X-Forwarded-For': '9.9.9.9'}).status_code for _ in range(200)}
    assert codes == {200}


def test_health_db_ok():
    r = _client().get('/health/db')
    assert r.status_code == 200 and r.json['database'] == 'ok'


def test_health_db_503_when_the_database_is_down():
    c = _client()
    with patch('app.models.db.session.execute', side_effect=RuntimeError('connection refused')):
        r = c.get('/health/db')
    assert r.status_code == 503 and r.json['database'] == 'unreachable'
