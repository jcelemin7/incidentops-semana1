"""Casos límite de negocio con expectativas calculadas independientemente."""

from datetime import datetime, timedelta

import pytest

from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.services import (
    IncidentNotFoundError,
    IncidentService,
    SemanticSearchUnavailableError,
    ValidationError,
)
from src.domain.models import Incident, SimilarIncidentMatch
from src.domain.sla_calculator import evaluate_sla_status
from src.domain.triage_rules import classify_incident_report


@pytest.mark.parametrize("severity,minutes", [("P0", 960), ("P1", 960), ("P2", 0), ("P3", 0)])
def test_given_friday_close_when_reference_saturday_then_calendar_matches(severity, minutes):
    created = datetime.fromisoformat("2026-12-11T18:00:00-05:00")
    incident = Incident("EDGE", "Demo", "reporting-api", severity, "OPEN", created)
    result = evaluate_sla_status(incident, created + timedelta(hours=16))
    assert result.elapsed_minutes == minutes
    assert result.is_breached is (severity in {"P0", "P1"})


@pytest.mark.parametrize("seconds,escalates,breached", [(2699, False, False), (2700, True, False), (3600, True, False), (3601, True, True)])
def test_given_p0_when_crossing_exact_sla_boundaries_then_flags_match(seconds, escalates, breached):
    created = datetime.fromisoformat("2026-12-12T08:00:00-05:00")
    incident = Incident("EDGE", "Demo", "payments-gateway", "P0", "OPEN", created)
    result = evaluate_sla_status(incident, created + timedelta(seconds=seconds))
    assert result.requires_escalation is escalates
    assert result.is_breached is breached
    assert result.elapsed_minutes == seconds // 60


@pytest.mark.parametrize("text,severity,component,symptom", [
    ("Company_id permite visualizar facturas de otra empresa aunque el botón tiene otro color", "P0", "reporting-api", "cross-tenant-exposure"),
    ("Todas las transacciones de pago devuelven HTTP 502", "P0", "payments-gateway", "http-502-payments"),
    ("PostgreSQL usa el pool de conexiones al 90,1% con timeouts", "P1", "database-cluster", "connection-pool-exhaustion"),
    ("PostgreSQL usa el pool de conexiones al 90% con timeouts", "P2", "reporting-api", None),
    ("Rotación del certificado TLS en preproducción", "P3", "infra-certificates", "certificate-rotation"),
    ("Cambiar color visual del botón", "P3", "frontend-ui", "cosmetic-change"),
    ("Mi cuenta está bloqueada", "P2", "auth-identity", "individual-account-lockout"),
    ("Un pago devuelve 502", "P2", "payments-gateway", "http-502-payments-unconfirmed"),
    ("La consulta tarda segundos con 10000 registros", "P2", "reporting-api", "slow-list-10k"),
    ("La exportación Excel es lenta pero descarga", "P2", "reporting-api", "slow-export"),
    ("La respuesta tiene latencia", "P2", "reporting-api", "slow-response"),
    ("Falla el generador de etiquetas SVG", "P2", "reporting-api", None),
])
def test_given_rule_evidence_when_classified_then_specific_route_matches(text, severity, component, symptom):
    result = classify_incident_report("EDGE", text)
    assert (result.severity, result.component) == (severity, component)
    assert result.duplicate_group_key.startswith(component + ":")
    if symptom is not None:
        assert result.duplicate_group_key == component + ":" + symptom
    else:
        assert result.duplicate_group_key.startswith(component + ":needs-review-")


def test_given_missing_repository_when_use_case_called_then_current_contract_raises():
    service = IncidentService()
    with pytest.raises(RuntimeError, match="repositorio"):
        service.get_active_incidents_summary()
    assert service.check_health() is False


def test_given_missing_identity_when_sla_requested_then_not_found():
    repository = SQLiteIncidentRepository()
    try:
        with pytest.raises(IncidentNotFoundError):
            IncidentService(repository).evaluate_incident_sla("MISSING", "2026-12-12T12:00:00-05:00")
    finally:
        repository.close()


@pytest.mark.parametrize("status,resolved", [("UNKNOWN", None), ("OPEN", "2026-12-12T12:00:00-05:00"), ("RESOLVED", None)])
def test_given_incoherent_status_when_validating_create_then_field_error(status, resolved):
    with pytest.raises(ValidationError) as error:
        IncidentService().validate_create_input("Demo", "Reporte", "EDGE", "2026-12-12T12:00:00-05:00", status, resolved)
    assert any(item["field"] in {"status", "resolved_at"} for item in error.value.details)


def test_given_real_repository_when_duplicate_created_then_both_rows_remain():
    repository = SQLiteIncidentRepository()
    service = IncidentService(repository)
    try:
        service.create_incident("Primero", "Todas las transacciones de pago devuelven 502", "FIRST")
        result = service.create_incident("Segundo", "Todas las transacciones de pago devuelven 502", "SECOND")
        assert result.is_duplicate is True
        assert result.duplicate_of == ["FIRST"]
        assert repository.get_incident("FIRST").title == "Primero"
        assert repository.get_incident("SECOND").title == "Segundo"
    finally:
        repository.close()


def test_given_search_port_when_querying_then_filters_and_result_preserved():
    calls = []
    match = SimilarIncidentMatch("MATCH", "Demo", "reporting-api", "OPEN", 0.8, "Contenido")

    class Store:
        def search_similar(self, query, **kwargs):
            calls.append((query, kwargs))
            return [match]

    service = IncidentService(semantic_store=Store())
    assert service.search_similar_incidents("Consulta", 2, False) == [match]
    assert calls == [("Consulta", {"limit": 2, "only_open": False})]
    with pytest.raises(ValidationError) as error:
        service.search_similar_incidents("Consulta", True)
    assert error.value.details[0]["field"] == "limit"
    assert len(calls) == 1


def test_given_failed_search_when_querying_then_private_error_is_hidden():
    class Store:
        def search_similar(self, *_args, **_kwargs):
            raise RuntimeError("PRIVATE_CREDENTIAL")

    with pytest.raises(SemanticSearchUnavailableError) as error:
        IncidentService(semantic_store=Store()).search_similar_incidents("Consulta")
    assert "PRIVATE_CREDENTIAL" not in str(error.value)


@pytest.mark.parametrize("severity,status,resolved,offset,reason", [
    ("PX", "OPEN", None, 60, "Severidad"),
    ("P0", "RESOLVED", None, 60, "estado"),
    ("P0", "OPEN", 30, 60, "estado"),
    ("P0", "RESOLVED", -1, 60, "resolución"),
    ("P0", "OPEN", None, -1, "referencia"),
])
def test_given_invalid_domain_sla_state_when_evaluated_then_rejected(severity, status, resolved, offset, reason):
    created = datetime.fromisoformat("2026-12-12T12:00:00-05:00")
    incident = Incident("EDGE", "Demo", "payments-gateway", severity, status, created, None if resolved is None else created + timedelta(minutes=resolved))
    with pytest.raises(ValueError, match=reason):
        evaluate_sla_status(incident, created + timedelta(minutes=offset))


@pytest.mark.parametrize("created", [42, "2026-12-12"])
def test_given_invalid_creation_timestamp_when_validating_then_field_is_identified(created):
    with pytest.raises(ValidationError) as error:
        IncidentService().validate_create_input("Demo", "Reporte", "EDGE", created)
    assert error.value.details[0]["field"] == "created_at"


def test_given_empty_domain_input_when_classified_then_rejected():
    with pytest.raises(ValueError, match="no vacíos"):
        classify_incident_report("EDGE", " ")
