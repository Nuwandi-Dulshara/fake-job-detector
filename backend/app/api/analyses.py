import json

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from backend.app.dependencies import auth_for_request, current_user, require_csrf, index_status
from backend.app.schemas import AnalysisListResponse, AnalysisRequest, AnalysisResponse
from backend.detector.analysis import AnalysisService
from backend.detector.reports import download_report
from backend.detector.risk import DISCLAIMER
from backend.detector.rag import ServiceUnavailable
from backend.detector.storage import connect

router = APIRouter(prefix='/analyses')


def response_for(row):
    matches = json.loads(row['matches_json']) if isinstance(row.get('matches_json'), str) else row['matches']
    total = len(matches)
    fraudulent = sum(m['fraudulent'] for m in matches)
    return {'id': row['id'], 'score': row['score'], 'classification': row.get('result', row.get('classification')),
            'total': total, 'fraudulent': fraudulent, 'genuine': total - fraudulent, 'job_text': row['job_text'],
            'matches': matches, 'explanation': row['explanation'], 'explanation_status': row['explanation_status'],
            'language': row['language'], 'created_at': row['created_at'], 'disclaimer': DISCLAIMER}


@router.post('', response_model=AnalysisResponse, status_code=status.HTTP_201_CREATED)
def create(payload: AnalysisRequest, user=Depends(current_user), _csrf=Depends(require_csrf)):
    ready, _, _ = index_status()
    if not ready:
        raise HTTPException(status_code=503, detail='The job index is not ready. Run python -m backend.build_db before analyzing jobs.')
    try:
        service = AnalysisService(auth_for_request())
        analysis_id = service.analyze(request_user_token(user), payload.job_text, payload.language, payload.request_id)
        return response_for(service.get(request_user_token(user), analysis_id))
    except ServiceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def request_user_token(user):
    # Route dependencies retain the authenticated token in request state; this helper is replaced by route wrapper below.
    return user.get('_session_token')


@router.get('', response_model=AnalysisListResponse)
def list_analyses(user=Depends(current_user), limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), search: str | None = None, classification: str | None = None, date_from: str | None = None, date_to: str | None = None):
    auth = auth_for_request()
    clauses = ['user_id=?']; values = [user['id']]
    if search:
        clauses.append('job_text LIKE ?'); values.append('%' + search + '%')
    if classification:
        clauses.append('result=?'); values.append(classification)
    if date_from:
        clauses.append('created_at >= ?'); values.append(date_from + 'T00:00:00Z')
    if date_to:
        clauses.append('created_at < ?'); values.append(date_to + 'T23:59:59Z')
    where = ' AND '.join(clauses)
    with connect(auth.path) as db:
        total = db.execute(f'SELECT COUNT(*) FROM analyses WHERE {where}', values).fetchone()[0]
        rows = [dict(r) for r in db.execute(f'SELECT * FROM analyses WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?', values + [limit, offset])]
    return {'items': [response_for(r) for r in rows], 'total': total, 'limit': limit, 'offset': offset}


@router.get('/{analysis_id}', response_model=AnalysisResponse)
def get(analysis_id: int, user=Depends(current_user)):
    service = AnalysisService(auth_for_request())
    try:
        return response_for(service.get(request_user_token(user), analysis_id))
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail='Analysis not found.') from exc


@router.get('/{analysis_id}/report')
def report(analysis_id: int, user=Depends(current_user)):
    service = AnalysisService(auth_for_request())
    try:
        content = download_report(service, request_user_token(user), analysis_id)
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail='Analysis not found.') from exc
    return Response(content=content, media_type='text/plain; charset=utf-8', headers={'Content-Disposition': f'attachment; filename="analysis-{analysis_id}.txt"'})
