"""Selección explícita de infraestructura según ADR-004."""

import logging
import os

from src.adapters.outbound.postgres_repository import PostgresIncidentRepository
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.ports import IncidentRepositoryPort
from src.application.services import IncidentService


def create_repository(database_url: str | None = None) -> IncidentRepositoryPort:
    """Compone un origen sin degradación silenciosa ni exposición de credenciales."""
    if database_url is None:
        return SQLiteIncidentRepository()
    if database_url.startswith("sqlite:///") and database_url[len("sqlite:///"):]:
        return SQLiteIncidentRepository(database_url[len("sqlite:///"):])
    if database_url.startswith("postgresql://"):
        return PostgresIncidentRepository(database_url)
    raise ValueError("DATABASE_URL debe seleccionar sqlite:///ruta o postgresql://.")


def create_incident_service(
    repository: IncidentRepositoryPort | None = None,
    database_url: str | None = None,
) -> IncidentService:
    """Compone heurística local o detección semántica opcional sin filtrar SDKs."""
    from src.adapters.outbound.langgraph_duplicate_detector import (
        HeuristicDuplicateDetector,
        LangGraphDuplicateDetector,
    )

    dsn = database_url if database_url is not None else os.getenv("DATABASE_URL")
    source = repository if repository is not None else create_repository(dsn)
    detector = HeuristicDuplicateDetector(source)
    store = None
    if dsn and dsn.startswith("postgresql://") and os.getenv("GEMINI_API_KEY"):
        from src.adapters.outbound.pgvector_semantic_store import (
            PgVectorIncidentSemanticStore,
        )

        try:
            store = PgVectorIncidentSemanticStore(dsn)
            detector = LangGraphDuplicateDetector(store, detector)
        except Exception:
            logging.getLogger(__name__).warning("Servicio disponible con detección léxica; búsqueda vectorial no disponible.")
    return IncidentService(source, semantic_store=store, duplicate_detector=detector)
