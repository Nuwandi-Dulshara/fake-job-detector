from fastapi import APIRouter

from backend.app.dependencies import service_status
from backend.app.schemas import HealthResponse

router = APIRouter()


@router.get('/health', response_model=HealthResponse)
def health():
    state = service_status()
    return HealthResponse(status='ready' if state['ready'] else 'degraded', **state)
