"""Comparación aislada del triaje por reglas y del agente con contexto factual."""

import argparse
import hashlib
import json
import os
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from threading import Lock
from typing import get_args

import mlflow

from evals import configure_console
from evals.inspect_eval import (
    load_run_records,
    normalize_trace,
    render_experiment_markdown,
)
from evals.scorers.triage_scorers import (
    build_triage_rationale_judge,
    domain_contract_and_strategy,
    severity_exact_match,
    team_exact_match,
)
from evals.seed_corpus import SEED_IDS, prepare_eval_environment
from src.adapters.outbound.langgraph_triage_agent import LangGraphTriageAgent
from src.application.ports import IncidentSemanticSearchPort, TriageClassifierPort
from src.domain.models import SeverityLevel, TeamName
from src.domain.triage_classifier import RuleBasedTriageClassifier

EXPERIMENT_NAME = "incidentops-triage-evals"
DATASET_PATH = Path(__file__).parent / "datasets/triage_golden.json"
CASE_IDS = tuple(f"TRIAGE-{index:02}" for index in range(1, 11))


def load_triage_dataset(path: str | Path = DATASET_PATH) -> list[dict]:
    """Valida una referencia completa, sin generar expectativas con el clasificador."""
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(records, list) or len(records) != 10:
        raise ValueError("La referencia debe contener diez casos.")
    cases, identities, severities, teams = set(), set(), set(), set()
    for record in records:
        if not isinstance(record, dict) or set(record) != {
            "case_id",
            "scope",
            "inputs",
            "expectations",
        }:
            raise ValueError("Esquema de caso inválido.")
        case_id, inputs, expected = (
            record["case_id"],
            record["inputs"],
            record["expectations"],
        )
        if not isinstance(case_id, str) or case_id not in CASE_IDS or case_id in cases:
            raise ValueError("Identidad de caso inválida o repetida.")
        if record["scope"] != ("exploratory" if case_id == "TRIAGE-10" else "policy"):
            raise ValueError("El alcance exploratorio debe identificarse expresamente.")
        if not isinstance(inputs, dict) or set(inputs) != {"incident_id", "raw_text"}:
            raise ValueError("Las entradas requieren incident_id y raw_text.")
        if any(
            not isinstance(inputs[name], str)
            or not inputs[name].strip()
            or len(inputs[name]) > limit
            for name, limit in (("incident_id", 128), ("raw_text", 10000))
        ):
            raise ValueError("Entrada vacía o fuera de límites.")
        if inputs["incident_id"] in identities or inputs["incident_id"] in SEED_IDS:
            raise ValueError("La consulta debe ser única y ajena al corpus.")
        if not isinstance(expected, dict) or set(expected) != {
            "severity",
            "recommended_team",
            "expected_agent_strategy",
            "notes",
        }:
            raise ValueError("Esquema de expectativas inválido.")
        if (
            expected["severity"] not in get_args(SeverityLevel)
            or expected["recommended_team"] not in get_args(TeamName)
            or expected["expected_agent_strategy"] != "langgraph_agent"
            or not isinstance(expected["notes"], str)
            or not expected["notes"].strip()
        ):
            raise ValueError("Expectativa inválida.")
        cases.add(case_id)
        identities.add(inputs["incident_id"])
        severities.add(expected["severity"])
        teams.add(expected["recommended_team"])
    if (
        cases != set(CASE_IDS)
        or severities != set(get_args(SeverityLevel))
        or teams != set(get_args(TeamName))
    ):
        raise ValueError("La referencia no cubre identidades, severidades y equipos.")
    return [
        {"inputs": record["inputs"], "expectations": record["expectations"]}
        for record in records
    ]


class RecordingSemanticStore:
    """Decora búsquedas por identidad sin alterar el almacén ni compartir casos."""

    def __init__(self, store: IncidentSemanticSearchPort) -> None:
        self._store = store
        self._matches = {}
        self._lock = Lock()

    def reset(self, incident_id: str) -> None:
        with self._lock:
            self._matches.pop(incident_id, None)

    def search_similar(
        self,
        query_text: str,
        limit: int = 3,
        only_open: bool = False,
        exclude_incident_id: str | None = None,
        min_similarity: float = 0.45,
    ):
        matches = self._store.search_similar(
            query_text,
            limit=limit,
            only_open=only_open,
            exclude_incident_id=exclude_incident_id,
            min_similarity=min_similarity,
        )
        if exclude_incident_id is not None:
            with self._lock:
                self._matches[exclude_incident_id] = matches
        return matches

    def take(self, incident_id: str, references: tuple[str, ...]) -> list[dict]:
        with self._lock:
            matches = self._matches.pop(incident_id, [])
        indexed = {item.incident_id: item for item in matches}
        return [
            asdict(indexed[identity])
            for identity in dict.fromkeys(references)
            if identity in indexed
        ][:3]

    def index_incident(self, *_args, **_kwargs) -> None:
        raise RuntimeError("El contexto evaluativo es de solo lectura.")


def build_predict_fn(
    classifier: TriageClassifierPort,
    *,
    recording_store: RecordingSemanticStore | None = None,
    baseline: bool = False,
):
    """Conserva el resultado productivo y añade únicamente metadatos de evaluación."""

    def predict_fn(incident_id: str, raw_text: str) -> dict:
        if recording_store is not None:
            recording_store.reset(incident_id)
        result = classifier.classify(incident_id, raw_text)
        output = asdict(result)
        output["raw_strategy"] = result.strategy
        if baseline:
            output["strategy"] = "heuristic_baseline"
        output["similar_incident_ids"] = list(result.similar_incident_ids)
        output["retrieved_context"] = (
            recording_store.take(incident_id, result.similar_incident_ids)
            if recording_store is not None
            else []
        )
        return output

    return predict_fn


def feedback_metrics(
    cases: list[dict], name: str, identities: set[str]
) -> dict[str, float]:
    """Cuenta cobertura por identidad esperada; duplicados o errores no aprueban."""
    indexed = defaultdict(list)
    for case in cases:
        indexed[case["inputs"].get("incident_id")].append(case)
    completed = passed = 0
    for identity in identities:
        rows = indexed[identity]
        feedback = [
            item for row in rows for item in row["feedback"] if item["name"] == name
        ]
        if (
            len(rows) == 1
            and len(feedback) == 1
            and not feedback[0].get("error")
            and feedback[0]["value"] in ("yes", "no")
        ):
            completed += 1
            passed += feedback[0]["value"] == "yes"
    total = len(identities)
    return {
        f"{name}/coverage": completed / total,
        f"{name}/error_count": total - completed,
        f"{name}/pass_rate_total": passed / total,
        f"{name}/unexpected_case_count": len(set(indexed) - identities),
    }


def run_comparison(skip_judge: bool = False) -> list[dict]:
    """Compara ambas alternativas sobre una sola preparación del corpus dedicado."""
    os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"] = "1"
    os.environ["MLFLOW_GENAI_EVAL_MAX_SCORER_WORKERS"] = "1"
    data = load_triage_dataset()
    scorers = [severity_exact_match, team_exact_match, domain_contract_and_strategy]
    if not skip_judge:
        scorers.append(build_triage_rationale_judge())
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    experiment = mlflow.set_experiment(EXPERIMENT_NAME)
    identities = {item["inputs"]["incident_id"] for item in data}
    records = []
    with prepare_eval_environment() as environment:
        store = RecordingSemanticStore(environment.semantic_store)
        baseline = RuleBasedTriageClassifier(strategy="heuristic")
        agent = LangGraphTriageAgent(semantic_store=store)
        for name, classifier, is_baseline in (
            ("triage_rules_baseline", baseline, True),
            ("triage_langgraph_agent", agent, False),
        ):
            with mlflow.start_run(run_name=name) as run:
                mlflow.log_params(
                    {
                        "classifier": type(classifier).__name__,
                        "cases": len(data),
                        "judge_enabled": not skip_judge,
                        "agent_model": os.getenv(
                            "GEMINI_MODEL", "gemini-3.5-flash-lite"
                        ),
                        "judge_model": os.getenv(
                            "GEMINI_JUDGE_MODEL", "gemini-2.5-flash"
                        )
                        if not skip_judge
                        else "disabled",
                        "embedding_model": os.getenv(
                            "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"
                        ),
                        "dataset_sha256": hashlib.sha256(
                            DATASET_PATH.read_bytes()
                        ).hexdigest(),
                        "corpus_ids": ",".join(environment.seeded_ids),
                        "retrieval_min_similarity": 0.45,
                        "retrieval_limit": 3,
                        "embedding_dimensions": 768,
                        "evaluation_workers": 1,
                        "exploratory_case": "TRIAGE-10",
                        "judge_timeout_seconds": 60 if not skip_judge else 0,
                    }
                )
                if not skip_judge:
                    mlflow.log_param(
                        "judge_rubric_sha256",
                        hashlib.sha256(scorers[-1].instructions.encode()).hexdigest(),
                    )
                mlflow.log_artifact(str(DATASET_PATH), artifact_path="dataset")
                predict = build_predict_fn(
                    classifier,
                    recording_store=None if is_baseline else store,
                    baseline=is_baseline,
                )
                mlflow.genai.evaluate(
                    data=data, scorers=scorers, predict_fn=mlflow.trace(predict)
                )
                record = load_run_records(
                    experiment.experiment_id, [mlflow.get_run(run.info.run_id)]
                )[0]
                for evaluator in scorers:
                    mlflow.log_metrics(
                        feedback_metrics(record["cases"], evaluator.name, identities)
                    )
                mlflow.log_dict(
                    {"run_id": run.info.run_id, "cases": record["cases"]},
                    "evaluation/cases.json",
                )
                record["metrics"] = mlflow.get_run(run.info.run_id).data.metrics
                records.append(record)
            record["status"] = mlflow.get_run(run.info.run_id).info.status
    print(render_experiment_markdown(EXPERIMENT_NAME, records))
    return records


def _prediction_digest(cases: list[dict]) -> str:
    values = [{"inputs": case["inputs"], "outputs": case["outputs"]} for case in cases]
    values.sort(key=lambda item: item["inputs"]["incident_id"])
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def judge_existing_run(run_id: str) -> list[dict]:
    """Añade el juez una sola vez a trazas completas, conservando predicciones e IDs."""
    os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"] = "1"
    os.environ["MLFLOW_GENAI_EVAL_MAX_SCORER_WORKERS"] = "1"
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    experiment = mlflow.get_experiment_by_name(EXPERIMENT_NAME)
    source = mlflow.get_run(run_id)
    if (
        experiment is None
        or source.info.experiment_id != experiment.experiment_id
        or source.info.status != "FINISHED"
        or source.data.tags.get("mlflow.runName")
        not in {"triage_rules_baseline", "triage_langgraph_agent"}
        or source.data.params.get("dataset_sha256")
        != hashlib.sha256(DATASET_PATH.read_bytes()).hexdigest()
    ):
        raise ValueError(
            "La corrida no corresponde a la referencia actual o está incompleta."
        )
    traces = mlflow.search_traces(
        locations=[experiment.experiment_id],
        run_id=run_id,
        return_type="list",
        flush=True,
    )
    expected = {row["inputs"]["incident_id"] for row in load_triage_dataset()}
    paired = [(trace, normalize_trace(trace)) for trace in traces]
    paired = [
        (trace, row)
        for trace, row in paired
        if isinstance(row["inputs"], dict) and "incident_id" in row["inputs"]
    ]
    cases = [row for _trace, row in paired]
    if (
        len(cases) != 10
        or {row["inputs"]["incident_id"] for row in cases} != expected
        or any(not isinstance(row["outputs"], dict) for row in cases)
    ):
        raise ValueError("Se requieren diez predicciones únicas y completas.")
    if any(
        item["name"] == "triage_rationale_quality"
        for row in cases
        for item in row["feedback"]
    ):
        raise ValueError(
            "La corrida ya tiene valoraciones del juez; no se duplican ni sustituyen."
        )
    digest = _prediction_digest(cases)
    judge = build_triage_rationale_judge()
    if source.data.params.get("posthoc_judge_model", judge.model) != judge.model:
        raise ValueError("El modelo de esta etapa ya está fijado en la corrida.")
    with mlflow.start_run(run_id=run_id):
        mlflow.log_param("posthoc_judge_model", judge.model)
        mlflow.log_param("posthoc_prediction_sha256", digest)
        mlflow.log_param(
            "posthoc_judge_rubric_sha256",
            hashlib.sha256(judge.instructions.encode()).hexdigest(),
        )
        mlflow.set_tag("judge_stage", "running")
        mlflow.genai.evaluate(data=[trace for trace, _row in paired], scorers=[judge])
        record = load_run_records(experiment.experiment_id, [mlflow.get_run(run_id)])[0]
        if _prediction_digest(record["cases"]) != digest:
            raise ValueError("Las predicciones cambiaron durante la evaluación.")
        metrics = feedback_metrics(record["cases"], judge.name, expected)
        mlflow.log_metrics(metrics)
        complete = (
            metrics[f"{judge.name}/error_count"]
            == metrics[f"{judge.name}/unexpected_case_count"]
            == 0
        )
        mlflow.set_tag("judge_stage", "complete" if complete else "incomplete")
        mlflow.log_dict(
            {"run_id": run_id, "cases": record["cases"]}, "evaluation/judged_cases.json"
        )
    record["status"] = mlflow.get_run(run_id).info.status
    record["metrics"] = mlflow.get_run(run_id).data.metrics
    print(render_experiment_markdown(EXPERIMENT_NAME, [record]))
    return [record]


def main() -> int:
    """Entrada CLI con errores sanitizados y salida incompleta identificada."""
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--skip-judge", action="store_true")
    mode.add_argument("--judge-existing", metavar="RUN_ID")
    args = parser.parse_args()
    try:
        records = (
            judge_existing_run(args.judge_existing)
            if args.judge_existing
            else run_comparison(args.skip_judge)
        )
        return int(
            any(
                value > 0
                for record in records
                for key, value in record["metrics"].items()
                if key.endswith(("/error_count", "/unexpected_case_count"))
            )
        )
    except Exception as error:
        print(
            f"Evaluación de triaje incompleta ({type(error).__name__}); comprueba configuración y servicios.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
