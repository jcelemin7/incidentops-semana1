"""Puertos secundarios expresados con tipos de negocio."""

from typing import Protocol, runtime_checkable

from src.domain.models import Incident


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
