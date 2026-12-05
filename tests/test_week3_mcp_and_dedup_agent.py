"""Given/When/Then: MCP comparte los casos de uso y mantiene stdio limpio."""

import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.server.mcpserver.exceptions import ToolError

from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.services import IncidentService
from src.bootstrap import IncidentServiceProvider


class MemorySemanticStore:
    """Doble de recuperación con coseno calculado en Python, sin red."""

    def __init__(self):
        self.rows = {}
        self.searches = 0

    @staticmethod
    def vector(text):
        lower = text.lower()
        return [float(sum(word in lower for word in words)) for words in (
            ("pago", "tarjeta", "compra", "checkout", "502"),
            ("redis", "jwt", "sesion", "pool", "timeout", "memoria"),
            ("certificado", "staging"),
        )]

    def index_incident(self, incident_id, title, raw_text, component, status):
        self.rows[incident_id] = (title, raw_text, component, status, self.vector(title + "\n" + raw_text))

    def search_similar(self, query_text, limit=5, only_open=True, exclude_incident_id=None, min_similarity=0.45):
        from math import sqrt

        from src.domain.models import ACTIVE_INCIDENT_STATUSES, SimilarIncidentMatch

        self.searches += 1
        query = self.vector(query_text)
        matches = []
        for identity, (title, text, component, status, vector) in self.rows.items():
            if identity == exclude_incident_id or (only_open and status not in ACTIVE_INCIDENT_STATUSES):
                continue
            norm = sqrt(sum(x*x for x in query) * sum(x*x for x in vector))
            similarity = sum(a*b for a, b in zip(query, vector)) / norm if norm else 0
            if similarity >= min_similarity:
                matches.append(SimilarIncidentMatch(identity, title, component, status, similarity, text[:240]))
        return sorted(matches, key=lambda x: (-x.similarity_score, x.incident_id))[:limit]


class FakeVerifier:
    def __init__(self, duplicate_of=(), error=None):
        self.ids = list(duplicate_of)
        self.error = error
        self.calls = 0

    def invoke(self, messages):
        self.calls += 1
        if self.error:
            raise self.error
        return {"duplicate_of": self.ids, "rationale": "Comparación controlada de la falla."}


@pytest.mark.parametrize("confirmed", [True, False])
def test_given_similar_candidates_when_graph_verifies_then_distinguishes_duplicates(confirmed):
    from src.adapters.outbound.langgraph_duplicate_detector import (
        HeuristicDuplicateDetector,
        LangGraphDuplicateDetector,
    )

    repository = SQLiteIncidentRepository()
    store = MemorySemanticStore()
    if confirmed:
        store.index_incident("INC-3101", "Error 502 en pagos", "El gateway falla con tarjeta", "payments-gateway", "OPEN")
        title, text = "Fallo al finalizar compra", "No se completan compras con tarjeta en checkout"
    else:
        store.index_incident("INC-3101", "Timeout Redis", "Pool de conexiones Redis saturado", "cache", "OPEN")
        title, text = "Memoria Redis llena", "Redis rechaza tokens JWT por falta de memoria"
    verifier = FakeVerifier(["INC-3101"] if confirmed else [])
    detector = LangGraphDuplicateDetector(store, HeuristicDuplicateDetector(repository), verifier=verifier)
    result = detector.detect_open_duplicates("INC-3102", title, text, "different:key")
    assert result.is_duplicate is confirmed
    assert result.duplicate_of == (["INC-3101"] if confirmed else [])
    assert result.candidate_ids == ["INC-3101"]
    assert verifier.calls == 1
    assert result.strategy == "semantic_llm_verified"
    repository.close()


def test_given_no_candidates_when_graph_runs_then_zero_llm_calls():
    from src.adapters.outbound.langgraph_duplicate_detector import (
        HeuristicDuplicateDetector,
        LangGraphDuplicateDetector,
    )

    repository = SQLiteIncidentRepository()
    verifier = FakeVerifier()
    result = LangGraphDuplicateDetector(MemorySemanticStore(), HeuristicDuplicateDetector(repository), verifier=verifier).detect_open_duplicates("NEW", "Demo", "Texto sin coincidencias", "unknown:key")
    assert result.strategy == "semantic_short_circuit" and not result.is_duplicate
    assert verifier.calls == 0
    repository.close()


@pytest.mark.parametrize("failure", ["store", "llm", "missing_key", "foreign_id"])
def test_given_semantic_failure_when_graph_runs_then_heuristic_fallback(failure, monkeypatch):
    from src.adapters.outbound.langgraph_duplicate_detector import (
        HeuristicDuplicateDetector,
        LangGraphDuplicateDetector,
    )

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    repository = SQLiteIncidentRepository()
    existing = IncidentService(repository).create_incident("Error", "El reporte tarda varios segundos", "INC-OLD")
    store = MemorySemanticStore()
    store.index_incident("INC-OLD", "Pagos", "Fallo de pagos con tarjeta", "payments-gateway", "OPEN")
    if failure == "store":
        store.search_similar = MagicMock(side_effect=RuntimeError("PRIVATE"))
    verifier = None if failure == "missing_key" else FakeVerifier(
        ["INVENTED"] if failure == "foreign_id" else [],
        error=TimeoutError("PRIVATE") if failure == "llm" else None,
    )
    result = LangGraphDuplicateDetector(store, HeuristicDuplicateDetector(repository), verifier=verifier).detect_open_duplicates("NEW", "Pagos", "Fallo de pagos con tarjeta", existing.duplicate_group_key)
    assert result.strategy == "heuristic_fallback"
    assert result.duplicate_of == ["INC-OLD"]
    assert "PRIVATE" not in result.rationale
    repository.close()


def test_given_index_failure_when_registering_then_incident_is_preserved(caplog):
    repository = SQLiteIncidentRepository()
    store = MemorySemanticStore()
    store.index_incident = MagicMock(side_effect=RuntimeError("PRIVATE_KEY"))
    service = IncidentService(repository, semantic_store=store)
    result = service.create_incident("Demo", "Reporte", "INC-SAVED")
    assert result.incident_id == "INC-SAVED"
    assert repository.get_incident("INC-SAVED") is not None
    assert "PRIVATE_KEY" not in caplog.text
    assert caplog.records
    repository.close()


def test_given_optional_ports_when_service_registers_then_detection_and_indexing_are_shared():
    from src.domain.models import DuplicateDetectionResult

    repository = SQLiteIncidentRepository()
    store = MemorySemanticStore()
    detector = MagicMock()
    detector.detect_open_duplicates.return_value = DuplicateDetectionResult(True, ["INC-OTHER"], "test", "Equivalent", ["INC-OTHER"])
    service = IncidentService(repository, semantic_store=store, duplicate_detector=detector)
    result = service.create_incident("Pagos", "Falla de pagos con tarjeta", "INC-PORTS")
    assert result.is_duplicate and result.duplicate_of == ["INC-OTHER"]
    assert "INC-PORTS" in store.rows
    assert service.search_similar_incidents("pagos con tarjeta")[0].incident_id == "INC-PORTS"
    repository.close()


@pytest.mark.parametrize("query,limit", [("", 5), (" ", 5), ("pagos", 0), ("pagos", -1), ("pagos", True)])
def test_given_invalid_search_when_service_called_then_validation(query, limit):
    from src.application.services import ValidationError

    with pytest.raises(ValidationError):
        IncidentService(semantic_store=MemorySemanticStore()).search_similar_incidents(query, limit)


@pytest.fixture
def mcp_tools(monkeypatch):
    from src.adapters.inbound import mcp_server

    repository = SQLiteIncidentRepository()
    service = IncidentService(repository, clock=lambda: datetime(2026, 11, 9, 9))
    monkeypatch.setattr(mcp_server, "_services", IncidentServiceProvider(service))
    monkeypatch.setattr(mcp_server, "_triage_service", service)
    yield mcp_server
    repository.close()


def test_given_existing_use_cases_when_mcp_called_then_same_business_results(mcp_tools):
    # Given los mismos datos deterministas que las interfaces existentes.
    triage = mcp_tools.triage_incident("INC-MCP", "El reporte tarda varios segundos")
    assert triage["severity"] == "P2"
    assert "consistency_ratio" not in triage
    # When se registra y consulta mediante las funciones públicas MCP.
    created = mcp_tools.create_incident("Consulta lenta", "El reporte tarda varios segundos", "INC-MCP", "2026-11-06T17:00:00")
    summary = mcp_tools.get_active_incidents_summary("reporting-api", "2026-11-09T09:00:00")
    sla = mcp_tools.evaluate_incident_sla("INC-MCP", "2026-11-09T09:00:00")
    # Then no se duplican reglas y las fechas son JSON portátil.
    assert created["created_at"] == "2026-11-06T17:00:00-05:00"
    assert summary["total_active"] == 1
    assert summary["reference_time"] == "2026-11-09T09:00:00-05:00"
    assert sla["elapsed_minutes"] == 120
    assert sla["remaining_minutes"] == 360
    assert mcp_tools.check_health() == {"status": "ok", "database": "connected"}
    json.dumps([triage, created, summary, sla])


@pytest.mark.parametrize("name,args,code", [
    ("triage_incident", ("", "Reporte"), "VALIDATION_ERROR"),
    ("create_incident", ("", "Reporte"), "VALIDATION_ERROR"),
    ("get_active_incidents_summary", (" ",), "VALIDATION_ERROR"),
    ("get_active_incidents_summary", (None, "invalid"), "VALIDATION_ERROR"),
    ("evaluate_incident_sla", ("INC-ABSENT",), "INCIDENT_NOT_FOUND"),
])
def test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error(mcp_tools, name, args, code):
    with pytest.raises(ToolError, match=code):
        getattr(mcp_tools, name)(*args)


def test_given_existing_identity_when_mcp_create_then_conflict_preserves_original(mcp_tools):
    mcp_tools.create_incident("Original", "Reporte", "INC-SAME")
    with pytest.raises(ToolError, match="INCIDENT_ALREADY_EXISTS"):
        mcp_tools.create_incident("Replacement", "Reporte", "INC-SAME")
    assert mcp_tools.get_active_incidents_summary()["incidents"][0]["title"] == "Original"


def test_given_private_infrastructure_error_when_mcp_called_then_sanitized_without_stdout(mcp_tools, monkeypatch, capsys, caplog):
    failed = MagicMock()
    failed.get.side_effect = RuntimeError("postgresql://user:PRIVATE_SECRET@host/db")
    failed.check_health.return_value = False
    monkeypatch.setattr(mcp_tools, "_services", failed)
    with pytest.raises(ToolError, match="INTERNAL_ERROR") as error:
        mcp_tools.create_incident("Demo", "Reporte")
    assert "PRIVATE_SECRET" not in str(error.value) + caplog.text
    assert mcp_tools.check_health() == {"status": "error", "database": "unavailable"}
    assert capsys.readouterr().out == ""


def test_given_mcp_server_when_discovered_then_six_tools_have_complete_contracts(mcp_tools):
    expected = {"triage_incident", "create_incident", "get_active_incidents_summary", "evaluate_incident_sla", "check_health", "search_similar_incidents"}

    async def exercise():
        async with Client(mcp_tools.mcp) as client:
            result = await client.list_tools()
            assert {tool.name for tool in result.tools} == expected
            for tool in result.tools:
                assert "Returns:" in tool.description and "Errors:" in tool.description
                assert len(tool.description.splitlines()) > 5
                assert "Args:" in tool.description
            call = await client.call_tool("triage_incident", {"incident_id": "INC-PROTOCOL", "raw_text": "Reporte"})
            assert call.is_error is False
            assert call.structured_content["incident_id"] == "INC-PROTOCOL"
            error = await client.call_tool("create_incident", {"title": "", "raw_text": "Reporte"})
            assert error.is_error is True

    asyncio.run(exercise())


def test_given_semantic_store_when_mcp_searches_then_serializable_matches(mcp_tools, monkeypatch):
    repository = SQLiteIncidentRepository()
    store = MemorySemanticStore()
    service = IncidentService(repository, semantic_store=store)
    monkeypatch.setattr(mcp_tools, "_services", IncidentServiceProvider(service))
    mcp_tools.create_incident("Pagos", "Fallo de pagos con tarjeta", "INC-SEARCH")
    direct = mcp_tools.search_similar_incidents("pagos tarjeta")
    assert direct[0]["incident_id"] == "INC-SEARCH"
    assert isinstance(direct[0]["similarity_score"], float)
    json.dumps(direct)

    async def exercise():
        async with Client(mcp_tools.mcp) as client:
            result = await client.call_tool("search_similar_incidents", {"query": "pagos tarjeta"})
            assert not result.is_error
            assert result.structured_content["result"] == direct

    asyncio.run(exercise())
    repository.close()


def test_given_no_semantic_store_when_mcp_searches_then_unavailable(mcp_tools):
    with pytest.raises(ToolError, match="SEMANTIC_SEARCH_UNAVAILABLE"):
        mcp_tools.search_similar_incidents("pagos")


@pytest.mark.parametrize("mode", ["sqlite", "postgres_no_key", "postgres_key", "postgres_store_failed"])
def test_given_runtime_configuration_when_factory_builds_then_optional_semantics(mode, monkeypatch, caplog):
    from src.adapters.outbound.factory import create_incident_service
    from src.application.services import SemanticSearchUnavailableError
    from src.domain.triage_classifier import RuleBasedTriageClassifier

    monkeypatch.setattr("src.adapters.outbound.factory.create_triage_classifier", lambda store: RuleBasedTriageClassifier())

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    if mode in ("postgres_key", "postgres_store_failed", "sqlite"):
        monkeypatch.setenv("GEMINI_API_KEY", "fake-offline-key")
    store = MemorySemanticStore()
    constructor = MagicMock(return_value=store)
    if mode == "postgres_store_failed":
        constructor.side_effect = RuntimeError("PRIVATE_CREDENTIAL")
    monkeypatch.setattr("src.adapters.outbound.pgvector_semantic_store.PgVectorIncidentSemanticStore", constructor)
    repository = SQLiteIncidentRepository()
    url = "sqlite:///:memory:" if mode == "sqlite" else "postgresql://fake"
    service = create_incident_service(repository=repository, database_url=url)
    created = service.create_incident("Pagos", "Fallo de pagos con tarjeta", "INC-FACTORY")
    assert created.incident_id == "INC-FACTORY"
    if mode == "postgres_key":
        assert service.search_similar_incidents("pagos")[0].incident_id == "INC-FACTORY"
    else:
        with pytest.raises(SemanticSearchUnavailableError):
            service.search_similar_incidents("pagos")
    if mode in ("sqlite", "postgres_no_key"):
        constructor.assert_not_called()
    assert "PRIVATE_CREDENTIAL" not in caplog.text
    repository.close()


def test_given_stdio_server_when_real_client_calls_then_protocol_and_persistence_work(tmp_path):
    # Given un proceso real, sin Gemini ni servidor de base de datos.
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.adapters.inbound.mcp_server"],
        cwd=Path(__file__).resolve().parents[1],
        env=dict(os.environ, DATABASE_URL="sqlite:///" + str(tmp_path / "mcp.db")),
    )

    async def exercise():
        async with Client(parameters, read_timeout_seconds=15) as client:
            tools = await client.list_tools()
            assert len(tools.tools) == 6
            created = await client.call_tool("create_incident", {"incident_id": "INC-STDIO", "title": "Demo", "raw_text": "Reporte", "created_at": "2026-11-06T17:00:00"})
            assert not created.is_error
            summary = await client.call_tool("get_active_incidents_summary", {"reference_time": "2026-11-09T09:00:00"})
            assert summary.structured_content["total_active"] == 1
            health = await client.call_tool("check_health", {})
            assert health.structured_content == {"status": "ok", "database": "connected"}

    asyncio.run(exercise())
