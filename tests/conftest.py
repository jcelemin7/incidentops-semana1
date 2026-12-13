"""Fixtures de aceptación BDD sin servidor HTTP ni base de datos reales."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from src.adapters.inbound.api.app import create_app
from src.adapters.inbound.cli import create_cli
from src.application.services import IncidentService


@pytest.fixture(autouse=True)
def isolate_ai_credentials(monkeypatch):
    """Ninguna prueba hereda credenciales reales del entorno de ejecución."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("INCIDENTOPS_API_KEY", raising=False)
    monkeypatch.setenv("MLFLOW_TRACING_ENABLED", "false")
    monkeypatch.setenv("INCIDENTOPS_MCP_READONLY", "false")


@pytest.fixture
def service():
    return IncidentService()


@pytest.fixture
def client(service):
    with TestClient(create_app(service), raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def cli(service):
    return create_cli(service)


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture(scope="session")
def baseline():
    """Resultados capturados del motor original antes de moverlo al dominio."""
    path = Path(__file__).parent / "fixtures" / "triage_baseline.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def report():
    return {
        "incident_id": "INC-1001",
        "raw_text": "Todas las transacciones de pago fallan con HTTP 502.",
    }


@pytest.fixture
def summary_database(tmp_path):
    """Origen compartido con tres estados abiertos y un resuelto, sin semillas de runtime."""
    import sqlite3

    from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository

    path = tmp_path / "summary.db"
    repository = SQLiteIncidentRepository(str(path))
    repository.close()
    with sqlite3.connect(path) as connection:
        connection.executemany(
            "INSERT INTO incidents (incident_id, title, component, severity, status, created_at, resolved_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                ("INC-A", "Consulta lenta", "reporting-api", "P2", "OPEN", "2026-11-06T17:00:00", None),
                ("INC-B", "Pagos caídos", "payments-gateway", "P0", "IN_PROGRESS", "2026-11-09T07:00:00", None),
                ("INC-C", "Acceso compartido", "auth-identity", "P1", "ESCALATION_REQUIRED", "2026-11-09T08:00:00", None),
                ("INC-D", "Ya resuelto", "payments-gateway", "P0", "RESOLVED", "2026-11-09T06:00:00", "2026-11-09T08:00:00"),
            ],
        )
    return path


@pytest.fixture
def summary_environment(summary_database, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(summary_database))
    return summary_database


@pytest.fixture
def summary_client(summary_environment):
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def summary_cli(summary_environment):
    return create_cli()


@pytest.fixture
def lifecycle_environment(tmp_path, monkeypatch):
    from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository

    path = tmp_path / "lifecycle.db"
    repository = SQLiteIncidentRepository(str(path))
    repository.close()
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(path))
    return path


@pytest.fixture
def lifecycle_client(lifecycle_environment):
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def lifecycle_cli(lifecycle_environment):
    return create_cli()
