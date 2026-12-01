from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    confirm_password: str

    @model_validator(mode='after')
    def passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError('Passwords do not match.')
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class UserResponse(BaseModel):
    id: int
    email: str
    is_admin: bool
    created_at: str


class HealthResponse(BaseModel):
    status: Literal['ready', 'degraded']
    index_ready: bool
    indexed_records: int
    expected_records: int | None = None
    ollama_reachable: bool
    configured_embedding_model: str
    configured_llm_model: str
    diagnostics: list[str]
    installed_models: list[str] = []


class AnalysisRequest(BaseModel):
    job_text: str = Field(min_length=30, max_length=20000)
    language: Literal['English', 'Sinhala']
    request_id: str = Field(min_length=1, max_length=128)


class MatchResponse(BaseModel):
    id: str
    title: str
    text: str
    fraudulent: int
    distance: float


class AnalysisResponse(BaseModel):
    id: int
    score: float | None
    classification: str
    total: int
    fraudulent: int
    genuine: int
    job_text: str
    matches: list[MatchResponse]
    explanation: str
    explanation_status: str
    language: str
    created_at: str
    disclaimer: str


class AnalysisListResponse(BaseModel):
    items: list[AnalysisResponse]
    total: int
    limit: int
    offset: int

