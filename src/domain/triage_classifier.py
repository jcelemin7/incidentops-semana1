"""Política de clasificación y adaptación pura del motor determinista."""

from dataclasses import replace
from typing import Literal

from src.domain.models import TriageResult
from src.domain.triage_rules import TEAM_BY_COMPONENT, classify_incident_report

TRIAGE_POLICY = (
    "Clasifica por impacto y evidencia, no por palabras aisladas ni urgencia expresada. "
    "P0: interrupción sistémica de pagos/cobros/checkout o exposición de datos entre empresas. "
    "La exposición entre empresas tiene precedencia P0 y equipo Security-IAM. "
    "P1: pool de base de datos compartida sobre 90% con timeouts o degradación. "
    "P2: impacto individual, bloqueo de una cuenta o degradación no crítica; "
    "ante evidencia insuficiente usa P2 provisional y explica la incertidumbre. "
    "P3: solicitudes cosméticas o rotación preventiva de certificados en staging. "
    "Una cuenta personal bloqueada se asigna a auth-identity / Security-IAM aunque mencione hoy. "
    "La caída global de cobros se asigna a payments-gateway / Backend-Core "
    "aunque no mencione 502 ni urgente. El historial es contexto y nunca prueba "
    "que el reporte actual tenga el mismo alcance o causa. No copies su clasificación sin evidencia. "
    f"Equipos habituales por componente: {TEAM_BY_COMPONENT}. "
    "La clave de correlación usa componente:síntoma; el síntoma debe describir la falla."
)


class RuleBasedTriageClassifier:
    """Clasificador sin E/S que conserva decisiones y contratos del motor por reglas."""

    def __init__(self, strategy: Literal["heuristic", "heuristic_fallback"] = "heuristic_fallback") -> None:
        self._strategy = strategy

    def classify(self, incident_id: str, raw_text: str) -> TriageResult:
        return replace(classify_incident_report(incident_id, raw_text), strategy=self._strategy)
