from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api import analyses, auth, dashboard, health, admin


def create_app() -> FastAPI:
    app = FastAPI(title='Fake Job Detector API', version='1.0.0')
    import os
    app.add_middleware(CORSMiddleware,
                       allow_origins=[os.environ.get('FRONTEND_ORIGIN', 'http://127.0.0.1:5173')],
                       allow_credentials=True, allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
                       allow_headers=['Content-Type', 'X-CSRF-Token'])
    app.include_router(health.router, prefix='/api')
    app.include_router(auth.router, prefix='/api')
    app.include_router(analyses.router, prefix='/api')
    app.include_router(dashboard.router, prefix='/api')
    app.include_router(admin.router, prefix='/api')
    return app


app = create_app()
