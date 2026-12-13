"""Aceptación de los 13 escenarios de specs/001-triage-endpoint-manual.md."""

import ast
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.adapters.inbound.api.app import create_app
from src.adapters.inbound.cli import create_cli
from src.application.services import ValidationError

FIELDS = {
    "incident_id", "severity", "component", "rationale",
    "recommended_team", "duplicate_group_key",
    "strategy", "similar_incident_ids",
}


def classify_both(client, runner, cli, payload):
    response = client.post("/triage", json=payload)
    result = runner.invoke(cli, [
        "triage", "--incident-id", payload["incident_id"],
        "--text", payload["raw_text"], "--json",
    ])
    assert response.status_code == 200
    assert result.exit_code == 0, result.output
    assert result.stderr == ""
    assert response.json() == json.loads(result.stdout)
    assert set(response.json()) == FIELDS
    return response.json()


def test_given_payments_outage_when_classified_then_interfaces_match(client, runner, cli, report):
    """Escenario: clasificación y paridad."""
    result = classify_both(client, runner, cli, report)
    assert result == {
        "incident_id": "INC-1001",
        "severity": "P0",
        "component": "payments-gateway",
        "rationale": "HTTP 502 en cobros con evidencia de interrupción compartida: P0.",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": "payments-gateway:http-502-payments",
        "strategy": "heuristic", "similar_incident_ids": [],
    }


def test_given_canonical_reports_when_migrated_then_baseline_is_preserved(client, runner, cli, baseline):
    """Escenario: regresión del motor; todas las expectativas son previas a la migración."""
    for case in baseline:
        actual = classify_both(client, runner, cli, case["input"])
        assert {key: actual[key] for key in case["expected"]} == case["expected"]
        assert actual["strategy"] == "heuristic" and actual["similar_incident_ids"] == []


def test_given_unknown_report_when_classified_then_provisional_success(client, runner, cli):
    """Escenario: evidencia desconocida."""
    payload = {"incident_id": "  libre  ", "raw_text": "xyz"}
    result = classify_both(client, runner, cli, payload)
    assert result["incident_id"] == "  libre  "
    assert result["severity"] == "P2"
    assert result["duplicate_group_key"] == "reporting-api:needs-review-3608bca1e4"
    assert "provisional" in result["rationale"]


def test_given_equivalent_text_when_normalized_then_same_result(client, runner, cli):
    """Escenario: normalización."""
    results = [
        classify_both(client, runner, cli, {"incident_id": "N", "raw_text": text})
        for text in ["Cambiar el color del botón", "CAMBIAR  EL COLOR\nDEL BOTON"]
    ]
    assert results[0] == results[1]
    assert results[0]["severity"] == "P3"


def test_given_overlapping_signals_when_classified_then_security_wins(client, runner, cli):
    """Escenario: señales superpuestas."""
    result = classify_both(client, runner, cli, {
        "incident_id": "S", "raw_text": "El botón de color permite visualizar datos de otra empresa con company_id.",
    })
    assert result["severity"] == "P0"
    assert result["recommended_team"] == "Security-IAM"


@pytest.mark.parametrize("percentage,severity", [(90, "P2"), (91, "P1")])
def test_given_pool_usage_when_threshold_checked_then_strictly_above_90(client, runner, cli, percentage, severity):
    """Escenario: umbral de BD."""
    result = classify_both(client, runner, cli, {
        "incident_id": "DB", "raw_text": f"PostgreSQL pool de conexiones al {percentage}% con timeouts.",
    })
    assert result["severity"] == severity


@pytest.mark.parametrize("field,limit", [("incident_id", 128), ("raw_text", 10_000)])
def test_given_cli_length_boundary_when_classified_then_exact_limit_allowed(runner, cli, report, field, limit):
    """CLI conserva el límite compartido, incluso más allá del techo HTTP."""
    report[field] = "ñ" * limit
    result = runner.invoke(cli, ["triage", "--incident-id", report["incident_id"], "--text", report["raw_text"], "--json"])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["incident_id"] == report["incident_id"]
    report[field] += "ñ"
    result = runner.invoke(cli, ["triage", "--incident-id", report["incident_id"], "--text", report["raw_text"]])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert field in result.stderr


@pytest.mark.parametrize("field,limit", [("incident_id", 64), ("raw_text", 4000)])
def test_given_http_length_boundary_when_classified_then_exact_limit_allowed(client, report, field, limit):
    """HTTP cuenta caracteres Unicode y aplica límites propios de transporte."""
    report[field] = "ñ" * limit
    assert client.post("/triage", json=report).status_code == 200
    report[field] += "ñ"
    assert client.post("/triage", json=report).status_code == 422


@pytest.mark.parametrize("field", ["incident_id", "raw_text"])
@pytest.mark.parametrize("value", ["", " \t\n", None, 123, True, [], {}])
def test_given_invalid_field_when_submitted_then_validation_error(client, runner, cli, report, field, value):
    """Escenario: entrada inválida; CLI solo puede representar valores de texto."""
    report[field] = value
    response = client.post("/triage", json=report)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert field in [detail["field"] for detail in response.json()["error"]["details"]]
    if isinstance(value, str):
        result = runner.invoke(cli, ["triage", "--incident-id", report["incident_id"], "--text", report["raw_text"]])
        assert result.exit_code == 1
        assert result.stdout == ""
        assert result.stderr


@pytest.mark.parametrize("field", ["incident_id", "raw_text"])
def test_given_missing_field_when_submitted_then_validation_error(client, report, field):
    payload = {key: value for key, value in report.items() if key != field}
    assert client.post("/triage", json=payload).status_code == 422


def test_given_extra_field_when_submitted_then_rejected(client, runner, cli, report):
    assert client.post("/triage", json={**report, "extra": "x"}).status_code == 422
    result = runner.invoke(cli, ["triage", "--incident-id", "I", "--text", "x", "--extra", "x"])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr


@pytest.mark.parametrize("body", ["", "{", "[]", '"text"', "123", "null", "true"])
def test_given_invalid_http_body_when_submitted_then_stable_error(client, body):
    """Escenario: cuerpo HTTP inválido."""
    response = client.post("/triage", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert set(response.json()["error"]) == {"code", "message", "details"}


def test_given_multiline_stdin_when_classified_then_same_result(client, runner, cli, report):
    """Escenario: entrada estándar y selección exclusiva de fuente."""
    report["raw_text"] += "\nNo pueden cobrar.\n"
    expected = classify_both(client, runner, cli, report)
    result = runner.invoke(cli, ["triage", "--incident-id", report["incident_id"], "--stdin", "--json"], input=report["raw_text"])
    assert result.exit_code == 0
    assert json.loads(result.stdout) == expected
    for options, stdin_text in [([], None), (["--text", "x", "--stdin"], "x"), (["--stdin"], "")]:
        invalid = runner.invoke(cli, ["triage", "--incident-id", "I", *options], input=stdin_text)
        assert invalid.exit_code == (1 if options == ["--stdin"] else 2)
        assert invalid.stdout == ""
        assert invalid.stderr


def test_given_no_infrastructure_when_repeated_then_no_persistence(client, runner, cli, report, monkeypatch, tmp_path):
    """Escenario: sin persistencia; bloquea explícitamente el acceso a SQLite y HTTP."""
    import sqlite3

    import httpx

    def forbidden(*args, **kwargs):
        raise AssertionError("No debe acceder a infraestructura")

    monkeypatch.setattr(sqlite3, "connect", forbidden)
    monkeypatch.chdir(tmp_path)
    first = classify_both(client, runner, cli, report)
    assert classify_both(client, runner, cli, report) == first
    monkeypatch.setattr(httpx.Client, "request", forbidden)
    result = runner.invoke(cli, ["triage", "--incident-id", "I", "--text", "xyz", "--json"])
    assert result.exit_code == 0
    assert list(tmp_path.iterdir()) == []


def test_given_service_failure_when_invoked_then_safe_errors(runner, report):
    """Escenario: fallo inesperado en ambos adaptadores."""
    class BrokenService:
        def triage_incident(self, incident_id, raw_text):
            raise RuntimeError("SECRET-DETAIL")

    with TestClient(
        create_app(BrokenService(), cors_origins=["http://localhost:5173"]),
        raise_server_exceptions=False,
    ) as client:
        response = client.post("/triage", json=report, headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 500
    assert response.json() == {"error": {
        "code": "INTERNAL_ERROR", "message": "Error interno inesperado al procesar la solicitud.", "details": [],
    }}
    assert "SECRET-DETAIL" not in response.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    result = runner.invoke(create_cli(BrokenService()), ["triage", "--incident-id", "I", "--text", "xyz"])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Error interno" in result.stderr
    assert "SECRET-DETAIL" not in result.output


def test_given_explicit_origins_when_preflight_then_only_configured_allowed(monkeypatch):
    """Escenario: CORS configurable, sin comodines."""
    monkeypatch.setenv("INCIDENTOPS_CORS_ORIGINS", "http://localhost:5173")
    with TestClient(create_app()) as client:
        for origin, allowed in [("http://localhost:5173", True), ("http://untrusted.test", False)]:
            response = client.options("/triage", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            })
            assert (response.headers.get("access-control-allow-origin") == origin) is allowed
    monkeypatch.setenv("INCIDENTOPS_CORS_ORIGINS", "*")
    with pytest.raises(ValueError):
        create_app()


def test_given_human_output_when_classified_then_all_fields_visible(runner, cli, report):
    result = runner.invoke(cli, ["triage", "--incident-id", report["incident_id"], "--text", report["raw_text"]])
    assert result.exit_code == 0
    assert result.stderr == ""
    for field in FIELDS:
        assert f"{field}: " in result.stdout


@pytest.mark.parametrize("field,value", [("incident_id", None), ("raw_text", 3), ("raw_text", " " * 5)])
def test_given_direct_service_call_when_invalid_then_application_error(service, report, field, value):
    report[field] = value
    with pytest.raises(ValidationError) as exc:
        service.triage_incident(**report)
    assert exc.value.details[0]["field"] == field


def test_given_legacy_imports_when_used_then_same_domain_types_and_sla():
    from src.domain.models import Incident as DomainIncident
    from src.domain.sla_calculator import evaluate_sla_status as domain_evaluate
    from src.models import Incident
    from src.sla_calculator import evaluate_sla_status

    assert Incident is DomainIncident
    assert evaluate_sla_status is domain_evaluate
    incident = Incident("SLA", "demo", "reporting-api", "P2", "OPEN", datetime(2026, 11, 6, 17))
    assert evaluate_sla_status(incident, datetime(2026, 11, 9, 9)).elapsed_minutes == 120


def test_given_hexagonal_core_when_imports_inspected_then_no_external_dependencies():
    root = Path(__file__).resolve().parents[1]
    for package in ["domain", "application"]:
        for path in (root / "src" / package).glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                imports = [alias.name for alias in node.names] if isinstance(node, ast.Import) else (
                    [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
                )
                for name in imports:
                    assert not name.startswith(("fastapi", "pydantic", "typer", "sqlite3", "src.adapters"))
                    if package == "domain":
                        assert not name.startswith("src.application")


def test_given_nested_domain_when_audited_then_real_definitions_found():
    from src.context_audit import collect_lsp_semantic_context

    context = collect_lsp_semantic_context("classify_incident_report")
    assert "src/domain/triage_rules.py" in context.replace("\\", "/")
    assert "def classify_incident_report" in context


def test_given_unicode_id_when_cli_output_redirected_then_json_preserves_it():
    """El JSON funciona fuera de CliRunner y con salida de Windows no UTF-8."""
    result = subprocess.run(
        [sys.executable, "-m", "src.adapters.inbound.cli", "triage",
         "--incident-id", "漢字-ñ", "--text", "xyz", "--json"],
        capture_output=True, encoding="ascii", timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["incident_id"] == "漢字-ñ"
