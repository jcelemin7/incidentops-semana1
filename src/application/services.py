"""Casos de uso independientes de transporte y persistencia."""

from src.domain.models import TriageResult
from src.domain.triage_rules import classify_incident_report


class ValidationError(ValueError):
    """Entrada inválida del caso de uso, con detalles independientes de HTTP."""

    def __init__(self, details: list[dict[str, str]]) -> None:
        super().__init__("Entrada inválida.")
        self.details = details


class IncidentService:
    """Coordina el triaje determinista sin requerir infraestructura."""

    def triage_incident(self, incident_id: str, raw_text: str) -> TriageResult:
        details = []
        for field, value, limit in (
            ("incident_id", incident_id, 128),
            ("raw_text", raw_text, 10_000),
        ):
            if not isinstance(value, str):
                message = "Debe ser texto."
            elif not value.strip():
                message = "No puede estar vacío."
            elif len(value) > limit:
                message = f"No puede superar {limit} caracteres."
            else:
                continue
            details.append({"field": field, "message": message})
        if details:
            raise ValidationError(details)
        return classify_incident_report(incident_id, raw_text)
