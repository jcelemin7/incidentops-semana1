"""Compatibilidad: entidades canónicas en src.domain.models."""

from src.domain.models import (
    Incident,
    IncidentStatus,
    RecommendedTeam,
    SeverityLevel,
    SLAEvaluation,
    SLARule,
    TriageResult,
)

__all__ = [
    "Incident", "IncidentStatus", "RecommendedTeam", "SeverityLevel",
    "SLAEvaluation", "SLARule", "TriageResult",
]
