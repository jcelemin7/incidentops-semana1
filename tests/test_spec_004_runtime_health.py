"""Given/When/Then: salud y runtime, sin infraestructura externa obligatoria."""

import json
import os
import shutil
import subprocess
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from src.adapters.inbound.api.app import create_app
from src.adapters.inbound.cli import create_cli
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.services import IncidentService


def test_given_urls_when_factory_then_correct_adapter_without_network(tmp_path, monkeypatch):
    from src.adapters.outbound.factory import create_repository
    from src.application.ports import IncidentRepositoryPort

    for url in (None, "sqlite:///" + str(tmp_path / "runtime.db")):
        repository = create_repository(url)
        assert isinstance(repository, IncidentRepositoryPort)
        assert repository.check_health()
        repository.close()
    postgres = MagicMock()
    monkeypatch.setattr("src.adapters.outbound.factory.PostgresIncidentRepository", postgres)
    selected = create_repository("postgresql://local-user:fake@db/local")
    assert selected is postgres.return_value
    postgres.assert_called_once_with("postgresql://local-user:fake@db/local")
    with pytest.raises(ValueError, match="DATABASE_URL") as invalid:
        create_repository("unsupported://SECRET")
    assert "SECRET" not in str(invalid.value)


def test_given_postgres_double_when_save_conflicts_then_preserves_identity(monkeypatch):
    import psycopg

    from src.adapters.outbound.postgres_repository import PostgresIncidentRepository
    from src.application.ports import IncidentAlreadyExistsError, IncidentRepositoryPort

    connection = MagicMock()
    monkeypatch.setattr("src.adapters.outbound.postgres_repository.psycopg.connect", MagicMock(return_value=connection))
    repository = PostgresIncidentRepository("postgresql://fake")
    assert isinstance(repository, IncidentRepositoryPort)
    from datetime import datetime

    from src.domain.models import Incident

    incident = Incident("INC-STRICT", "Original", "unknown", "P2", "OPEN", datetime(2026, 11, 24, 8))
    connection.execute.side_effect = psycopg.errors.UniqueViolation("private SQL")
    with pytest.raises(IncidentAlreadyExistsError):
        repository.save_incident(incident)
    connection.execute.side_effect = psycopg.OperationalError("PRIVATE")
    assert repository.check_health() is False
    repository.close()


def test_given_postgres_rows_when_read_then_preserves_original_offset(monkeypatch):
    from src.adapters.outbound.postgres_repository import PostgresIncidentRepository

    connection = MagicMock()
    monkeypatch.setattr("src.adapters.outbound.postgres_repository.psycopg.connect", MagicMock(return_value=connection))
    repository = PostgresIncidentRepository("postgresql://fake")
    row = {"incident_id": "INC-OFFSET", "title": "Demo", "component": "payments", "severity": "P0", "status": "RESOLVED", "created_at": "2026-11-24T08:00:00-05:00", "resolved_at": "2026-11-24T14:00:00+00:00", "recommended_team": "Backend-Core", "duplicate_group_key": "payments:down"}
    connection.execute.return_value.fetchone.return_value = row
    incident = repository.get_incident("INC-OFFSET")
    assert incident.created_at.isoformat() == row["created_at"]
    assert incident.resolved_at.isoformat() == row["resolved_at"]
    assert incident.recommended_team == "Backend-Core"
    connection.execute.return_value.fetchall.return_value = [row]
    assert repository.list_active_incidents("payments") == [incident]
    assert repository.find_open_duplicates("payments:down", "other") == ["INC-OFFSET"]
    repository.close()


@pytest.mark.parametrize("available", [True, False])
def test_given_database_state_when_health_then_rest_cli_agree(available):
    # Given un puerto disponible o fallido, sin servidor externo.
    repository = MagicMock()
    repository.check_health.return_value = available
    service = IncidentService(repository)
    expected = {"status": "ok", "database": "connected"} if available else {
        "status": "error", "database": "unavailable",
    }
    # When ambas interfaces consultan el mismo caso de uso.
    with TestClient(create_app(service)) as client:
        response = client.get("/health")
    result = CliRunner().invoke(create_cli(service), ["health"])
    # Then sus estados y códigos coinciden y no cierran recursos prestados.
    assert response.status_code == (200 if available else 503)
    assert response.json() == expected
    assert result.exit_code == (0 if available else 1)
    assert json.loads(result.stdout) == expected
    assert result.stderr == ""
    assert repository.check_health.call_count == 2
    repository.close.assert_not_called()


def test_given_sqlite_when_health_then_real_query_detects_closed_connection():
    repository = SQLiteIncidentRepository()
    assert repository.check_health() is True
    repository.close()
    assert repository.check_health() is False


def test_given_connection_exception_when_health_then_no_private_details(monkeypatch):
    def unavailable():
        raise RuntimeError("postgresql://user:PRIVATE_PASSWORD@private-host/db")

    monkeypatch.setattr("src.bootstrap._open_repository", unavailable)
    with TestClient(create_app()) as client:
        response = client.get("/health")
    result = CliRunner().invoke(create_cli(), ["health"])
    assert response.status_code == 503
    assert result.exit_code == 1
    assert response.json() == json.loads(result.stdout) == {
        "status": "error", "database": "unavailable",
    }
    assert "PRIVATE" not in response.text + result.output


def test_given_failed_owned_connection_when_next_health_then_recovers(monkeypatch):
    failed = MagicMock()
    failed.check_health.return_value = False
    failed.close.side_effect = RuntimeError("Already disconnected")
    healthy = SQLiteIncidentRepository()
    repositories = iter([failed, healthy])
    monkeypatch.setattr("src.bootstrap._open_repository", lambda: next(repositories))
    with TestClient(create_app()) as client:
        assert client.get("/health").status_code == 503
        assert client.get("/health").json() == {"status": "ok", "database": "connected"}
    failed.close.assert_called_once()


def test_given_invalid_database_config_when_triage_then_still_independent(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "unsupported://private-secret")
    with TestClient(create_app()) as client:
        assert client.get("/health").status_code == 503
        assert client.post("/triage", json={"incident_id": "INC-HEALTH", "raw_text": "Reporte"}).status_code == 200


def test_given_raising_port_when_health_then_unavailable():
    repository = MagicMock()
    repository.check_health.side_effect = RuntimeError("PRIVATE")
    assert IncidentService(repository).check_health() is False


def test_given_compose_when_validate_then_two_services_and_persistent_storage():
    # Given CLI Docker instalada; no se conecta al daemon ni se leen secretos reales.
    if not shutil.which("docker"):
        pytest.skip("Docker CLI no instalada; configuración requiere validación externa.")
    env = dict(os.environ, POSTGRES_PASSWORD="test-password", POSTGRES_USER="incidentops", POSTGRES_DB="incidentops", API_PORT="8000", DB_PORT="5433", GEMINI_API_KEY="")
    # When Compose resuelve únicamente su configuración.
    result = subprocess.run(
        ["docker", "compose", "--env-file", ".env.example", "config", "--format", "json"],
        env=env, capture_output=True, text=True, check=True, timeout=30,
    )
    config = json.loads(result.stdout)
    # Then separa datos y aplicación, limita publicación y espera salud.
    assert set(config["services"]) == {"api", "db"}
    api, db = config["services"]["api"], config["services"]["db"]
    assert db["image"] == "pgvector/pgvector:pg16"
    assert db["ports"][0]["host_ip"] == "127.0.0.1"
    assert db["ports"][0]["target"] == 5432
    assert any(v["type"] == "volume" and v["target"] == "/var/lib/postgresql/data" for v in db["volumes"])
    assert api["depends_on"]["db"]["condition"] == "service_healthy"
    assert api["ports"][0]["host_ip"] == "127.0.0.1"
    assert "pg_isready" in " ".join(db["healthcheck"]["test"])
    assert "/health" in " ".join(api["healthcheck"]["test"])
