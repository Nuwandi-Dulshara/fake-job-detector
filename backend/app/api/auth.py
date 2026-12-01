from fastapi import APIRouter, Depends, Request, Response, status

from backend.app.dependencies import auth_for_request, clear_auth_cookies, current_user, require_csrf, set_auth_cookies, set_csrf_cookie
from backend.app.schemas import LoginRequest, RegisterRequest, UserResponse

router = APIRouter(prefix='/auth')

@router.get('/csrf', status_code=status.HTTP_204_NO_CONTENT)
def csrf(response: Response):
    set_csrf_cookie(response)


@router.post('/register', response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, _csrf=Depends(require_csrf)):
    try:
        user_id = auth_for_request().register(str(payload.email), payload.password)
    except ValueError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=409 if 'already' in str(exc).lower() or 'email' in str(exc).lower() else 422, detail=str(exc)) from exc
    from backend.detector.storage import connect
    with connect(auth_for_request().path) as db:
        row = db.execute('SELECT id,email,is_admin,created_at FROM users WHERE id=?', (user_id,)).fetchone()
    return dict(row)


@router.post('/login')
def login(payload: LoginRequest, response: Response, _csrf=Depends(require_csrf)):
    try:
        token = auth_for_request().login(str(payload.email), payload.password)
    except ValueError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=429 if 'Too many' in str(exc) else 401, detail=str(exc)) from exc
    set_auth_cookies(response, token)
    return {'message': 'Logged in.'}


@router.get('/me', response_model=UserResponse)
def me(user=Depends(current_user)):
    return user


@router.post('/logout', status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, user=Depends(current_user), _csrf=Depends(require_csrf)):
    auth_for_request().logout(request.state.session)
    clear_auth_cookies(response)
