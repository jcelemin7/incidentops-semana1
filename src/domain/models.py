"""Entidades de dominio y tipos de datos para IncidentOps."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Optional

SeverityLevel = Literal["P0", "P1", "P2", "P3"]
ComponentName = Literal["payments-gateway", "auth-identity", "database-cluster", "infra-certificates", "frontend-ui", "reporting-api"]
TriageStrategy = Literal["heuristic", "langgraph_agent", "heuristic_fallback"]
IncidentStatus = Literal["OPEN", "IN_PROGRESS", "ESCALATION_REQUIRED", "RESOLVED"]
ACTIVE_INCIDENT_STATUSES: tuple[IncidentStatus, ...] = (
    "OPEN", "IN_PROGRESS", "ESCALATION_REQUIRED",
)
RecommendedTeam = Literal["Backend-Core", "Platform-SRE", "Data-DBA", "Security-IAM"]
TeamName = RecommendedTeam


@dataclass(frozen=True)
class SLARule:
    """Define el acuerdo de nivel de servicio (SLA) para un nivel de severidad."""

    severity: SeverityLevel
    max_resolution_minutes: int
    operates_24x7: bool
    escalation_threshold_ratio: float = 0.75


@dataclass
class Incident:
    """Representa un incidente registrado en la plataforma IncidentOps."""

    incident_id: str
    title: str
    component: str
    severity: SeverityLevel
    status: IncidentStatus
    created_at: datetime
    resolved_at: Optional[datetime] = None
    recommended_team: Optional[TeamName] = None
    duplicate_group_key: Optional[str] = None


@dataclass(frozen=True)
class SLAEvaluation:
    """Resultado determinista de la evaluación de SLA de un incidente."""

    incident_id: str
    severity: SeverityLevel
    elapsed_minutes: int
    allowed_minutes: int
    remaining_minutes: int
    is_breached: bool
    requires_escalation: bool


@dataclass(frozen=True)
class TriageResult:
    """Clasificación, enrutamiento y procedencia de un reporte."""

    incident_id: str
    severity: SeverityLevel
    component: str
    rationale: str
    recommended_team: RecommendedTeam
    duplicate_group_key: str
    # Campo legado: no representa un experimento de Self-Consistency ejecutado.
    consistency_ratio: float = 1.0
    strategy: TriageStrategy = "heuristic"
    similar_incident_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ActiveIncidentItem:
    """Proyección operativa de un incidente activo y su evaluación SLA."""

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


@dataclass(frozen=True)
class ActiveIncidentSummary:
    """Resumen consistente para un único instante de referencia."""

    reference_time: datetime
    total_active: int
    breached_count: int
    incidents: list[ActiveIncidentItem]


@dataclass(frozen=True)
class IncidentCreatedResult:
    """Alta clasificada y advertencia de correlación, sin modelos tecnológicos."""

    incident_id: str
    title: str
    component: str
    severity: SeverityLevel
    status: IncidentStatus
    created_at: datetime
    resolved_at: Optional[datetime]
    rationale: str
    recommended_team: TeamName
    duplicate_group_key: str
    is_duplicate: bool
    duplicate_of: list[str]
    triage_strategy: TriageStrategy = "heuristic"
    similar_incident_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class SimilarIncidentMatch:
    """Candidato recuperado; similitud no equivale a causa raíz compartida."""

    incident_id: str
    title: str
    component: str
    status: IncidentStatus
    similarity_score: float
    snippet: str


@dataclass(frozen=True)
class DuplicateDetectionResult:
    """Advertencia de equivalencia sin modificar ni fusionar incidentes."""

    is_duplicate: bool
    duplicate_of: list[str]
    strategy: str
    rationale: str
    candidate_ids: list[str]
