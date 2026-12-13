"""Composición local diferida: conecta puertos y adaptadores fuera del núcleo."""

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from threading import RLock

from src.adapters.outbound.factory import (
    create_incident_service,
    create_repository,
    create_triage_service,
)
from src.application.ports import IncidentRepositoryPort
from src.application.services import IncidentService


def _open_repository() -> IncidentRepositoryPort:
    return create_repository(os.getenv("DATABASE_URL"))


def triage_service(service: IncidentService | None = None) -> IncidentService:
    """Presta el servicio inyectado o compone clasificación sin repositorio."""
    return service if service is not None else create_triage_service()


class IncidentServiceProvider:
    """Recurso diferido de una aplicación HTTP; memoria vive hasta su cierre."""

    def __init__(self, service: IncidentService | None = None) -> None:
        self._service = service
        self._repository: IncidentRepositoryPort | None = None
        self._lock = RLock()

    def get(self) -> IncidentService:
        with self._lock:
            if self._service is None:
                self._repository = _open_repository()
                self._service = create_incident_service(repository=self._repository)
            return self._service

    def close(self) -> None:
        """Cierra solo la infraestructura propia, nunca un servicio prestado."""
        with self._lock:
            if self._repository is not None:
                try:
                    self._repository.close()
                finally:
                    self._repository = None
                    self._service = None

    def check_health(self) -> bool:
        """Descarta una conexión propia fallida para el siguiente intento."""
        with self._lock:
            try:
                available = self.get().check_health()
            except Exception:
                available = False
            if not available:
                try:
                    self.close()
                except Exception:
                    logging.getLogger(__name__).warning("No fue posible cerrar el repositorio no disponible.")
            return available


@contextmanager
def incident_service_context(service: IncidentService | None = None) -> Iterator[IncidentService]:
    """Presta un servicio inyectado o crea y libera la infraestructura local."""
    if service is not None:
        yield service
        return
    repository = _open_repository()
    try:
        yield create_incident_service(repository=repository)
    finally:
        repository.close()
