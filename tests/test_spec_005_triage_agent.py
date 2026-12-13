"""Aceptación offline de clasificación, contexto, respaldo y paridad."""

import asyncio
import json
from dataclasses import asdict, replace
from unittest.mock import MagicMock
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError
from typer.testing import CliRunner

from src.adapters.inbound.api.app import create_app
from src.adapters.inbound.cli import create_cli
from src.adapters.outbound.langgraph_triage_agent import LangGraphTriageAgent
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.ports import TriageClassifierPort
from src.application.services import IncidentService, ValidationError
from src.bootstrap import IncidentServiceProvider
from src.domain.models import SimilarIncidentMatch
from src.domain.triage_classifier import RuleBasedTriageClassifier


class FakeModel:
    """Modelo controlado sin llamadas a proveedores."""

    def __init__(self, answer=None, error=None):
        self.answer = answer or verdict()
        self.error = error
        self.messages = []

    def invoke(self, messages):
        self.messages.append(messages)
        if self.error:
            raise self.error
        return self.answer


class MemoryHistory:
    """Historial controlado que registra los parámetros del puerto."""

    def __init__(self, matches=(), error=None):
        self.matches = list(matches)
        self.error = error
        self.calls = []
        self.indexed = []

    def search_similar(self, query_text, **kwargs):
        self.calls.append((query_text, kwargs))
        if self.error:
            raise self.error
        return self.matches

    def index_incident(self, *values):
        self.indexed.append(values)


def verdict(**updates):
    return dict(severity="P0", component="payments-gateway",
                recommended_team="Backend-Core", rationale="Caída global de cobros.",
                duplicate_group_key="payments-gateway:http-502-payments", **updates)


def match(identity="INC-HISTORY", status="OPEN", score=0.9):
    return SimilarIncidentMatch(identity, "Pagos", "payments-gateway", status, score, "Cobros caídos")


@pytest.mark.parametrize("answer,expected", [
    (None, ("P0", "payments-gateway", "Backend-Core")),
    ({"severity": "P2", "component": "auth-identity", "recommended_team": "Security-IAM",
      "rationale": "Una cuenta personal bloqueada.", "duplicate_group_key": "auth-identity:individual-account-lockout"},
     ("P2", "auth-identity", "Security-IAM")),
    ({"severity": "P0", "component": "reporting-api", "recommended_team": "Security-IAM",
      "rationale": "Exposición entre empresas.", "duplicate_group_key": "reporting-api:cross-tenant-exposure"},
     ("P0", "reporting-api", "Security-IAM")),
])
def test_given_known_impact_when_agent_classifies_then_valid_result(answer, expected):
    text = {
        "payments-gateway": "Los usuarios no logran finalizar compras con tarjeta; toda la facturación está caída.",
        "auth-identity": "Mi usuario personal quedó bloqueado tras 3 intentos y necesito entrar hoy.",
        "reporting-api": "Al cambiar tenant_id se muestran documentos financieros de otras empresas.",
    }[expected[1]]
    model = FakeModel(answer)
    agent = LangGraphTriageAgent(model=model)
    assert isinstance(agent, TriageClassifierPort)
    result = agent.classify("INC-NEW", text)
    assert (result.severity, result.component, result.recommended_team) == expected
    assert result.strategy == "langgraph_agent" and result.incident_id == "INC-NEW"
    assert len(model.messages) == 1
    assert ElementTree.fromstring(json.loads(model.messages[0][1][1])["raw_text"]).text == text


def test_given_history_when_classified_then_retrieves_resolved_and_bounds_references():
    store = MemoryHistory([match("INC-NEW"), match("A", "RESOLVED"), match("A"), match("LOW", score=0.2), match("B"), match("C"), match("D")])
    model = FakeModel()
    result = LangGraphTriageAgent(store, model=model).classify("INC-NEW", "Checkout sin cobros")
    assert result.similar_incident_ids == ("A", "B", "C")
    assert store.calls == [("Checkout sin cobros", dict(limit=3, only_open=False, exclude_incident_id="INC-NEW", min_similarity=0.45))]
    context = json.loads(model.messages[0][1][1])
    documents = ElementTree.fromstring("<context>" + context["similar_incidents"] + "</context>")
    assert [item.attrib["id"] for item in documents] == ["A", "B", "C"]
    assert json.loads(documents[0].text)["status"] == "RESOLVED"


@pytest.mark.parametrize("failure", [False, True])
def test_given_no_history_when_classified_then_model_still_runs(failure, caplog):
    store = MemoryHistory(error=RuntimeError("PRIVATE_DSN") if failure else None)
    model = FakeModel()
    result = LangGraphTriageAgent(store, model=model).classify("I", "Reporte")
    assert result.strategy == "langgraph_agent" and result.similar_incident_ids == ()
    assert len(model.messages) == 1 and "PRIVATE_DSN" not in caplog.text


def test_given_no_key_when_classified_then_no_model_or_storage(monkeypatch):
    store = MagicMock()
    constructor = MagicMock(side_effect=AssertionError("No external calls"))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("src.adapters.outbound.langgraph_triage_agent.ChatGoogleGenerativeAI", constructor)
    result = LangGraphTriageAgent(store).classify("I", "xyz")
    assert result.strategy == "heuristic_fallback" and result.severity == "P2"
    constructor.assert_not_called()
    store.search_similar.assert_not_called()


@pytest.mark.parametrize("error", [RuntimeError("PRIVATE_KEY"), TimeoutError("PRIVATE_KEY")])
def test_given_model_failure_when_classified_then_preserves_baseline_and_references(error, caplog):
    result = LangGraphTriageAgent(MemoryHistory([match()]), model=FakeModel(error=error)).classify("I", "xyz")
    baseline = RuleBasedTriageClassifier().classify("I", "xyz")
    assert result == replace(baseline, similar_incident_ids=("INC-HISTORY",))
    assert "PRIVATE_KEY" not in caplog.text + str(asdict(result))


@pytest.mark.parametrize("field,value", [
    ("severity", "P9"), ("recommended_team", "Unknown"), ("component", "Unknown"),
    ("rationale", " "), ("rationale", "x" * 2001),
    ("duplicate_group_key", "auth-identity:wrong"), ("duplicate_group_key", "payments-gateway:  "),
    ("duplicate_group_key", "payments-gateway:" + "x" * 256), ("unexpected", True),
])
def test_given_invalid_model_output_when_classified_then_falls_back(field, value):
    answer = verdict()
    answer[field] = value
    result = LangGraphTriageAgent(model=FakeModel(answer)).classify("I", "xyz")
    assert result.strategy == "heuristic_fallback" and result.severity == "P2"


@pytest.mark.parametrize("field,value", [("incident_id", " "), ("raw_text", ""), ("incident_id", "x" * 129), ("raw_text", "x" * 10001)])
def test_given_invalid_input_when_service_called_then_no_agent_or_repository(field, value):
    classifier, repository = MagicMock(), MagicMock()
    service = IncidentService(repository, triage_classifier=classifier)
    values = dict(incident_id="I", raw_text="Reporte")
    values[field] = value
    with pytest.raises(ValidationError):
        service.triage_incident(**values)
    with pytest.raises(ValidationError):
        service.create_incident("Título", **values)
    classifier.classify.assert_not_called()
    repository.get_incident.assert_not_called()


def test_given_invalid_registration_fields_when_created_then_no_agent_or_storage():
    classifier, repository = MagicMock(), MagicMock()
    service = IncidentService(repository, triage_classifier=classifier)
    for values in [dict(status="INVALID"), dict(created_at="invalid"), dict(status="RESOLVED")]:
        with pytest.raises(ValidationError):
            service.create_incident("Título", "Reporte", "I", **values)
    classifier.classify.assert_not_called()
    repository.get_incident.assert_not_called()


def test_given_same_agent_when_interfaces_used_then_triage_and_creation_agree(monkeypatch):
    from src.adapters.inbound import mcp_server

    repository = SQLiteIncidentRepository()
    history = MemoryHistory([match()])
    agent = LangGraphTriageAgent(history, model=FakeModel())
    service = IncidentService(repository, triage_classifier=agent)
    monkeypatch.setattr(mcp_server, "_services", IncidentServiceProvider(service))
    monkeypatch.setattr(mcp_server, "_triage_service", service)
    cli = create_cli(service)
    runner = CliRunner()
    with TestClient(create_app(service)) as client:
        payload = dict(incident_id="I", raw_text="Checkout caído sin cobros")
        http = client.post("/api/v1/incidents/triage", json=payload)
        terminal = runner.invoke(cli, ["triage", "--incident-id", "I", "--text", payload["raw_text"], "--json"])
        assert http.status_code == 200 and terminal.exit_code == 0
        assert http.json() == json.loads(terminal.stdout) == mcp_server.triage_incident(**payload)
        assert http.json()["similar_incident_ids"] == ["INC-HISTORY"]
        outputs = [client.post("/api/v1/incidents", json=dict(title="Pagos", **payload)).json()]
        outputs.append(json.loads(runner.invoke(cli, ["create", "--title", "Pagos", "--text", payload["raw_text"], "--incident-id", "J"]).stdout))
        outputs.append(mcp_server.create_incident("Pagos", payload["raw_text"], "K"))
        for output in outputs:
            assert output["triage_strategy"] == "langgraph_agent"
            assert output["similar_incident_ids"] == ["INC-HISTORY"]
            assert "strategy" not in output and "is_duplicate" in output

    async def protocol():
        async with Client(mcp_server.mcp) as connection:
            call = await connection.call_tool("triage_incident", payload)
            assert not call.is_error and call.structured_content == http.json()

    asyncio.run(protocol())
    repository.close()


def test_given_unavailable_database_when_default_triage_called_then_no_repository(monkeypatch):
    from src.adapters.inbound import mcp_server
    from src.adapters.outbound.factory import create_triage_service

    monkeypatch.setenv("DATABASE_URL", "postgresql://unavailable")
    unavailable = MagicMock(side_effect=RuntimeError("PRIVATE_DSN"))
    monkeypatch.setattr("src.bootstrap._open_repository", unavailable)
    monkeypatch.setattr(mcp_server, "_triage_service", create_triage_service())
    with TestClient(create_app()) as client:
        response = client.post("/triage", json=dict(incident_id="I", raw_text="Reporte"))
        assert response.status_code == 200 and response.json()["strategy"] == "heuristic_fallback"
    terminal = CliRunner().invoke(create_cli(), ["triage", "--incident-id", "I", "--text", "Reporte", "--json"])
    assert terminal.exit_code == 0
    assert mcp_server.triage_incident("I", "Reporte")["strategy"] == "heuristic_fallback"
    unavailable.assert_not_called()


def test_given_invalid_create_when_interfaces_called_then_no_storage(monkeypatch):
    from src.adapters.inbound import mcp_server

    provider = MagicMock(side_effect=AssertionError("No storage"))
    monkeypatch.setattr("src.bootstrap._open_repository", provider)
    with TestClient(create_app()) as client:
        assert client.post("/api/v1/incidents", json=dict(title="", raw_text="Reporte")).status_code == 422
    assert CliRunner().invoke(create_cli(), ["create", "--title", "", "--text", "Reporte"]).exit_code == 1
    with pytest.raises(ToolError, match="VALIDATION_ERROR"):
        mcp_server.create_incident("", "Reporte")
    provider.assert_not_called()


def test_given_cli_content_and_usage_errors_when_called_then_distinct_exit_codes():
    runner, cli = CliRunner(), create_cli(IncidentService())
    for values, expected in [
        (["--incident-id", "I", "--text", " "], 1),
        (["--incident-id", " ", "--text", "Reporte"], 1),
        (["--incident-id", "I"], 2),
        (["--incident-id", "I", "--text", "x", "--stdin"], 2),
        (["--incident-id", "I", "--unknown", "x"], 2),
    ]:
        result = runner.invoke(cli, ["triage", *values])
        assert result.exit_code == expected and result.stdout == ""


def test_given_key_and_sqlite_when_composed_then_agent_works_without_history(monkeypatch):
    from src.adapters.outbound.factory import create_triage_service

    monkeypatch.setenv("GEMINI_API_KEY", "fake-offline")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    model = FakeModel()
    constructor = MagicMock()
    constructor.return_value.with_structured_output.return_value = model
    monkeypatch.setattr("src.adapters.outbound.langgraph_triage_agent.ChatGoogleGenerativeAI", constructor)
    result = create_triage_service().triage_incident("I", "Checkout")
    assert result.strategy == "langgraph_agent" and result.similar_incident_ids == ()
    assert constructor.call_args.kwargs["timeout"] == 20
    assert constructor.call_args.kwargs["max_retries"] == 1
    constructor.return_value.client.close.assert_called_once()


def test_given_graph_failure_when_classified_then_returns_baseline():
    agent = LangGraphTriageAgent(model=FakeModel())
    agent.graph = MagicMock()
    agent.graph.invoke.side_effect = RuntimeError("PRIVATE_GRAPH_ERROR")
    assert agent.classify("I", "xyz") == RuleBasedTriageClassifier().classify("I", "xyz")


def test_given_invalid_default_triage_when_interfaces_called_then_no_external_access(monkeypatch):
    from src.adapters.inbound import mcp_server
    from src.adapters.outbound.factory import create_triage_service

    monkeypatch.setenv("GEMINI_API_KEY", "fake-offline")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unavailable")
    store, model = MagicMock(), MagicMock()
    monkeypatch.setattr("src.adapters.outbound.pgvector_semantic_store.PgVectorIncidentSemanticStore", store)
    monkeypatch.setattr("src.adapters.outbound.langgraph_triage_agent.ChatGoogleGenerativeAI", model)
    monkeypatch.setattr(mcp_server, "_triage_service", create_triage_service())
    with TestClient(create_app()) as client:
        assert client.post("/triage", json=dict(incident_id=" ", raw_text="Reporte")).status_code == 422
    assert CliRunner().invoke(create_cli(), ["triage", "--incident-id", " ", "--text", "Reporte"]).exit_code == 1
    with pytest.raises(ToolError, match="VALIDATION_ERROR"):
        mcp_server.triage_incident(" ", "Reporte")
    store.assert_not_called()
    model.assert_not_called()


def test_given_postgres_constructor_failure_when_triage_composed_then_failure_is_deferred(monkeypatch):
    from src.adapters.outbound.factory import create_triage_service

    monkeypatch.setenv("GEMINI_API_KEY", "fake-offline")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unavailable")
    store_constructor = MagicMock(side_effect=RuntimeError("PRIVATE_DSN"))
    monkeypatch.setattr("src.adapters.outbound.pgvector_semantic_store.PgVectorIncidentSemanticStore", store_constructor)
    model_constructor = MagicMock()
    model_constructor.return_value.with_structured_output.return_value = FakeModel()
    monkeypatch.setattr("src.adapters.outbound.langgraph_triage_agent.ChatGoogleGenerativeAI", model_constructor)
    service = create_triage_service()
    store_constructor.assert_not_called()
    assert service.triage_incident("I", "Reporte").strategy == "langgraph_agent"
    store_constructor.assert_called_once()


def test_given_legacy_service_when_classified_then_defaults_and_baseline_preserved(baseline):
    service = IncidentService()
    for case in baseline:
        result = asdict(service.triage_incident(case["input"]["incident_id"], case["input"]["raw_text"]))
        assert result.pop("strategy") == "heuristic"
        assert result.pop("similar_incident_ids") == ()
        result.pop("consistency_ratio")
        assert result == case["expected"]
