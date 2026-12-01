from fastapi import APIRouter, Depends, Query

from backend.app.dependencies import admin_user, auth_for_request
from backend.detector.admin import overview

router = APIRouter(prefix='/admin')


@router.get('/dashboard')
def dashboard(user=Depends(admin_user), limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    return overview(auth_for_request(), user.get('_session_token'), limit, offset, include_details=True)
