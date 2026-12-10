"""Aceptación Given/When/Then de triaje evaluado y calibración, sin red."""

import hashlib
import inspect
import json
from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from evals import run_triage_eval
from evals.calibrate_triage import calculate_calibration, render_blind_review
from evals.run_triage_eval import (
    DATASET_PATH,
    RecordingSemanticStore,
    build_predict_fn,
    feedback_metrics,
    load_triage_dataset,
)
from evals.scorers import triage_scorers
from evals.seed_corpus import SEED_IDS, EvalEnvironment
from src.domain.models import SimilarIncidentMatch
from src.domain.triage_classifier import RuleBasedTriageClassifier


@pytest.fixture(autouse=True)
def no_external_services(monkeypatch):
    import socket

    def forbidden(*_args, **_kwargs):
        raise AssertionError(
            "La aceptación de evaluación no utiliza servicios externos."
        )

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.delenv("DATABASE_URL", raising=False)


def test_given_golden_cases_when_loaded_then_exact_labels_coverage_and_exploratory_scope():
    cases = load_triage_dataset()
    assert len(cases) == 10
    assert {row["expectations"]["severity"] for row in cases} == {
        "P0",
        "P1",
        "P2",
        "P3",
    }
    assert {row["expectations"]["recommended_team"] for row in cases} == {
        "Backend-Core",
        "Security-IAM",
        "Data-DBA",
        "Platform-SRE",
    }
    assert not set(SEED_IDS) & {row["inputs"]["incident_id"] for row in cases}
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    assert [row["case_id"] for row in raw] == [
        f"TRIAGE-{index:02}" for index in range(1, 11)
    ]
    assert raw[-1]["scope"] == "exploratory"
    assert cases[-1]["expectations"]["severity"] == "P1"
    assert cases[-1]["expectations"]["recommended_team"] == "Platform-SRE"


@pytest.mark.parametrize(
    "mutation",
    [
        "count",
        "identity",
        "severity",
        "team",
        "strategy",
        "scope",
        "extra_input",
        "empty",
    ],
)
def test_given_bad_reference_when_loaded_then_reject(mutation, tmp_path):
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    if mutation == "count":
        cases.pop()
    elif mutation == "identity":
        cases[0]["inputs"]["incident_id"] = "INC-1001"
    elif mutation == "extra_input":
        cases[0]["inputs"]["title"] = "Unexpected"
    elif mutation == "empty":
        cases[0]["inputs"]["raw_text"] = " "
    elif mutation == "scope":
        cases[-1]["scope"] = "policy"
    else:
        key = {
            "severity": "severity",
            "team": "recommended_team",
            "strategy": "expected_agent_strategy",
        }[mutation]
        cases[0]["expectations"][key] = "invalid"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(cases), encoding="utf-8")
    with pytest.raises(ValueError):
        load_triage_dataset(path)


@pytest.mark.parametrize(
    "actual,expected,passed",
    [("P0", "P0", "yes"), ("P2", "P0", "no"), (None, "P0", "no")],
)
def test_given_severity_when_scored_then_exact_match(actual, expected, passed):
    feedback = triage_scorers.severity_exact_match(
        outputs={"severity": actual}, expectations={"severity": expected}
    )
    assert feedback.value == passed and feedback.rationale


@pytest.mark.parametrize(
    "actual,passed", [("Security-IAM", "yes"), ("Backend-Core", "no"), (None, "no")]
)
def test_given_team_when_scored_then_independent_match(actual, passed):
    assert (
        triage_scorers.team_exact_match(
            outputs={"recommended_team": actual},
            expectations={"recommended_team": "Security-IAM"},
        ).value
        == passed
    )


@pytest.mark.parametrize(
    "severity,team,strategy,passed",
    [
        ("P0", "Backend-Core", "langgraph_agent", "yes"),
        ("P1", "Platform-SRE", "langgraph_agent", "yes"),
        ("P4", "Backend-Core", "langgraph_agent", "no"),
        ("P0", "Other", "langgraph_agent", "no"),
        ("P0", "Backend-Core", "heuristic_baseline", "no"),
        ("P0", "Backend-Core", "heuristic_fallback", "no"),
    ],
)
def test_given_literals_and_strategy_when_scored_then_flag_invalid_or_degraded(
    severity, team, strategy, passed
):
    feedback = triage_scorers.domain_contract_and_strategy(
        outputs={"severity": severity, "recommended_team": team, "strategy": strategy},
        expectations={"expected_agent_strategy": "langgraph_agent"},
    )
    assert feedback.value == passed


def test_given_judge_when_built_then_native_model_rationale_first_and_no_label_leakage(
    monkeypatch,
):
    factory = Mock(wraps=triage_scorers.make_judge)
    monkeypatch.setattr(triage_scorers, "make_judge", factory)
    judge = triage_scorers.build_triage_rationale_judge("gemini-2.5-flash")
    assert judge.model == "gemini:/gemini-2.5-flash"
    assert factory.call_args.kwargs["generate_rationale_first"] is True
    assert (
        "{{ inputs }}" in judge.instructions and "{{ outputs }}" in judge.instructions
    )
    assert "{{ expectations }}" not in judge.instructions
    assert judge.name == "triage_rationale_quality"


def test_given_baseline_when_predicting_then_two_kwargs_and_evaluative_alias_only():
    classifier = RuleBasedTriageClassifier(strategy="heuristic")
    predict = build_predict_fn(classifier, baseline=True)
    assert list(inspect.signature(predict).parameters) == ["incident_id", "raw_text"]
    result = predict(**load_triage_dataset()[0]["inputs"])
    assert result["strategy"] == "heuristic_baseline"
    assert result["raw_strategy"] == "heuristic"
    assert classifier.classify("OTHER", "Cuenta bloqueada").strategy == "heuristic"
    assert result["retrieved_context"] == []


def test_given_search_results_when_predicting_then_context_is_real_filtered_and_case_isolated():
    first = SimilarIncidentMatch(
        "INC-A", "Payments", "payments-gateway", "OPEN", 0.9, "Observed 502"
    )
    second = SimilarIncidentMatch(
        "INC-B", "Backup", "database-cluster", "OPEN", 0.8, "Full disk"
    )
    store = RecordingSemanticStore(
        Mock(search_similar=Mock(return_value=[first, second]))
    )

    class Classifier:
        def classify(self, incident_id, raw_text):
            store.search_similar(raw_text, exclude_incident_id=incident_id)
            return replace(
                RuleBasedTriageClassifier().classify(incident_id, raw_text),
                strategy="langgraph_agent",
                similar_incident_ids=("INC-A",),
            )

    result = build_predict_fn(Classifier(), recording_store=store)("QUERY-1", "Report")
    assert [item["incident_id"] for item in result["retrieved_context"]] == ["INC-A"]
    assert result["retrieved_context"][0]["snippet"] == "Observed 502"
    result = build_predict_fn(RuleBasedTriageClassifier(), recording_store=store)(
        "QUERY-2", "Report"
    )
    assert result["retrieved_context"] == []


@pytest.mark.parametrize("invalid", ["missing", "duplicate", "error", "unknown_case"])
def test_given_feedback_when_counting_coverage_then_only_unique_valid_expected_cases(
    invalid,
):
    rows = [
        {
            "inputs": {"incident_id": f"ID-{i}"},
            "feedback": [{"name": "score", "value": "yes", "error": None}],
        }
        for i in range(10)
    ]
    if invalid == "missing":
        rows.pop()
    elif invalid == "duplicate":
        rows[0]["feedback"].append(dict(rows[0]["feedback"][0]))
    elif invalid == "error":
        rows[0]["feedback"][0]["error"] = {"message": "failed"}
    else:
        rows[0]["inputs"]["incident_id"] = "UNEXPECTED"
    metrics = feedback_metrics(rows, "score", {f"ID-{i}" for i in range(10)})
    assert metrics["score/coverage"] == 0.9
    assert metrics["score/error_count"] == 1


def calibration_inputs():
    cases = load_triage_dataset()
    judge = ["yes"] * 5 + ["no"] * 5
    human = ["yes", "yes", "yes", "no", "no", "yes", "yes", "no", "no", "no"]
    rows = [
        {
            "inputs": item["inputs"],
            "outputs": {
                "severity": "P2",
                "recommended_team": "Backend-Core",
                "rationale": "Observed symptom",
            },
            "feedback": [
                {"name": "triage_rationale_quality", "value": judge[i], "error": None}
            ],
        }
        for i, item in enumerate(cases)
    ]
    labels = {
        "run_id": "run-1",
        "cases": [
            {"case_id": f"TRIAGE-{i + 1:02}", "human_verdict": value, "comment": ""}
            for i, value in enumerate(human)
        ],
    }
    return rows, labels


def test_given_human_and_judge_when_calibrated_then_hand_calculated_matrix_and_kappa():
    rows, labels = calibration_inputs()
    result = calculate_calibration(rows, labels, "run-1")
    assert result["matrix"] == {"TP": 3, "TN": 3, "FP": 2, "FN": 2}
    assert result["agreement"] == 0.6
    assert result["kappa"] == pytest.approx(0.2)


@pytest.mark.parametrize("invalid", ["run", "missing", "duplicate", "value", "judge"])
def test_given_incomplete_or_unrelated_labels_when_calibrated_then_reject(invalid):
    rows, labels = calibration_inputs()
    if invalid == "run":
        labels["run_id"] = "other"
    elif invalid == "missing":
        labels["cases"].pop()
    elif invalid == "duplicate":
        labels["cases"][0]["case_id"] = "TRIAGE-02"
    elif invalid == "value":
        labels["cases"][0]["human_verdict"] = None
    else:
        rows[0]["feedback"][0]["value"] = None
    with pytest.raises(ValueError):
        calculate_calibration(rows, labels, "run-1")


def test_given_all_yes_when_calibrated_then_kappa_is_not_defined():
    rows, labels = calibration_inputs()
    for row in rows:
        row["feedback"][0]["value"] = "yes"
    for item in labels["cases"]:
        item["human_verdict"] = "yes"
    result = calculate_calibration(rows, labels, "run-1")
    assert result["agreement"] == 1 and result["kappa"] is None


def test_given_review_when_rendered_then_blind_to_judge_labels():
    rows, _labels = calibration_inputs()
    review = render_blind_review(rows, "run-1")
    assert "TRIAGE-01" in review and "Observed symptom" in review
    assert (
        "triage_rationale_quality" not in review and "Veredicto del juez" not in review
    )


def test_given_failure_when_running_then_owned_environment_closes(monkeypatch):
    environment = EvalEnvironment(Mock(), Mock(), list(SEED_IDS))
    monkeypatch.setattr(
        run_triage_eval, "prepare_eval_environment", lambda: environment
    )
    monkeypatch.setattr(run_triage_eval.mlflow, "set_tracking_uri", Mock())
    monkeypatch.setattr(
        run_triage_eval.mlflow,
        "set_experiment",
        Mock(return_value=SimpleNamespace(experiment_id="1")),
    )
    monkeypatch.setattr(
        run_triage_eval.mlflow, "start_run", Mock(side_effect=RuntimeError("offline"))
    )
    with pytest.raises(RuntimeError, match="offline"):
        run_triage_eval.run_comparison(skip_judge=True)
    environment.repository.close.assert_called_once()


def test_given_two_classifiers_when_comparing_then_same_corpus_and_complete_offline_metrics(
    monkeypatch,
):
    environment = EvalEnvironment(Mock(), Mock(), list(SEED_IDS))
    prepare = Mock(return_value=environment)
    monkeypatch.setattr(run_triage_eval, "prepare_eval_environment", prepare)
    monkeypatch.setattr(run_triage_eval.mlflow, "set_tracking_uri", Mock())
    monkeypatch.setattr(
        run_triage_eval.mlflow,
        "set_experiment",
        Mock(return_value=SimpleNamespace(experiment_id="1")),
    )
    runs, records = {}, {}
    active = []

    @contextmanager
    def start_run(run_name):
        run = SimpleNamespace(
            info=SimpleNamespace(run_id=run_name, status="RUNNING"),
            data=SimpleNamespace(metrics={}),
        )
        runs[run_name] = run
        active.append(run_name)
        try:
            yield run
        finally:
            run.info.status = "FINISHED"
            active.pop()

    calls = []

    def evaluate(data, scorers, predict_fn):
        calls.append((len(data), [item.name for item in scorers]))
        cases = []
        for row in data:
            output = predict_fn(**row["inputs"])
            feedback = [
                {
                    "name": evaluator.name,
                    "value": evaluator(
                        outputs=output, expectations=row["expectations"]
                    ).value,
                    "error": None,
                }
                for evaluator in scorers
            ]
            cases.append(
                {"inputs": row["inputs"], "outputs": output, "feedback": feedback}
            )
        records[active[-1]] = {
            "run_name": active[-1],
            "run_id": active[-1],
            "cases": cases,
            "metrics": {},
        }

    monkeypatch.setattr(run_triage_eval.mlflow, "start_run", start_run)
    monkeypatch.setattr(
        run_triage_eval.mlflow, "get_run", lambda identity: runs[identity]
    )
    monkeypatch.setattr(run_triage_eval.mlflow, "trace", lambda func: func)
    monkeypatch.setattr(run_triage_eval.mlflow.genai, "evaluate", evaluate)
    monkeypatch.setattr(
        run_triage_eval,
        "load_run_records",
        lambda _experiment, selected: [records[selected[0].info.run_id]],
    )
    monkeypatch.setattr(
        run_triage_eval, "render_experiment_markdown", lambda *_args: "verified"
    )
    for method in ("log_params", "log_param", "log_artifact", "log_dict"):
        monkeypatch.setattr(run_triage_eval.mlflow, method, Mock())
    monkeypatch.setattr(
        run_triage_eval.mlflow,
        "log_metrics",
        lambda metrics: runs[active[-1]].data.metrics.update(metrics),
    )
    result = run_triage_eval.run_comparison(skip_judge=True)
    prepare.assert_called_once()
    assert {row["run_name"] for row in result} == {
        "triage_rules_baseline",
        "triage_langgraph_agent",
    }
    assert len(calls) == 2 and all(
        count == 10 and len(names) == 3 for count, names in calls
    )
    assert all(
        row["status"] == "FINISHED"
        and row["metrics"]["severity_exact_match/coverage"] == 1
        for row in result
    )
    environment.repository.save_incident.assert_not_called()
    environment.semantic_store.index_incident.assert_not_called()
    environment.repository.close.assert_called_once()


def test_given_existing_human_review_when_another_run_requested_then_preserve_files(
    tmp_path, monkeypatch
):
    from evals import calibrate_triage

    rows, labels = calibration_inputs()
    labels["run_id"] = "old-run"
    (tmp_path / "human_labels.json").write_text(json.dumps(labels), encoding="utf-8")
    (tmp_path / "blind_review.md").write_text("Original human review", encoding="utf-8")
    monkeypatch.setattr(calibrate_triage, "configure_console", Mock())
    monkeypatch.setattr(calibrate_triage, "load_agent_cases", lambda _run: rows)
    monkeypatch.setattr(calibrate_triage.mlflow, "set_tracking_uri", Mock())
    monkeypatch.setattr(
        calibrate_triage.sys,
        "argv",
        ["calibrate", "--run-id", "new-run", "--output", str(tmp_path)],
    )
    assert calibrate_triage.main() == 1
    assert (tmp_path / "blind_review.md").read_text() == "Original human review"
    assert (
        json.loads((tmp_path / "human_labels.json").read_text())["run_id"] == "old-run"
    )


def test_given_saved_predictions_when_judged_then_same_traces_without_reclassification(
    monkeypatch,
):
    data = load_triage_dataset()
    traces = []
    for item in data:
        output = build_predict_fn(RuleBasedTriageClassifier(), baseline=True)(
            **item["inputs"]
        )
        row = {
            "request": item["inputs"],
            "response": output,
            "assessments": [],
            "state": "OK",
        }
        traces.append(SimpleNamespace(to_pandas_dataframe_row=lambda row=row: row))
    run = SimpleNamespace(
        info=SimpleNamespace(run_id="saved", status="FINISHED", experiment_id="1"),
        data=SimpleNamespace(
            params={
                "dataset_sha256": hashlib.sha256(DATASET_PATH.read_bytes()).hexdigest()
            },
            tags={"mlflow.runName": "triage_rules_baseline"},
            metrics={},
        ),
    )
    monkeypatch.setattr(run_triage_eval.mlflow, "set_tracking_uri", Mock())
    monkeypatch.setattr(
        run_triage_eval.mlflow,
        "get_experiment_by_name",
        lambda _name: SimpleNamespace(experiment_id="1"),
    )
    monkeypatch.setattr(run_triage_eval.mlflow, "get_run", lambda _identity: run)
    monkeypatch.setattr(
        run_triage_eval.mlflow, "search_traces", lambda **_kwargs: traces
    )

    @contextmanager
    def start_run(**kwargs):
        assert kwargs == {"run_id": "saved"}
        yield run

    def evaluate(**kwargs):
        assert set(kwargs) == {"data", "scorers"} and kwargs["data"] == traces
        assert len(kwargs["scorers"]) == 1
        for trace in traces:
            trace.to_pandas_dataframe_row()["assessments"].append(
                {
                    "assessment_name": "triage_rationale_quality",
                    "feedback": {"value": "yes"},
                    "rationale": "Evidence",
                }
            )

    prepare = Mock(side_effect=AssertionError("No se permite reconstruir el corpus."))
    monkeypatch.setattr(run_triage_eval, "prepare_eval_environment", prepare)
    monkeypatch.setattr(run_triage_eval.mlflow, "start_run", start_run)
    monkeypatch.setattr(run_triage_eval.mlflow.genai, "evaluate", evaluate)
    monkeypatch.setattr(
        run_triage_eval.mlflow,
        "log_metrics",
        lambda metrics: run.data.metrics.update(metrics),
    )
    monkeypatch.setattr(run_triage_eval.mlflow, "log_param", Mock())
    monkeypatch.setattr(run_triage_eval.mlflow, "set_tag", Mock())
    monkeypatch.setattr(run_triage_eval.mlflow, "log_dict", Mock())
    monkeypatch.setattr(
        run_triage_eval, "render_experiment_markdown", lambda *_args: "verified"
    )
    result = run_triage_eval.judge_existing_run("saved")
    assert result[0]["run_id"] == "saved"
    assert result[0]["metrics"]["triage_rationale_quality/coverage"] == 1
    prepare.assert_not_called()


@pytest.mark.parametrize(
    "invalid", ["reference", "status", "missing", "judged", "unknown"]
)
def test_given_unsuitable_saved_run_when_judging_then_reject_before_writing(
    invalid, monkeypatch
):
    data = load_triage_dataset()
    traces = []
    for item in data:
        row = {
            "request": item["inputs"],
            "response": {"rationale": "Saved output"},
            "assessments": [],
        }
        traces.append(SimpleNamespace(to_pandas_dataframe_row=lambda row=row: row))
    run = SimpleNamespace(
        info=SimpleNamespace(run_id="saved", status="FINISHED", experiment_id="1"),
        data=SimpleNamespace(
            params={
                "dataset_sha256": hashlib.sha256(DATASET_PATH.read_bytes()).hexdigest()
            },
            tags={"mlflow.runName": "triage_langgraph_agent"},
            metrics={},
        ),
    )
    if invalid == "reference":
        run.data.params["dataset_sha256"] = "other"
    elif invalid == "status":
        run.info.status = "RUNNING"
    elif invalid == "missing":
        traces.pop()
    elif invalid == "unknown":
        traces[0].to_pandas_dataframe_row()["request"]["incident_id"] = "FOREIGN"
    else:
        traces[0].to_pandas_dataframe_row()["assessments"].append(
            {
                "assessment_name": "triage_rationale_quality",
                "feedback": {"value": "yes"},
            }
        )
    monkeypatch.setattr(run_triage_eval.mlflow, "set_tracking_uri", Mock())
    monkeypatch.setattr(
        run_triage_eval.mlflow,
        "get_experiment_by_name",
        lambda _name: SimpleNamespace(experiment_id="1"),
    )
    monkeypatch.setattr(run_triage_eval.mlflow, "get_run", lambda _identity: run)
    monkeypatch.setattr(
        run_triage_eval.mlflow, "search_traces", lambda **_kwargs: traces
    )
    start = Mock()
    monkeypatch.setattr(run_triage_eval.mlflow, "start_run", start)
    with pytest.raises(ValueError):
        run_triage_eval.judge_existing_run("saved")
    start.assert_not_called()
