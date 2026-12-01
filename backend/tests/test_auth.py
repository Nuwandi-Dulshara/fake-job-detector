import sqlite3
import pytest

def service(tmp_path):
    from backend.detector.auth import Auth
    return Auth(tmp_path / 'app.sqlite3')

def test_register_login_logout_and_no_admin(tmp_path):
    auth = service(tmp_path)
    auth.register(' Person@Example.com ', 'a long safe password!')
    token = auth.login('person@example.com', 'a long safe password!')
    user = auth.resolve(token)
    assert user['email'] == 'person@example.com'
    assert not user['is_admin']
    with sqlite3.connect(auth.path) as db:
        hashed = db.execute('select password_hash from users').fetchone()[0]
        stored_token = db.execute('select token_hash from sessions').fetchone()[0]
    assert hashed.startswith('$argon2id$') and 'a long safe password!' not in hashed
    assert token != stored_token
    auth.logout(token)
    assert auth.resolve(token) is None

def test_salts_validation_and_duplicate(tmp_path):
    auth = service(tmp_path)
    for email in ['one@example.com', 'two@example.com']:
        auth.register(email, 'same long password')
    with sqlite3.connect(auth.path) as db:
        hashes = [r[0] for r in db.execute('select password_hash from users')]
    assert len(set(hashes)) == 2
    for email, password in [('bad', 'long enough password'), ('x@example.com', 'short'), ('ONE@example.com', 'another long password')]:
        with pytest.raises(ValueError): auth.register(email, password)
    with pytest.raises(ValueError): auth.login('one@example.com', 'incorrect password')
    assert auth.resolve('forged') is None

def test_session_expiry_and_throttling(tmp_path):
    auth = service(tmp_path)
    auth.register('one@example.com', 'same long password')
    token = auth.login('one@example.com', 'same long password')
    with sqlite3.connect(auth.path) as db:
        db.execute('update sessions set expires_at=0')
    assert auth.resolve(token) is None
    for _ in range(5):
        with pytest.raises(ValueError): auth.login('one@example.com', 'wrong')
    with pytest.raises(ValueError, match='Too many'): auth.login('one@example.com', 'same long password')

@pytest.mark.parametrize('password', [None, 123, [], b'long enough password'])
def test_login_rejects_non_text_password(tmp_path, password):
    auth = service(tmp_path)
    auth.register('one@example.com', 'same long password')
    with pytest.raises(ValueError):
        auth.login('one@example.com', password)
