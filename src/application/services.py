"""Casos de uso independientes de transporte y persistencia."""

import logging
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timezone
from typing import get_args
from uuid import uuid4

from src.application.ports import (
    DuplicateDetectorPort,
    IncidentAlreadyExistsError,
    IncidentRepositoryPort,
    IncidentSemanticSearchPort,
    TriageClassifierPort,
)
from src.domain.models import (
    ActiveIncidentItem,
    ActiveIncidentSummary,
    Incident,
    IncidentCreatedResult,
    IncidentStatus,
    SimilarIncidentMatch,
    SLAEvaluation,
    TriageResult,
)
from src.domain.sla_calculator import (
    OPERATIONAL_TIMEZONE,
    evaluate_sla_status,
    normalize_datetime,
)
from src.domain.triage_rules import classify_incident_report


class ValidationError(ValueError):
    """Entrada inválida del caso de uso, con detalles independientes de HTTP."""

    def __init__(self, details: list[dict[str, str]]) -> None:
        super().__init__("Entrada inválida.")
        self.details = details


class IncidentNotFoundError(LookupError):
    """El incidente solicitado no existe en el origen configurado."""


class SemanticSearchUnavailableError(RuntimeError):
    """La búsqueda semántica no está configurada o no puede responder."""


def _validate_text(*fields: tuple[str, object, int | None]) -> None:
    details = []
    for field, value, limit in fields:
        if not isinstance(value, str):
            message = "Debe ser texto."
        elif not value.strip():
            message = "No puede estar vacío."
        elif limit is not None and len(value) > limit:
            message = f"No puede superar {limit} caracteres."
        else:
            continue
        details.append({"field": field, "message": message})
    if details:
        raise ValidationError(details)


class IncidentService:
    """Coordina casos de uso; solo el triaje es independiente de persistencia."""

    def __init__(
        self,
        repository: IncidentRepositoryPort | None = None,
        clock: Callable[[], datetime] | None = None,
        id_factory: Callable[[], str] | None = None,
        semantic_store: IncidentSemanticSearchPort | None = None,
        duplicate_detector: DuplicateDetectorPort | None = None,
        triage_classifier: TriageClassifierPort | None = None,
    ) -> None:
        self._repository = repository
        self._semantic_store = semantic_store
        self._duplicate_detector = duplicate_detector
        self._triage_classifier = triage_classifier
        self._clock = clock if clock is not None else lambda: datetime.now(OPERATIONAL_TIMEZONE)
        self._id_factory = id_factory if id_factory is not None else lambda: "INC-" + uuid4().hex[:8].upper()

    def _parse_datetime(self, value: str | datetime | None, field: str) -> datetime:
        if value is None:
            parsed = self._clock()
        elif isinstance(value, datetime):
            parsed = value
        elif isinstance(value, str):
            raw = value.strip()
            try:
                if "T" not in raw and " " not in raw:
                    raise ValueError("Se requiere fecha y hora.")
                parsed = datetime.fromisoformat(raw[:-1] + "+00:00" if raw.endswith("Z") else raw)
            except ValueError:
                raise ValidationError([
                    {"field": field, "message": "Debe ser una fecha y hora ISO 8601 válidas."}
                ]) from None
        else:
            raise ValidationError([
                {"field": field, "message": "Debe ser una fecha y hora ISO 8601 válidas."}
            ])
        return normalize_datetime(parsed)

    def _reference_time(self, value: str | datetime | None) -> datetime:
        return self._parse_datetime(value, "reference_time").astimezone(OPERATIONAL_TIMEZONE)

    def _require_repository(self) -> IncidentRepositoryPort:
        if self._repository is None:
            raise RuntimeError("Este caso de uso requiere un repositorio de incidentes.")
        return self._repository

    def check_health(self) -> bool:
        """Consulta disponibilidad sin propagar detalles privados del origen."""
        try:
            return self._require_repository().check_health()
        except Exception:
            return False

    def get_active_incidents_summary(
        self,
        component_filter: str | None = None,
        reference_time: str | datetime | None = None,
    ) -> ActiveIncidentSummary:
        """Consulta activos y evalúa todos sus SLA para un único instante."""
        if component_filter is not None:
            if not isinstance(component_filter, str) or not component_filter.strip():
                raise ValidationError([
                    {"field": "component", "message": "No puede estar vacío."}
                ])
            component_filter = component_filter.strip()
        reference = self._reference_time(reference_time)
        incidents = self._require_repository().list_active_incidents(component_filter)
        items = []
        for incident in sorted(incidents, key=lambda item: item.incident_id):
            created = normalize_datetime(incident.created_at)
            if reference.astimezone(timezone.utc) < created.astimezone(timezone.utc):
                raise ValidationError([
                    {"field": "reference_time", "message": "No puede preceder a la creación de los incidentes seleccionados."}
                ])
            evaluation = evaluate_sla_status(incident, reference)
            items.append(ActiveIncidentItem(
                title=incident.title, component=incident.component, status=incident.status,
                **asdict(evaluation),
            ))
        return ActiveIncidentSummary(
            reference_time=reference,
            total_active=len(items),
            breached_count=sum(item.is_breached for item in items),
            incidents=items,
        )

    def triage_incident(self, incident_id: str, raw_text: str) -> TriageResult:
        _validate_text(
            ("incident_id", incident_id, 128),
            ("raw_text", raw_text, 10_000),
        )
        if self._triage_classifier is None:
            return classify_incident_report(incident_id, raw_text)
        return self._triage_classifier.classify(incident_id, raw_text)

    def _prepare_creation(
        self, title: str, raw_text: str, incident_id: str | None = None,
        created_at: str | datetime | None = None, status: IncidentStatus = "OPEN",
        resolved_at: str | datetime | None = None,
    ) -> tuple[datetime, datetime | None]:
        _validate_text(("title", title, None), ("raw_text", raw_text, 10_000))
        if incident_id is not None:
            _validate_text(("incident_id", incident_id, 128))
        if status not in get_args(IncidentStatus):
            raise ValidationError([{"field": "status", "message": "Estado no válido."}])
        created = self._parse_datetime(created_at, "created_at")
        resolved = None
        if status == "RESOLVED":
            if resolved_at is None:
                raise ValidationError([{"field": "resolved_at", "message": "Es obligatoria para RESOLVED."}])
            resolved = self._parse_datetime(resolved_at, "resolved_at")
            if resolved.astimezone(timezone.utc) < created.astimezone(timezone.utc):
                raise ValidationError([{"field": "resolved_at", "message": "No puede preceder a created_at."}])
        elif resolved_at is not None:
            raise ValidationError([{"field": "resolved_at", "message": "Solo corresponde a RESOLVED."}])
        return created, resolved

    def validate_create_input(
        self, title: str, raw_text: str, incident_id: str | None = None,
        created_at: str | datetime | None = None, status: IncidentStatus = "OPEN",
        resolved_at: str | datetime | None = None,
    ) -> tuple[datetime, datetime | None]:
        """Valida y fija fechas una vez antes de resolver infraestructura, sin generar IDs."""
        return self._prepare_creation(title, raw_text, incident_id, created_at, status, resolved_at)

    def create_incident(
        self,
        title: str,
        raw_text: str,
        incident_id: str | None = None,
        created_at: str | datetime | None = None,
        status: IncidentStatus = "OPEN",
        resolved_at: str | datetime | None = None,
    ) -> IncidentCreatedResult:
        """Valida y registra una nueva identidad, sin fusionar equivalentes."""
        created, resolved = self._prepare_creation(title, raw_text, incident_id, created_at, status, resolved_at)
        identity = incident_id if incident_id is not None else self._id_factory()
        _validate_text(("incident_id", identity, 128))
        repository = self._require_repository()
        if repository.get_incident(identity) is not None:
            raise IncidentAlreadyExistsError("Ya existe un incidente con ese identificador.")
        triage = self.triage_incident(identity, raw_text)
        incident = Incident(
            incident_id=identity, title=title, component=triage.component,
            severity=triage.severity, status=status, created_at=created,
            resolved_at=resolved, recommended_team=triage.recommended_team,
            duplicate_group_key=triage.duplicate_group_key,
        )
        if self._duplicate_detector is None:
            duplicate_of = sorted(repository.find_open_duplicates(triage.duplicate_group_key, identity))
        else:
            detection = self._duplicate_detector.detect_open_duplicates(identity, title, raw_text, triage.duplicate_group_key)
            duplicate_of = sorted(set(detection.duplicate_of) - {identity})
        repository.save_incident(incident)
        if self._semantic_store is not None:
            try:
                self._semantic_store.index_incident(identity, title, raw_text, incident.component, incident.status)
            except Exception:
                logging.getLogger(__name__).warning("Incidente guardado; indexación semántica no disponible.")
        return IncidentCreatedResult(
            incident_id=identity, title=title, component=triage.component,
            severity=triage.severity, status=status, created_at=created,
            resolved_at=resolved, rationale=triage.rationale,
            recommended_team=triage.recommended_team, duplicate_group_key=triage.duplicate_group_key,
            is_duplicate=bool(duplicate_of), duplicate_of=duplicate_of,
            triage_strategy=triage.strategy, similar_incident_ids=triage.similar_incident_ids,
        )

    def search_similar_incidents(self, query: str, limit: int = 5, only_open: bool = True) -> list[SimilarIncidentMatch]:
        """Consulta candidatos sin convertir similitud en equivalencia confirmada."""
        _validate_text(("query", query, 10_000))
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValidationError([{"field": "limit", "message": "Debe ser un entero positivo."}])
        if self._semantic_store is None:
            raise SemanticSearchUnavailableError("Búsqueda semántica no configurada.")
        try:
            return self._semantic_store.search_similar(query, limit=limit, only_open=only_open)
        except Exception:
            raise SemanticSearchUnavailableError("Búsqueda semántica no disponible.") from None

    def evaluate_incident_sla(
        self, incident_id: str, reference_time: str | datetime | None = None,
    ) -> SLAEvaluation:
        """Audita un registro; las reglas temporales permanecen en el dominio."""
        _validate_text(("incident_id", incident_id, 128))
        incident = self._require_repository().get_incident(incident_id)
        if incident is None:
            raise IncidentNotFoundError("No se encontró el incidente.")
        reference = self._reference_time(reference_time)
        created = normalize_datetime(incident.created_at)
        if reference.astimezone(timezone.utc) < created.astimezone(timezone.utc):
            raise ValidationError([{"field": "reference_time", "message": "No puede preceder a la creación."}])
        return evaluate_sla_status(incident, reference)
