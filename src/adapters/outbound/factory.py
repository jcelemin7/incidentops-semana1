"""Composición de persistencia y clasificación según ADR-004 y ADR-005."""

import os
from threading import RLock

from src.adapters.outbound.observability import configure_mlflow_tracing
from src.adapters.outbound.postgres_repository import PostgresIncidentRepository
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.ports import (
    IncidentRepositoryPort,
    IncidentSemanticSearchPort,
    TriageClassifierPort,
)
from src.application.services import IncidentService
from src.domain.models import IncidentStatus, SimilarIncidentMatch
from src.domain.triage_classifier import RuleBasedTriageClassifier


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
    configure_mlflow_tracing()
    from src.adapters.outbound.langgraph_duplicate_detector import (
        HeuristicDuplicateDetector,
        LangGraphDuplicateDetector,
    )

    dsn = database_url if database_url is not None else os.getenv("DATABASE_URL")
    source = repository if repository is not None else create_repository(dsn)
    detector = HeuristicDuplicateDetector(source)
    store = _create_semantic_store(dsn)
    if store is not None:
        detector = LangGraphDuplicateDetector(store, detector)
    return IncidentService(source, semantic_store=store, duplicate_detector=detector,
                           triage_classifier=create_triage_classifier(store))


class _DeferredSemanticStore:
    """Inicializa al usarlo; no cachea fallos para permitir recuperación posterior."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._store: IncidentSemanticSearchPort | None = None
        self._lock = RLock()

    def _get(self) -> IncidentSemanticSearchPort:
        from src.adapters.outbound.pgvector_semantic_store import (
            PgVectorIncidentSemanticStore,
        )

        with self._lock:
            if self._store is None:
                self._store = PgVectorIncidentSemanticStore(self._dsn)
            return self._store

    def index_incident(self, incident_id: str, title: str, raw_text: str, component: str, status: IncidentStatus) -> None:
        self._get().index_incident(incident_id, title, raw_text, component, status)

    def search_similar(
        self, query_text: str, limit: int = 5, only_open: bool = True,
        exclude_incident_id: str | None = None, min_similarity: float = 0.45,
    ) -> list[SimilarIncidentMatch]:
        return self._get().search_similar(query_text, limit=limit, only_open=only_open,
                                         exclude_incident_id=exclude_incident_id, min_similarity=min_similarity)


def _create_semantic_store(dsn: str | None) -> IncidentSemanticSearchPort | None:
    if dsn and dsn.startswith("postgresql://") and os.getenv("GEMINI_API_KEY"):
        return _DeferredSemanticStore(dsn)
    return None


def create_triage_classifier(semantic_store: IncidentSemanticSearchPort | None = None) -> TriageClassifierPort:
    """Selecciona IA opcional o respaldo sin abrir repositorios ni proveedores."""
    if os.getenv("GEMINI_API_KEY"):
        from src.adapters.outbound.langgraph_triage_agent import LangGraphTriageAgent

        return LangGraphTriageAgent(semantic_store)
    return RuleBasedTriageClassifier()


def create_triage_service() -> IncidentService:
    """Compone triaje disponible sin persistencia y con contexto diferido opcional."""
    store = _create_semantic_store(os.getenv("DATABASE_URL"))
    return IncidentService(semantic_store=store, triage_classifier=create_triage_classifier(store))
