"""Aceptación BDD del resumen de activos: datos sintéticos, sin HTTP externo."""

import json
import sqlite3
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from src.adapters.inbound.api.app import create_app
from src.adapters.inbound.cli import create_cli
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.ports import IncidentRepositoryPort
from src.application.services import IncidentService
from src.domain.models import Incident
from src.domain.sla_calculator import evaluate_sla_status

REFERENCE = "2026-11-09T09:00:00"
PATH = "/api/v1/incidents/summary"


def both(client, runner, cli, reference=REFERENCE, component=None):
    params = {"reference_time": reference}
    args = ["summary", "--reference-time", reference, "--json"]
    if component is not None:
        params["component"] = component
        args.extend(["--component", component])
    response = client.get(PATH, params=params)
    result = runner.invoke(cli, args)
    assert response.status_code == 200, response.text
    assert result.exit_code == 0, result.output
    assert result.stderr == ""
    assert json.loads(result.stdout) == response.json()
    return response.json()


def test_given_all_states_when_summary_then_only_active_sorted(summary_client, runner, summary_cli):
    result = both(summary_client, runner, summary_cli)
    assert [item["incident_id"] for item in result["incidents"]] == ["INC-A", "INC-B", "INC-C"]
    assert result["total_active"] == 3
    assert result["breached_count"] == 1
    assert result["reference_time"] == "2026-11-09T09:00:00-05:00"
    assert result["incidents"][1]["is_breached"] is True
    assert result["incidents"][1]["remaining_minutes"] == -60


def test_given_friday_p2_when_monday_query_then_120_business_minutes(summary_client, runner, summary_cli):
    item = both(summary_client, runner, summary_cli, component="reporting-api")["incidents"][0]
    assert item == {
        "incident_id": "INC-A", "title": "Consulta lenta", "component": "reporting-api",
        "severity": "P2", "status": "OPEN", "elapsed_minutes": 120,
        "allowed_minutes": 480, "remaining_minutes": 360,
        "is_breached": False, "requires_escalation": False,
    }


@pytest.mark.parametrize("component,expected", [
    ("payments-gateway", ["INC-B"]), ("  reporting-api  ", ["INC-A"]),
    ("unknown", []), ("REPORTING-API", []), ("' OR 1=1 --", []),
])
def test_given_component_when_filtered_then_exact_matches(summary_client, runner, summary_cli, component, expected):
    result = both(summary_client, runner, summary_cli, component=component)
    assert [item["incident_id"] for item in result["incidents"]] == expected
    assert result["total_active"] == len(expected)
    assert result["breached_count"] == int(component == "payments-gateway")


@pytest.mark.parametrize("reference", [REFERENCE, REFERENCE + "-05:00", "2026-11-09T14:00:00Z"])
def test_given_equivalent_reference_when_queried_then_same_instant(summary_client, runner, summary_cli, reference):
    result = both(summary_client, runner, summary_cli, reference=reference)
    assert result["incidents"][0]["elapsed_minutes"] == 120
    assert result["reference_time"] == "2026-11-09T09:00:00-05:00"


@pytest.mark.parametrize("field,value,option", [
    ("component", " \t", "--component"),
    ("reference_time", "invalid", "--reference-time"),
    ("reference_time", "2026-11-09", "--reference-time"),
    ("reference_time", "2026-11-06T16:00:00", "--reference-time"),
])
def test_given_invalid_query_when_requested_then_no_partial_result(summary_client, runner, summary_cli, field, value, option):
    response = summary_client.get(PATH, params={field: value})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert field in [detail["field"] for detail in response.json()["error"]["details"]]
    result = runner.invoke(summary_cli, ["summary", option, value, "--json"])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr


def test_given_early_reference_when_component_excludes_future_records_then_valid(summary_client, runner, summary_cli):
    result = both(summary_client, runner, summary_cli, reference="2026-11-06T18:00:00", component="reporting-api")
    assert result["incidents"][0]["elapsed_minutes"] == 60


def test_given_no_records_when_summary_then_successful_empty_result(monkeypatch, runner):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(create_app()) as client:
        result = both(client, runner, create_cli())
    assert result == {
        "reference_time": "2026-11-09T09:00:00-05:00",
        "total_active": 0, "breached_count": 0, "incidents": [],
    }


def test_given_human_output_when_summary_then_totals_and_identifiers(runner, summary_cli):
    result = runner.invoke(summary_cli, ["summary", "--reference-time", REFERENCE])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert "total_active: 3" in result.stdout
    assert "breached_count: 1" in result.stdout
    assert "INC-A" in result.stdout and "INC-B" in result.stdout
    assert "INC-D" not in result.stdout


def test_given_repository_failure_when_queried_then_safe_error(runner):
    class BrokenRepository:
        def list_active_incidents(self, component_filter=None):
            raise RuntimeError("PRIVATE-DATABASE-DETAIL")

    service = IncidentService(BrokenRepository())
    with TestClient(create_app(service), raise_server_exceptions=False) as client:
        response = client.get(PATH, params={"reference_time": REFERENCE})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "PRIVATE-DATABASE-DETAIL" not in response.text
    result = runner.invoke(create_cli(service), ["summary", "--reference-time", REFERENCE, "--json"])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert "PRIVATE-DATABASE-DETAIL" not in result.output


def test_given_unsupported_database_when_triage_then_still_independent(monkeypatch, runner, report):
    monkeypatch.setenv("DATABASE_URL", "unconfigured://private")
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        assert client.post("/triage", json=report).status_code == 200
        assert client.post("/api/v1/incidents/triage", json=report).status_code == 200
        assert client.get(PATH).status_code == 500
    cli = create_cli()
    assert runner.invoke(cli, ["triage", "--incident-id", "I", "--text", "xyz"]).exit_code == 0
    failure = runner.invoke(cli, ["summary", "--json"])
    assert failure.exit_code == 1
    assert failure.stdout == ""


def test_given_sqlite_adapter_when_listed_then_one_select_and_protocol(summary_database):
    repository = SQLiteIncidentRepository(str(summary_database))
    assert isinstance(repository, IncidentRepositoryPort)
    statements = []
    repository._connection.set_trace_callback(statements.append)
    try:
        items = repository.list_active_incidents("reporting-api")
        assert [item.incident_id for item in items] == ["INC-A"]
        assert len([sql for sql in statements if sql.lstrip().upper().startswith("SELECT")]) == 1
    finally:
        repository.close()


def test_given_summary_when_completed_then_records_are_unchanged(summary_client, summary_environment):
    with sqlite3.connect(summary_environment) as connection:
        before = connection.execute("SELECT * FROM incidents ORDER BY incident_id").fetchall()
    assert summary_client.get(PATH, params={"reference_time": REFERENCE}).status_code == 200
    with sqlite3.connect(summary_environment) as connection:
        after = connection.execute("SELECT * FROM incidents ORDER BY incident_id").fetchall()
    assert before == after


def test_given_no_reference_when_queried_then_clock_read_once(summary_database):
    calls = []

    def clock():
        calls.append(1)
        return datetime(2026, 11, 9, 9)

    repository = SQLiteIncidentRepository(str(summary_database))
    try:
        result = IncidentService(repository, clock=clock).get_active_incidents_summary()
        assert calls == [1]
        assert result.reference_time.isoformat() == "2026-11-09T09:00:00-05:00"
        assert result.incidents[0].elapsed_minutes == 120
    finally:
        repository.close()


def test_given_naive_creation_when_utc_reference_then_colombia_calendar():
    incident = Incident("TZ", "demo", "reporting-api", "P2", "OPEN", datetime(2026, 11, 6, 17))
    assert evaluate_sla_status(incident, datetime(2026, 11, 9, 14, tzinfo=timezone.utc)).elapsed_minutes == 120


def test_given_allowed_origin_when_summary_then_cors_get_is_supported(summary_environment):
    with TestClient(create_app(cors_origins=["http://localhost:5173"])) as client:
        response = client.options(PATH, headers={
            "Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET",
        })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
