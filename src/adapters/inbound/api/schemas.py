"""Contratos REST; las reglas de negocio pertenecen al dominio."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from src.domain.models import (
    IncidentStatus,
    RecommendedTeam,
    SeverityLevel,
    TriageStrategy,
)


class HealthResponse(BaseModel):
    status: Literal["ok", "error"]
    database: Literal["connected", "unavailable"]


class TriageRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    incident_id: str = Field(max_length=64)
    raw_text: str = Field(max_length=4000)


class _TriageFields(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: str
    severity: SeverityLevel
    component: str
    rationale: str
    recommended_team: RecommendedTeam
    duplicate_group_key: str


class TriageResponse(_TriageFields):
    strategy: TriageStrategy = "heuristic"
    similar_incident_ids: list[str] = Field(default_factory=list)


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorBody


class ActiveIncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: str
    title: str
    component: str
    severity: SeverityLevel
    status: IncidentStatus
    elapsed_minutes: int
    allowed_minutes: int
    remaining_minutes: int
    is_breached: bool
    requires_escalation: bool


class SummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reference_time: datetime
    total_active: int
    breached_count: int
    incidents: list[ActiveIncidentResponse]


class CreateIncidentRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    title: str = Field(max_length=200)
    raw_text: str = Field(max_length=4000)
    incident_id: str | None = Field(default=None, max_length=64)
    created_at: str | None = None
    status: IncidentStatus = "OPEN"
    resolved_at: str | None = None


class IncidentCreatedResponse(_TriageFields):
    title: str
    status: IncidentStatus
    created_at: datetime
    resolved_at: datetime | None
    is_duplicate: bool
    duplicate_of: list[str]
    triage_strategy: TriageStrategy = "heuristic"
    similar_incident_ids: list[str] = Field(default_factory=list)

    @field_serializer("created_at", "resolved_at")
    def serialize_dates(self, value: datetime | None) -> str | None:
        return value.isoformat() if value is not None else None


class SLAEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: str
    severity: SeverityLevel
    elapsed_minutes: int
    allowed_minutes: int
    remaining_minutes: int
    is_breached: bool
    requires_escalation: bool
