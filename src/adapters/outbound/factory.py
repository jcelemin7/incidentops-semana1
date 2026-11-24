"""Selección explícita de infraestructura según ADR-004."""

from src.adapters.outbound.postgres_repository import PostgresIncidentRepository
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.ports import IncidentRepositoryPort


def create_repository(database_url: str | None = None) -> IncidentRepositoryPort:
    """Compone un origen sin degradación silenciosa ni exposición de credenciales."""
    if database_url is None:
        return SQLiteIncidentRepository()
    if database_url.startswith("sqlite:///") and database_url[len("sqlite:///"):]:
        return SQLiteIncidentRepository(database_url[len("sqlite:///"):])
    if database_url.startswith("postgresql://"):
        return PostgresIncidentRepository(database_url)
    raise ValueError("DATABASE_URL debe seleccionar sqlite:///ruta o postgresql://.")
