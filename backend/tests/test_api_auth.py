import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('JOB_DETECTOR_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('FRONTEND_ORIGIN', 'http://localhost:5173')
    from backend.app.main import create_app
    return TestClient(create_app())


def test_register_login_me_and_logout_use_cookie_session(client):
    assert client.get('/api/auth/csrf').status_code == 204
    csrf = client.cookies['csrf_token']
    response = client.post('/api/auth/register', json={
        'email': 'api@example.com',
        'password': 'a secure api password',
        'confirm_password': 'a secure api password',
    }, headers={'X-CSRF-Token': csrf})
    assert response.status_code == 201
    response = client.post('/api/auth/login', json={'email': 'api@example.com', 'password': 'a secure api password'}, headers={'X-CSRF-Token': csrf})
    assert response.status_code == 200
    assert 'session' in response.cookies
    assert 'csrf_token' in response.cookies
    assert client.get('/api/auth/me').json()['email'] == 'api@example.com'
    csrf = response.cookies['csrf_token']
    assert client.post('/api/auth/logout').status_code == 403
    assert client.post('/api/auth/logout', headers={'X-CSRF-Token': csrf}).status_code == 204
    assert client.get('/api/auth/me').status_code == 401


def test_duplicate_registration_is_conflict(client):
    client.get('/api/auth/csrf')
    csrf = client.cookies['csrf_token']
    payload = {'email': 'same@example.com', 'password': 'a secure api password', 'confirm_password': 'a secure api password'}
    headers = {'X-CSRF-Token': csrf}
    assert client.post('/api/auth/register', json=payload, headers=headers).status_code == 201
    assert client.post('/api/auth/register', json=payload, headers=headers).status_code == 409

def test_login_and_register_require_csrf(client):
    payload = {'email': 'csrf@example.com', 'password': 'a secure api password', 'confirm_password': 'a secure api password'}
    assert client.post('/api/auth/register', json=payload).status_code == 403
    client.get('/api/auth/csrf')
    assert client.post('/api/auth/register', json=payload).status_code == 403
