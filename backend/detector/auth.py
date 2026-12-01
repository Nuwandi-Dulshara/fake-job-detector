"""Password and opaque, server-validated session authentication."""
import hashlib
import secrets
import sqlite3
import time

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from email_validator import validate_email, EmailNotValidError

from backend.detector.config import DB_PATH
from backend.detector.storage import connect, initialize

HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
DUMMY_HASH = HASHER.hash(secrets.token_urlsafe(32))
SESSION_SECONDS = 8 * 60 * 60
THROTTLE_SECONDS = 15 * 60

def normalize_email(email):
    try:
        return validate_email(email.strip(), check_deliverability=False).normalized.casefold()
    except (EmailNotValidError, AttributeError):
        raise ValueError('Enter a valid email address.') from None

def validate_password(password):
    if not isinstance(password, str) or not 12 <= len(password) <= 128 or not password.strip():
        raise ValueError('Use a password of 12–128 characters. A unique passphrase works well.')

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()

class Auth:
    def __init__(self, path=DB_PATH):
        self.path = path
        initialize(path)

    def register(self, email, password):
        email = normalize_email(email)
        validate_password(password)
        encoded = HASHER.hash(password)
        try:
            with connect(self.path) as db:
                cursor = db.execute('INSERT INTO users(email,password_hash) VALUES (?,?)', (email, encoded))
                return cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError('Unable to register this email. If you already have an account, log in.') from None

    def login(self, email, password):
        email = normalize_email(email)
        if not isinstance(password, str):
            raise ValueError('Email or password is incorrect.')
        now = time.time()
        error = None
        token = None
        with connect(self.path) as db:
            # Serialize attempts so concurrent requests cannot bypass the throttle.
            db.execute('BEGIN IMMEDIATE')
            attempt = db.execute('SELECT * FROM login_attempts WHERE email=?', (email,)).fetchone()
            if attempt and now - attempt['window_start'] < THROTTLE_SECONDS and attempt['failures'] >= 5:
                raise ValueError('Too many login attempts. Try again in 15 minutes.')
            user = db.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
            try:
                valid = HASHER.verify(user['password_hash'] if user else DUMMY_HASH, password[:129])
            except (VerificationError, InvalidHashError, TypeError):
                valid = False
            if not user or not valid or len(password) > 128:
                count = attempt['failures'] + 1 if attempt and now - attempt['window_start'] < THROTTLE_SECONDS else 1
                start = attempt['window_start'] if count > 1 else now
                db.execute('INSERT OR REPLACE INTO login_attempts VALUES (?,?,?)', (email, count, start))
                error = 'Email or password is incorrect.'
            else:
                if HASHER.check_needs_rehash(user['password_hash']):
                    db.execute('UPDATE users SET password_hash=? WHERE id=?', (HASHER.hash(password), user['id']))
                db.execute('DELETE FROM login_attempts WHERE email=?', (email,))
                db.execute('DELETE FROM sessions WHERE expires_at<=?', (now,))
                token = secrets.token_urlsafe(32)
                db.execute('INSERT INTO sessions VALUES (?,?,?)', (token_hash(token), user['id'], now + SESSION_SECONDS))
        if error:
            raise ValueError(error)
        return token

    def resolve(self, token):
        if not isinstance(token, str) or len(token) > 256:
            return None
        with connect(self.path) as db:
            row = db.execute('''SELECT u.id,u.email,u.is_admin,u.created_at FROM sessions s
                JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?''',
                (token_hash(token), time.time())).fetchone()
            return dict(row) if row else None

    def require(self, token, admin=False):
        user = self.resolve(token)
        if not user:
            raise PermissionError('Your session has expired. Please log in again.')
        if admin and not user['is_admin']:
            raise PermissionError('Administrator access is required.')
        return user

    def logout(self, token):
        if isinstance(token, str):
            with connect(self.path) as db:
                db.execute('DELETE FROM sessions WHERE token_hash=?', (token_hash(token),))
