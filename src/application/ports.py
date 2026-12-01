"""Puertos secundarios expresados con tipos de negocio."""

from typing import Protocol, runtime_checkable

from src.domain.models import (
    DuplicateDetectionResult,
    Incident,
    IncidentStatus,
    SimilarIncidentMatch,
    TriageResult,
)


@runtime_checkable
class TriageClassifierPort(Protocol):
    """Clasificación intercambiable independiente de transporte y proveedor."""

    def classify(self, incident_id: str, raw_text: str) -> TriageResult:
        ...


class IncidentAlreadyExistsError(Exception):
    """La identidad de un incidente no puede sobrescribirse al registrar."""


@runtime_checkable
class IncidentRepositoryPort(Protocol):
    """Persistencia de incidentes sin filtrar tecnología hacia la aplicación."""

    def check_health(self) -> bool:
        """Comprueba acceso real al origen, sin exponer detalles de conexión."""
        ...

    def close(self) -> None:
        """Libera los recursos propios del adaptador."""
        ...

    def list_active_incidents(self, component_filter: str | None = None) -> list[Incident]:
        """Obtiene solo activos; el filtro es una coincidencia exacta opcional."""
        ...

    def save_incident(self, incident: Incident) -> None:
        """Registra sin sobrescribir; una identidad existente provoca conflicto."""
        ...

    def get_incident(self, incident_id: str) -> Incident | None:
        """Recupera un incidente por identidad, o None si no existe."""
        ...

    def find_open_duplicates(self, group_key: str, exclude_id: str) -> list[str]:
        """IDs abiertos con igual clave, sin el propio, ordenados."""
        ...


@runtime_checkable
class IncidentSemanticSearchPort(Protocol):
    """Indexación y recuperación opcionales sin tipos de motor o proveedor."""

    def index_incident(self, incident_id: str, title: str, raw_text: str, component: str, status: IncidentStatus) -> None:
        ...

    def search_similar(
        self, query_text: str, limit: int = 5, only_open: bool = True,
        exclude_incident_id: str | None = None, min_similarity: float = 0.45,
    ) -> list[SimilarIncidentMatch]:
        ...


@runtime_checkable
class DuplicateDetectorPort(Protocol):
    """Advertencias de duplicidad detrás de una estrategia intercambiable."""

    def detect_open_duplicates(self, incident_id: str, title: str, raw_text: str, duplicate_group_key: str) -> DuplicateDetectionResult:
        ...
