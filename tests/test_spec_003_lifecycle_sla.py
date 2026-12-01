"""BDD: registro persistente, correlación y auditoría temporal compartida."""

import json
import os
import re
import sqlite3
import subprocess
import sys
from datetime import datetime
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from src.adapters.inbound.api.app import create_app
from src.adapters.inbound.cli import create_cli
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.ports import IncidentAlreadyExistsError
from src.application.services import IncidentService
from src.domain.models import Incident
from src.domain.sla_calculator import evaluate_sla_status

ROOT = "/api/v1/incidents"
TEXT = "El reporte tarda varios segundos."


def payload(incident_id="INC-NEW", **values):
    return {
        "title": "Consulta lenta", "raw_text": TEXT,
        "incident_id": incident_id, "created_at": "2026-11-06T17:00:00", **values,
    }


def count_rows(path):
    with sqlite3.connect(path) as connection:
        return connection.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]


def test_given_empty_origin_when_created_then_persisted_with_classification(lifecycle_client, lifecycle_environment):
    response = lifecycle_client.post(ROOT, json=payload())
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["is_duplicate"] is False
    assert result["duplicate_of"] == []
    assert result["severity"] == "P2"
    assert result["recommended_team"] == "Backend-Core"
    assert result["duplicate_group_key"] == "reporting-api:slow-response"
    assert result["created_at"] == "2026-11-06T17:00:00-05:00"
    assert result["resolved_at"] is None
    assert "rationale" in result and len(result) == 14
    assert result["triage_strategy"] == "heuristic_fallback" and result["similar_incident_ids"] == []
    repository = SQLiteIncidentRepository(str(lifecycle_environment))
    try:
        incident = repository.get_incident("INC-NEW")
        assert incident.title == "Consulta lenta"
        assert incident.recommended_team == result["recommended_team"]
        assert incident.duplicate_group_key == result["duplicate_group_key"]
    finally:
        repository.close()


def test_given_open_equivalents_when_created_then_sorted_warning_without_resolved(lifecycle_client):
    for incident_id, status in [("INC-Z", "ESCALATION_REQUIRED"), ("INC-A", "IN_PROGRESS")]:
        assert lifecycle_client.post(ROOT, json=payload(incident_id, status=status)).status_code == 201
    closed = payload("INC-R", status="RESOLVED", resolved_at="2026-11-06T18:00:00")
    assert lifecycle_client.post(ROOT, json=closed).status_code == 201
    result = lifecycle_client.post(ROOT, json=payload("INC-M")).json()
    assert result["is_duplicate"] is True
    assert result["duplicate_of"] == ["INC-A", "INC-Z"]


def test_given_only_resolved_equivalent_when_created_then_not_duplicate(lifecycle_client):
    assert lifecycle_client.post(ROOT, json=payload(
        "INC-R", status="RESOLVED", resolved_at="2026-11-06T17:00:00",
    )).status_code == 201
    result = lifecycle_client.post(ROOT, json=payload()).json()
    assert result["is_duplicate"] is False
    assert result["duplicate_of"] == []


@pytest.mark.parametrize("field,value", [
    ("title", ""), ("title", " \t"), ("title", None), ("title", 3),
    ("raw_text", ""), ("raw_text", " \n"), ("raw_text", None), ("raw_text", False),
    ("incident_id", ""), ("incident_id", "x" * 129), ("raw_text", "x" * 10_001),
    ("status", "INVALID"), ("status", None), ("created_at", "invalid"),
    ("created_at", "2026-11-06"),
])
def test_given_invalid_registration_when_requested_then_no_write(lifecycle_client, lifecycle_environment, field, value):
    response = lifecycle_client.post(ROOT, json=payload(**{field: value}))
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert count_rows(lifecycle_environment) == 0


@pytest.mark.parametrize("values", [
    {"status": "RESOLVED"},
    {"status": "RESOLVED", "resolved_at": "2026-11-06T16:59:00"},
    {"status": "RESOLVED", "resolved_at": "invalid"},
    {"status": "OPEN", "resolved_at": "2026-11-06T18:00:00"},
])
def test_given_inconsistent_resolution_when_created_then_rejected(lifecycle_client, lifecycle_environment, values):
    response = lifecycle_client.post(ROOT, json=payload(**values))
    assert response.status_code == 422, response.text
    assert count_rows(lifecycle_environment) == 0


def test_given_existing_id_when_created_then_409_without_overwrite(lifecycle_client, lifecycle_environment):
    assert lifecycle_client.post(ROOT, json=payload()).status_code == 201
    response = lifecycle_client.post(ROOT, json=payload(title="No sobrescribir"))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INCIDENT_ALREADY_EXISTS"
    repository = SQLiteIncidentRepository(str(lifecycle_environment))
    try:
        assert repository.get_incident("INC-NEW").title == "Consulta lenta"
        assert count_rows(lifecycle_environment) == 1
    finally:
        repository.close()


def test_given_missing_identity_and_creation_when_created_then_generated_once(lifecycle_environment):
    calls = []

    def clock():
        calls.append(1)
        return datetime(2026, 11, 6, 17)

    repository = SQLiteIncidentRepository(str(lifecycle_environment))
    try:
        with TestClient(create_app(IncidentService(repository, clock=clock))) as client:
            response = client.post(ROOT, json={"title": "Demo", "raw_text": TEXT})
        assert response.status_code == 201, response.text
        result = response.json()
        assert re.fullmatch(r"INC-[0-9A-F]{8}", result["incident_id"])
        assert result["status"] == "OPEN"
        assert result["created_at"] == "2026-11-06T17:00:00-05:00"
        assert calls == [1]
    finally:
        repository.close()


def test_given_friday_p2_when_sla_on_monday_then_120_minutes(lifecycle_client):
    assert lifecycle_client.post(ROOT, json=payload()).status_code == 201
    response = lifecycle_client.get(ROOT + "/INC-NEW/sla", params={"reference_time": "2026-11-09T09:00:00"})
    assert response.status_code == 200
    assert response.json() == {
        "incident_id": "INC-NEW", "severity": "P2", "elapsed_minutes": 120,
        "allowed_minutes": 480, "remaining_minutes": 360,
        "is_breached": False, "requires_escalation": False,
    }


@pytest.mark.parametrize("reference,minutes", [("10:00:00", 60), ("13:00:00", 180)])
def test_given_resolved_when_audited_then_bounded_by_reference_and_closure(lifecycle_client, reference, minutes):
    assert lifecycle_client.post(ROOT, json=payload(
        status="RESOLVED", created_at="2026-11-09T09:00:00", resolved_at="2026-11-09T12:00:00",
    )).status_code == 201
    response = lifecycle_client.get(ROOT + "/INC-NEW/sla", params={"reference_time": "2026-11-09T" + reference})
    assert response.status_code == 200
    assert response.json()["elapsed_minutes"] == minutes
    assert response.json()["requires_escalation"] is False


def test_given_unknown_id_or_invalid_reference_when_audited_then_404_or_422(lifecycle_client):
    response = lifecycle_client.get(ROOT + "/MISSING/sla")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "INCIDENT_NOT_FOUND"
    assert lifecycle_client.post(ROOT, json=payload()).status_code == 201
    for reference in ["2026-11-06T16:00:00", "bad-date"]:
        response = lifecycle_client.get(ROOT + "/INC-NEW/sla", params={"reference_time": reference})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_given_same_state_when_created_from_both_interfaces_then_equal(lifecycle_client, lifecycle_cli, lifecycle_environment, runner, tmp_path, monkeypatch):
    values = payload(created_at="2026-11-06T22:00:00Z")
    web = lifecycle_client.post(ROOT, json=values)
    assert web.status_code == 201
    other = tmp_path / "cli-equivalent.db"
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(other))
    cli = runner.invoke(lifecycle_cli, [
        "create", "--title", values["title"], "--text", TEXT,
        "--incident-id", values["incident_id"], "--created-at", values["created_at"],
    ])
    assert cli.exit_code == 0, cli.output
    assert cli.stderr == ""
    assert json.loads(cli.stdout) == web.json()
    assert web.json()["created_at"] == "2026-11-06T22:00:00+00:00"


def test_given_persisted_report_when_cli_sla_then_same_as_api(lifecycle_client, lifecycle_cli, runner):
    assert lifecycle_client.post(ROOT, json=payload()).status_code == 201
    web = lifecycle_client.get(ROOT + "/INC-NEW/sla", params={"reference_time": "2026-11-09T09:00:00"})
    cli = runner.invoke(lifecycle_cli, ["sla", "--incident-id", "INC-NEW", "--reference-time", "2026-11-09T09:00:00"])
    assert cli.exit_code == 0, cli.output
    assert cli.stderr == ""
    assert json.loads(cli.stdout) == web.json()


@pytest.mark.parametrize("arguments", [
    ["create", "--title", "", "--text", TEXT],
    ["create", "--title", "Demo", "--text", " "],
    ["create", "--text", TEXT],
    ["sla", "--incident-id", "MISSING"],
    ["sla", "--incident-id", " "],
])
def test_given_application_error_when_cli_invoked_then_exit_one(lifecycle_cli, lifecycle_environment, runner, arguments):
    result = runner.invoke(lifecycle_cli, arguments)
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr
    assert count_rows(lifecycle_environment) == 0


def test_given_independent_cli_processes_when_create_then_sla_is_persistent(lifecycle_environment):
    command = [sys.executable, "-m", "src.adapters.inbound.cli"]
    first = subprocess.run(command + [
        "create", "--title", "Demo", "--text", TEXT, "--incident-id", "INC-PROCESS",
        "--created-at", "2026-11-06T17:00:00",
    ], env=os.environ.copy(), capture_output=True, encoding="utf-8", timeout=15)
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["incident_id"] == "INC-PROCESS"
    second = subprocess.run(command + [
        "sla", "--incident-id", "INC-PROCESS", "--reference-time", "2026-11-09T09:00:00",
    ], env=os.environ.copy(), capture_output=True, encoding="utf-8", timeout=15)
    assert second.returncode == 0, second.stderr
    assert json.loads(second.stdout)["elapsed_minutes"] == 120


def test_given_legacy_table_when_adapter_opens_then_additive_migration(tmp_path):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as connection:
        connection.execute("""CREATE TABLE incidents (
            incident_id TEXT PRIMARY KEY, title TEXT, component TEXT, severity TEXT,
            status TEXT, created_at TEXT, resolved_at TEXT)""")
        connection.execute("INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?, ?)",
                           ("OLD", "Conservar", "reporting-api", "P2", "OPEN", "2026-11-06T17:00:00", None))
    repository = SQLiteIncidentRepository(str(path))
    try:
        incident = repository.get_incident("OLD")
        assert incident.title == "Conservar"
        assert incident.recommended_team is None
        assert incident.duplicate_group_key is None
        indexes = repository._connection.execute("PRAGMA index_list(incidents)").fetchall()
        assert "idx_incidents_dup_key" in [row["name"] for row in indexes]
    finally:
        repository.close()


def test_given_existing_identity_when_saved_directly_then_no_overwrite(lifecycle_environment):
    repository = SQLiteIncidentRepository(str(lifecycle_environment))
    original = Incident("ID", "Original", "reporting-api", "P2", "OPEN", datetime(2026, 11, 6, 17), duplicate_group_key="key")
    try:
        repository.save_incident(original)
        with pytest.raises(IncidentAlreadyExistsError):
            repository.save_incident(Incident("ID", "Replacement", "reporting-api", "P2", "OPEN", datetime(2026, 11, 6, 17)))
        assert repository.get_incident("ID").title == "Original"
        assert repository.find_open_duplicates("key", "ID") == []
    finally:
        repository.close()


def test_given_resolved_at_future_when_audited_then_no_future_time_leak():
    incident = Incident("HIST", "Demo", "reporting-api", "P2", "RESOLVED",
                        datetime(2026, 11, 9, 8), datetime(2026, 11, 9, 17))
    result = evaluate_sla_status(incident, datetime(2026, 11, 9, 16))
    assert result.elapsed_minutes == 480
    assert result.is_breached is False
    assert result.requires_escalation is False


def test_given_free_identity_when_audited_then_encoded_slashes_work(lifecycle_client):
    identity = "INC/parte-ñ"
    assert lifecycle_client.post(ROOT, json=payload(identity)).status_code == 201
    response = lifecycle_client.get(
        ROOT + "/" + quote(identity, safe="") + "/sla",
        params={"reference_time": "2026-11-09T09:00:00"},
    )
    assert response.status_code == 200
    assert response.json()["incident_id"] == identity


def test_given_failed_commit_when_save_returns_error_then_insert_is_rolled_back(lifecycle_environment):
    """Un lector bloquea el commit, no el INSERT: no debe quedar una escritura pendiente."""
    repository = SQLiteIncidentRepository(str(lifecycle_environment))
    reader = sqlite3.connect(lifecycle_environment)
    try:
        repository._connection.execute("PRAGMA busy_timeout = 0")
        reader.execute("BEGIN")
        reader.execute("SELECT * FROM incidents").fetchall()
        incident = Incident("ROLLBACK", "Demo", "reporting-api", "P2", "OPEN", datetime(2026, 11, 6, 17))
        with pytest.raises(sqlite3.OperationalError):
            repository.save_incident(incident)
        reader.rollback()
        assert repository.get_incident("ROLLBACK") is None
    finally:
        reader.close()
        repository.close()


def test_given_memory_source_when_registered_then_same_app_keeps_the_incident(monkeypatch):
    """Memoria dura durante la aplicación HTTP, aunque no sobreviva a su cierre."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(create_app()) as client:
        assert client.post(ROOT, json=payload()).status_code == 201
        response = client.get(ROOT + "/INC-NEW/sla", params={"reference_time": "2026-11-09T09:00:00"})
        assert response.status_code == 200
        assert response.json()["elapsed_minutes"] == 120
    with TestClient(create_app()) as fresh_client:
        assert fresh_client.get(ROOT + "/INC-NEW/sla").status_code == 404
