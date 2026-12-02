import secrets
from pathlib import Path

from fastapi import Cookie, Depends, Header, HTTPException, Request, status

from backend.detector.auth import Auth
from backend.detector.config import CHROMA_PATH, COLLECTION, DATA_DIR, EMBED_MODEL, LLM_MODEL, OLLAMA_HOST
from backend.detector.rag import chroma_client, ollama_client

SESSION_COOKIE = 'session'
CSRF_COOKIE = 'csrf_token'


def auth_for_request() -> Auth:
    return Auth(Path(DATA_DIR) / 'app.sqlite3')


def current_user(request: Request, session: str | None = Cookie(default=None, alias=SESSION_COOKIE)):
    user = auth_for_request().resolve(session)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Authentication required.')
    request.state.user = user
    request.state.session = session
    user['_session_token'] = session
    return user


def admin_user(request: Request, user=Depends(current_user)):
    if not user['is_admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Administrator access is required.')
    return user


def require_csrf(request: Request, csrf_header: str | None = Header(default=None, alias='X-CSRF-Token'), csrf_cookie: str | None = Cookie(default=None, alias=CSRF_COOKIE)):
    if not csrf_header or not csrf_cookie or not secrets.compare_digest(csrf_header, csrf_cookie):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='CSRF validation failed.')


def set_auth_cookies(response, token: str):
    csrf = secrets.token_urlsafe(32)
    secure = str(__import__('os').environ.get('COOKIE_SECURE', 'false')).lower() == 'true'
    response.set_cookie(SESSION_COOKIE, token, httponly=True, secure=secure, samesite='lax', max_age=8 * 60 * 60)
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, secure=secure, samesite='lax', max_age=8 * 60 * 60)

def set_csrf_cookie(response):
    csrf = secrets.token_urlsafe(32)
    secure = str(__import__('os').environ.get('COOKIE_SECURE', 'false')).lower() == 'true'
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, secure=secure, samesite='lax', max_age=8 * 60 * 60)


def clear_auth_cookies(response):
    response.delete_cookie(SESSION_COOKIE)
    response.delete_cookie(CSRF_COOKIE)


def index_status():
    expected = None
    count = 0
    ready = False
    try:
        collection = chroma_client(CHROMA_PATH).get_collection(COLLECTION, embedding_function=None)
        metadata = collection.metadata or {}
        count = collection.count()
        expected = metadata.get('expected_count')
        ready = bool(metadata.get('complete') and metadata.get('embedding_model') == EMBED_MODEL and count == expected)
    except Exception:
        pass
    return ready, count, expected


def service_status():
    ready, count, expected = index_status()
    diagnostics = []
    if not ready:
        diagnostics.append('The vector index is incomplete or incompatible; run python -m backend.build_db to resume indexing.')
    ollama_ready = False
    installed_models = []
    try:
        payload = ollama_client().list()
        installed_models = [item.get('name') or item.get('model') for item in payload.get('models', [])]
        ollama_ready = True
    except Exception:
        diagnostics.append(f'Ollama is unreachable at {OLLAMA_HOST}. Start Ollama before analyzing jobs.')
    if ollama_ready:
        names = set(installed_models)
        if not any(name == EMBED_MODEL or str(name).startswith(EMBED_MODEL + ':') for name in names):
            diagnostics.append(f'Embedding model {EMBED_MODEL} is not installed.')
        if not any(name == LLM_MODEL or str(name).startswith(LLM_MODEL + ':') for name in names):
            diagnostics.append(f'LLM model {LLM_MODEL} is not installed.')
    return {'ready': ready and ollama_ready and not diagnostics,
            'index_ready': ready, 'indexed_records': count, 'expected_records': expected,
            'ollama_reachable': ollama_ready, 'configured_embedding_model': EMBED_MODEL,
            'configured_llm_model': LLM_MODEL, 'diagnostics': diagnostics,
            'installed_models': installed_models}
