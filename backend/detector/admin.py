"""Admin creation is available only to a trusted local operator, never the UI."""
import sqlite3
from backend.detector.auth import HASHER, normalize_email, validate_password
from backend.detector.storage import connect

def provision_admin(auth, email, password):
    email = normalize_email(email)
    validate_password(password)
    password_hash = HASHER.hash(password)
    try:
        with connect(auth.path) as db:
            db.execute('INSERT INTO users(email,password_hash,is_admin) VALUES (?,?,1)', (email,password_hash))
    except sqlite3.IntegrityError:
        raise ValueError('An account with this email already exists. Use a separate admin email.') from None

def overview(auth, token, limit=20, offset=0, include_details=False):
    auth.require(token, admin=True)
    with connect(auth.path) as db:
        users = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        stats = db.execute('''SELECT COUNT(*) total,
            COALESCE(SUM(result='High risk'),0) high,
            COALESCE(SUM(result='Low risk'),0) low,
            COALESCE(SUM(result='Insufficient evidence'),0) insufficient FROM analyses''').fetchone()
        user_total = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        activity_total = db.execute('SELECT COUNT(*) FROM analyses').fetchone()[0]
        users_page = [dict(r) for r in db.execute('SELECT id,email,is_admin,created_at FROM users ORDER BY id DESC LIMIT ? OFFSET ?', (limit, offset))]
        activity_page = [dict(r) for r in db.execute('''SELECT a.id,u.email,a.result,a.score,a.created_at FROM analyses a JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT ? OFFSET ?''', (limit, offset))]
    result = {'total_users':users,'total_checks':stats['total'],'recent':activity_page}
    if include_details:
        result.update({'high_risk_checks':stats['high'],'low_risk_checks':stats['low'],'insufficient_evidence_checks':stats['insufficient'], 'users':users_page,'users_total':user_total,'activity':activity_page,'activity_total':activity_total})
    return result
