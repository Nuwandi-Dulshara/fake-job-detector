from fastapi import APIRouter, Depends

from backend.app.dependencies import auth_for_request, current_user
from backend.app.api.analyses import list_analyses
from backend.detector.analysis import AnalysisService

router = APIRouter()


@router.get('/dashboard')
def dashboard(user=Depends(current_user)):
    service = AnalysisService(auth_for_request())
    stats = service.stats(user.get('_session_token'))
    recent = list_analyses(user, limit=5, offset=0)['items']
    return {'total_checks': stats['total'], 'high_risk_checks': stats['high'], 'low_risk_checks': stats['low'],
            'insufficient_evidence_checks': stats['insufficient'], 'recent': recent}
