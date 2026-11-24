"""Contratos REST; las reglas de negocio pertenecen al dominio."""

from pydantic import BaseModel, ConfigDict, Field

from src.domain.models import RecommendedTeam, SeverityLevel


class TriageRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    incident_id: str
    raw_text: str


class TriageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: str
    severity: SeverityLevel
    component: str
    rationale: str
    recommended_team: RecommendedTeam
    duplicate_group_key: str


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorBody
