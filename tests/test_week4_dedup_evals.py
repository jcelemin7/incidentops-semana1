"""Given/When/Then del laboratorio, sin Gemini, Docker ni servidor MLflow."""

import inspect
import json
from collections import Counter
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from evals import inspect_eval, seed_corpus
from evals.inspect_eval import (
    normalize_trace,
    render_experiment_markdown,
    select_latest_runs,
)
from evals.run_dedup_eval import (
    DATASET_PATH,
    build_predict_fn,
    load_dedup_dataset,
    run_comparison,
)
from evals.scorers import dedup_scorers
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.domain.models import DuplicateDetectionResult

EVAL_DSN = "postgresql://test:fake@127.0.0.1:5434/incidentops_eval"


@pytest.fixture(autouse=True)
def no_external_services(monkeypatch):
    """Falla inmediatamente ante accesos de red o conexiones PostgreSQL imprevistas."""
    import socket

    def forbidden(*_args, **_kwargs):
        raise AssertionError("Esta aceptación debe funcionar sin servicios externos.")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(seed_corpus.psycopg, "connect", forbidden)
    monkeypatch.delenv("DATABASE_URL", raising=False)


@pytest.mark.parametrize("dsn", [None, "", " ", "sqlite:///incidentops_eval",
    "postgresql://test:secret@localhost/incidentops", "postgresql://test:secret@localhost/incidentops_eval?dbname=incidentops",
    "postgresql://test:secret@localhost/incidentops_eval?host=elsewhere", "postgresql:///incidentops_eval",
    "postgresql://test:secret@localhost/incidentops_eval#redirect", "postgresql://localhost:bad/incidentops_eval"])
def test_given_unsafe_destination_when_resolving_then_reject_without_connecting(dsn, monkeypatch):
    if dsn is not None:
        monkeypatch.setenv("EVAL_DATABASE_URL", dsn)
    else:
        monkeypatch.delenv("EVAL_DATABASE_URL", raising=False)
    with pytest.raises(ValueError) as error:
        seed_corpus.resolve_eval_database_url()
    assert "secret" not in str(error.value)


def test_given_explicit_eval_destination_when_resolving_then_accept(monkeypatch):
    monkeypatch.setenv("EVAL_DATABASE_URL", EVAL_DSN)
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:fake@127.0.0.1:5433/incidentops")
    assert seed_corpus.resolve_eval_database_url() == EVAL_DSN


@pytest.mark.parametrize("operational", [EVAL_DSN, "postgresql://other:password@localhost:5434/incidentops_eval"])
def test_given_operational_alias_when_validating_then_reject(operational):
    with pytest.raises(ValueError):
        seed_corpus.validate_eval_database_url(EVAL_DSN, operational)


@pytest.mark.parametrize("actual,existing,expected_truncate", [
    ("incidentops_eval", True, True), ("incidentops_eval", False, False), ("incidentops", True, False),
])
def test_given_database_identity_when_resetting_then_truncate_only_verified_tables(actual, existing, expected_truncate, monkeypatch):
    statements = []

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def execute(self, statement, _params=None):
            rendered = statement if isinstance(statement, str) else statement.as_string()
            statements.append(rendered)
            value = actual if rendered == "SELECT current_database()" else ("public.table" if existing else None)
            return SimpleNamespace(fetchone=lambda: (value,))

    monkeypatch.setattr(seed_corpus.psycopg, "connect", lambda *_args, **_kwargs: Connection())
    if actual != "incidentops_eval":
        with pytest.raises(ValueError):
            seed_corpus.reset_eval_tables(EVAL_DSN)
    else:
        seed_corpus.reset_eval_tables(EVAL_DSN)
    assert statements[0] == "SELECT current_database()"
    assert any(statement.startswith("TRUNCATE") for statement in statements) is expected_truncate
    if expected_truncate:
        assert statements[-1] == 'TRUNCATE TABLE "public"."incident_embeddings", "public"."incidents"'
    if actual != "incidentops_eval":
        assert len(statements) == 1


def test_given_invalid_destination_when_resetting_then_no_connection():
    with pytest.raises(ValueError):
        seed_corpus.reset_eval_tables("postgresql://localhost/incidentops")


def test_given_samples_when_seeding_then_exact_canonical_corpus_is_stored_and_indexed():
    records = seed_corpus.load_seed_corpus()
    assert [record["incident_id"] for record in records] == list(seed_corpus.SEED_IDS)
    assert records[0]["duplicate_group_key"] == "payments-gateway:http-502-payments"
    assert all(record["status"] == "OPEN" and record["created_at"].tzinfo for record in records)
    store = Mock()
    repository = SQLiteIncidentRepository()
    try:
        assert seed_corpus.seed_eval_corpus(repository, store) == list(seed_corpus.SEED_IDS)
        assert {item.incident_id for item in repository.list_active_incidents()} == set(seed_corpus.SEED_IDS)
        assert store.index_incident.call_count == 8
        assert {call.args[0] for call in store.index_incident.call_args_list} == set(seed_corpus.SEED_IDS)
        assert not {"INC-1006", "INC-1008"} & {call.args[0] for call in store.index_incident.call_args_list}
    finally:
        repository.close()


def test_given_missing_canonical_sample_when_loading_then_reject(tmp_path):
    path = tmp_path / "missing.json"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        seed_corpus.load_seed_corpus(path)


def test_given_repository_only_when_seeding_then_semantic_store_is_optional():
    repository = Mock()
    assert len(seed_corpus.seed_eval_corpus(repository)) == 8
    assert repository.save_incident.call_count == 8


def test_given_missing_credentials_when_preparing_then_no_reset(monkeypatch):
    monkeypatch.setenv("EVAL_DATABASE_URL", EVAL_DSN)
    reset = Mock()
    monkeypatch.setattr(seed_corpus, "reset_eval_tables", reset)
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        seed_corpus.prepare_eval_environment()
    reset.assert_not_called()


def test_given_failed_indexing_when_preparing_then_owned_repository_closes(monkeypatch):
    monkeypatch.setenv("EVAL_DATABASE_URL", EVAL_DSN)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-offline")
    repository = Mock()
    monkeypatch.setattr(seed_corpus, "reset_eval_tables", Mock())
    monkeypatch.setattr(seed_corpus, "create_repository", lambda _dsn: repository)
    monkeypatch.setattr(seed_corpus, "PgVectorIncidentSemanticStore", Mock(side_effect=RuntimeError("offline")))
    with pytest.raises(RuntimeError):
        seed_corpus.prepare_eval_environment()
    repository.close.assert_called_once()


def test_given_golden_dataset_when_loading_then_balanced_and_exact_input_contract():
    records = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    assert Counter(record["category"] for record in records) == {
        "lexical_duplicate": 2, "paraphrased_duplicate": 2, "false_positive_trap": 2, "unique_incident": 2,
    }
    data = load_dedup_dataset()
    assert len(data) == 8
    assert all(set(item) == {"inputs", "expectations"} for item in data)
    assert {item["inputs"]["incident_id"] for item in data} == {
        "INC-1006", "INC-3101", "INC-1008", "INC-3202", "INC-3203", "INC-4101", "INC-4102", "INC-4103",
    }


@pytest.mark.parametrize("mutation", ["identity", "extra_input", "unbalanced", "bad_expected"])
def test_given_invalid_golden_dataset_when_loading_then_reject(mutation, tmp_path):
    records = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    if mutation == "identity":
        records[0]["inputs"]["incident_id"] = "INC-1001"
    elif mutation == "extra_input":
        records[0]["inputs"]["unexpected"] = "x"
    elif mutation == "unbalanced":
        records[0]["category"] = "paraphrased_duplicate"
    else:
        records[0]["expectations"]["is_duplicate"] = "true"
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    with pytest.raises(ValueError):
        load_dedup_dataset(path)


@pytest.mark.parametrize("output,expected,value", [
    ({"is_duplicate": True, "duplicate_of": ["B", "A"]}, {"is_duplicate": True, "duplicate_of": ["A", "B"]}, "yes"),
    ({"is_duplicate": False, "duplicate_of": []}, {"is_duplicate": False, "duplicate_of": []}, "yes"),
    ({"is_duplicate": True, "duplicate_of": ["X"]}, {"is_duplicate": True, "duplicate_of": ["A"]}, "no"),
    ({"is_duplicate": False, "duplicate_of": []}, {"is_duplicate": True, "duplicate_of": ["A"]}, "no"),
    ({"is_duplicate": "false", "duplicate_of": []}, {"is_duplicate": False, "duplicate_of": []}, "no"),
    ({}, {"is_duplicate": False, "duplicate_of": []}, "no"),
])
def test_given_decision_when_scoring_then_boolean_and_id_set_must_match(output, expected, value):
    feedback = dedup_scorers.duplicate_decision_exact(outputs=output, expectations=expected)
    assert feedback.value == value
    assert "identidades" in feedback.rationale


@pytest.mark.parametrize("actual,expected,value", [
    ("semantic_short_circuit", "semantic_short_circuit", "yes"),
    ("langgraph_semantic_agent", "langgraph_semantic_agent", "yes"),
    ("heuristic_fallback", "langgraph_semantic_agent", "no"),
    ("semantic_short_circuit", "langgraph_semantic_agent", "no"),
    ("langgraph_semantic_agent", "semantic_short_circuit", "no"),
])
def test_given_strategy_when_scoring_then_detect_fallback_and_unnecessary_verification(actual, expected, value):
    assert dedup_scorers.short_circuit_strategy(outputs={"strategy": actual}, expectations={"expected_agent_strategy": expected}).value == value


def test_given_binary_values_when_aggregating_then_missing_values_do_not_pass():
    assert dedup_scorers.mean(["yes", "no", None, "unknown"]) == 0.25
    assert dedup_scorers.mean([1.0, 0.0, 1.0, 1.0]) == 0.75
    assert dedup_scorers.mean([]) == 0


def test_given_judge_model_when_building_then_native_provider_and_reserved_variables_only(monkeypatch):
    factory = Mock(wraps=dedup_scorers.make_judge)
    monkeypatch.setattr(dedup_scorers, "make_judge", factory)
    judge = dedup_scorers.build_dedup_rationale_judge("gemini-2.5-flash")
    assert judge.model == "gemini:/gemini-2.5-flash"
    assert factory.call_args.kwargs["generate_rationale_first"] is True
    assert judge.name == "dedup_rationale_groundedness"
    assert all("{{ " + variable + " }}" in judge.instructions for variable in ("inputs", "outputs", "expectations"))
    assert judge.aggregations == [dedup_scorers.mean]


def test_given_detector_when_predicting_then_four_kwargs_alias_and_no_query_writes():
    detector = Mock()
    detector.detect_open_duplicates.return_value = DuplicateDetectionResult(True, ["INC-1001"], "semantic_llm_verified", "Evidencia", ["INC-1001"])
    predict_fn = build_predict_fn(detector)
    assert list(inspect.signature(predict_fn).parameters) == ["incident_id", "title", "raw_text", "duplicate_group_key"]
    output = predict_fn(**load_dedup_dataset()[0]["inputs"])
    assert output["strategy"] == "langgraph_semantic_agent"
    assert output["raw_strategy"] == "semantic_llm_verified"
    assert [call[0] for call in detector.mock_calls] == ["detect_open_duplicates"]


def test_given_sdk_trace_when_normalizing_then_keep_expectations_and_feedback():
    trace = Mock()
    trace.to_pandas_dataframe_row.return_value = {
        "request": '{"incident_id":"INC-1"}', "response": '{"rationale":"Symptom"}',
        "assessments": [
            {"assessment_name": "duplicate_of", "expectation": {"serialized_value": {"value": '["INC-A"]'}}},
            {"assessment_name": "is_duplicate", "expectation": {"value": True}},
            {"assessment_name": "notes", "expectation": {"value": "Shared symptom"}},
            {"assessment_name": "exact", "feedback": {"value": "no"}, "rationale": "Mismatch"},
            {"assessment_name": "judge", "feedback": {"value": None, "error": {"error_code": "SCORER_ERROR", "error_message": "Unavailable"}}},
        ],
    }
    case = normalize_trace(trace)
    assert case["expectations"] == {"duplicate_of": ["INC-A"], "is_duplicate": True, "notes": "Shared symptom"}
    assert case["feedback"][0]["rationale"] == "Mismatch"
    assert case["feedback"][1]["error"]["error_code"] == "SCORER_ERROR"


def test_given_historical_runs_when_selecting_then_latest_per_distinct_name():
    def run(name, start, identity):
        return SimpleNamespace(info=SimpleNamespace(start_time=start, run_id=identity), data=SimpleNamespace(tags={"mlflow.runName": name}))
    older, newer, other = run("agent", 1, "old"), run("agent", 2, "new"), run("baseline", 1, "base")
    assert select_latest_runs([older, other, newer]) == [newer, other]
    assert select_latest_runs([older, other, newer], "agent") == [newer]


def test_given_results_when_rendering_then_means_cases_expectations_and_judge_rationale():
    report = render_experiment_markdown("experiment", [{
        "run_name": "agent", "run_id": "run", "status": "FINISHED", "metrics": {"exact/mean": 0.5, "exact/coverage": 1.0},
        "cases": [{"inputs": {"incident_id": identity}, "outputs": {"rationale": "Same symptom"},
                   "expectations": {"duplicate_of": ["INC-A"]},
                   "feedback": [{"name": "judge", "value": "no", "rationale": "Unsupported cause | detail"}]} for identity in ("INC-2", "INC-1")],
    }])
    assert "exact/mean" in report and "0.500" in report
    assert report.index("### INC-1") < report.index("### INC-2")
    assert "Same symptom" in report and "INC-A" in report
    assert "judge | no | Unsupported cause \\| detail" in report
    assert "exact/coverage" in report


def test_given_evaluation_failure_when_comparing_then_close_owned_resources(monkeypatch):
    repository = Mock()
    environment = seed_corpus.EvalEnvironment(repository, Mock(), list(seed_corpus.SEED_IDS))
    from evals import run_dedup_eval

    monkeypatch.setattr(run_dedup_eval, "prepare_eval_environment", lambda: environment)
    monkeypatch.setattr(run_dedup_eval.mlflow, "set_tracking_uri", Mock())
    monkeypatch.setattr(run_dedup_eval.mlflow, "set_experiment", Mock(return_value=SimpleNamespace(experiment_id="1")))
    monkeypatch.setattr(run_dedup_eval.mlflow, "start_run", Mock(side_effect=RuntimeError("offline")))
    with pytest.raises(RuntimeError, match="offline"):
        run_comparison(skip_judge=True)
    repository.close.assert_called_once()


def test_given_run_when_loading_details_then_explicit_location_and_trace_list(monkeypatch):
    search = Mock(return_value=[])
    monkeypatch.setattr(inspect_eval.mlflow, "search_traces", search)
    run = SimpleNamespace(info=SimpleNamespace(run_id="id", status="FINISHED"),
                          data=SimpleNamespace(tags={"mlflow.runName": "agent"}, params={}, metrics={}))
    assert inspect_eval.load_run_records("experiment", [run])[0]["cases"] == []
    search.assert_called_once_with(locations=["experiment"], run_id="id", return_type="list", flush=True)


@pytest.mark.parametrize("errors,expected_exit", [(0, 0), (8, 1)])
def test_given_scorer_coverage_when_running_cli_then_incomplete_evaluation_has_error_exit(errors, expected_exit, monkeypatch):
    from evals import run_dedup_eval

    monkeypatch.setattr(run_dedup_eval, "configure_console", Mock())
    monkeypatch.setattr(run_dedup_eval.sys, "argv", ["evals.run_dedup_eval", "--skip-judge"])
    compare = Mock(return_value=[{"metrics": {"judge/error_count": errors}}])
    monkeypatch.setattr(run_dedup_eval, "run_comparison", compare)
    assert run_dedup_eval.main() == expected_exit
    compare.assert_called_once_with(True)
