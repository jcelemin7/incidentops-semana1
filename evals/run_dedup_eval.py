"""Comparación experimental sobre un corpus fijo, fuera del runtime operativo."""

import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import mlflow

from evals import configure_console
from evals.scorers.dedup_scorers import (
    build_dedup_rationale_judge,
    duplicate_decision_exact,
    short_circuit_strategy,
)
from evals.seed_corpus import SEED_IDS, prepare_eval_environment
from src.adapters.outbound.langgraph_duplicate_detector import (
    HeuristicDuplicateDetector,
    LangGraphDuplicateDetector,
)
from src.application.ports import DuplicateDetectorPort

EXPERIMENT_NAME = "incidentops-dedup-evals"
DATASET_PATH = Path(__file__).parent / "datasets/dedup_golden.json"
INPUT_FIELDS = {"incident_id", "title", "raw_text", "duplicate_group_key"}
CATEGORIES = {"lexical_duplicate", "paraphrased_duplicate", "false_positive_trap", "unique_incident"}


def load_dedup_dataset(path: str | Path = DATASET_PATH) -> list[dict]:
    """Valida los ocho casos y entrega solo los campos consumidos por MLflow."""
    cases = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(cases, list) or len(cases) != 8:
        raise ValueError("El golden dataset debe contener ocho casos.")
    case_ids, incident_ids = set(), set()
    for case in cases:
        if set(case) != {"case_id", "category", "inputs", "expectations"}:
            raise ValueError("Esquema de caso inválido.")
        inputs, expected = case["inputs"], case["expectations"]
        if set(inputs) != INPUT_FIELDS or not all(isinstance(value, str) and value.strip() for value in inputs.values()):
            raise ValueError("Las entradas deben contener exactamente cuatro textos no vacíos.")
        if set(expected) != {"is_duplicate", "duplicate_of", "expected_agent_strategy", "notes"}:
            raise ValueError("Esquema de expectativas inválido.")
        if (not isinstance(expected["is_duplicate"], bool)
                or not isinstance(expected["duplicate_of"], list)
                or not all(identity in SEED_IDS for identity in expected["duplicate_of"])
                or expected["is_duplicate"] != bool(expected["duplicate_of"])
                or not isinstance(expected["notes"], str) or not expected["notes"].strip()):
            raise ValueError("Expectativas de negocio inválidas.")
        strategy = "semantic_short_circuit" if case["category"] == "unique_incident" else "langgraph_semantic_agent"
        if expected["expected_agent_strategy"] != strategy:
            raise ValueError("Estrategia de referencia inválida.")
        if case["case_id"] in case_ids or inputs["incident_id"] in incident_ids or inputs["incident_id"] in SEED_IDS:
            raise ValueError("Las consultas deben tener identidades distintas y no pertenecer al corpus.")
        case_ids.add(case["case_id"])
        incident_ids.add(inputs["incident_id"])
    if Counter(case["category"] for case in cases) != Counter({name: 2 for name in CATEGORIES}):
        raise ValueError("Se requieren dos casos por cada categoría.")
    return [{"inputs": case["inputs"], "expectations": case["expectations"]} for case in cases]


def build_predict_fn(detector: DuplicateDetectorPort):
    """Inyecta el detector sin guardar ni indexar las consultas de evaluación."""
    def predict_fn(incident_id: str, title: str, raw_text: str, duplicate_group_key: str) -> dict:
        result = asdict(detector.detect_open_duplicates(incident_id, title, raw_text, duplicate_group_key))
        result["raw_strategy"] = result["strategy"]
        if result["strategy"] == "semantic_llm_verified":
            result["strategy"] = "langgraph_semantic_agent"
        return result

    return predict_fn


def run_comparison(skip_judge: bool = False) -> list[dict]:
    """Prepara una vez el corpus y registra ambas alternativas bajo las mismas condiciones."""
    from evals.inspect_eval import load_run_records, render_experiment_markdown

    os.environ.setdefault("MLFLOW_GENAI_EVAL_MAX_WORKERS", "1")
    os.environ.setdefault("MLFLOW_GENAI_EVAL_MAX_SCORER_WORKERS", "1")
    data = load_dedup_dataset()
    scorers = [duplicate_decision_exact, short_circuit_strategy]
    if not skip_judge:
        scorers.append(build_dedup_rationale_judge())
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    experiment = mlflow.set_experiment(EXPERIMENT_NAME)
    records = []
    with prepare_eval_environment() as environment:
        baseline = HeuristicDuplicateDetector(environment.repository)
        agent = LangGraphDuplicateDetector(environment.semantic_store, baseline)
        for name, detector in (("dedup_heuristic_baseline", baseline), ("dedup_langgraph_agent", agent)):
            with mlflow.start_run(run_name=name) as run:
                mlflow.log_params({
                    "detector": type(detector).__name__, "judge_enabled": not skip_judge,
                    "agent_model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                    "embedding_model": os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
                    "judge_model": os.getenv("GEMINI_JUDGE_MODEL", "gemini-2.5-flash") if not skip_judge else "disabled",
                    "dataset_sha256": hashlib.sha256(DATASET_PATH.read_bytes()).hexdigest(),
                    "corpus_ids": ",".join(environment.seeded_ids), "cases": len(data),
                    "retrieval_min_similarity": 0.50, "retrieval_limit": 5,
                    "embedding_dimensions": 768, "evaluation_workers": os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"],
                })
                mlflow.log_artifact(str(DATASET_PATH), artifact_path="dataset")
                # La frontera externa conserva el contrato; autolog captura llamadas internas.
                predict_fn = mlflow.trace(build_predict_fn(detector))
                mlflow.genai.evaluate(data=data, scorers=scorers, predict_fn=predict_fn)
                record = load_run_records(experiment.experiment_id, [mlflow.get_run(run.info.run_id)])[0]
                for scorer in scorers:
                    feedback = [item for case in record["cases"] for item in case["feedback"] if item["name"] == scorer.name]
                    completed = sum(item["value"] in ("yes", "no") for item in feedback)
                    passed = sum(item["value"] == "yes" for item in feedback)
                    mlflow.log_metrics({f"{scorer.name}/coverage": completed / len(data),
                                        f"{scorer.name}/error_count": len(data) - completed,
                                        f"{scorer.name}/pass_rate_total": passed / len(data)})
                record["metrics"] = mlflow.get_run(run.info.run_id).data.metrics
                records.append(record)
            record["status"] = mlflow.get_run(run.info.run_id).info.status
    print(render_experiment_markdown(EXPERIMENT_NAME, records))
    return records


def main() -> int:
    """Entrada local; los errores públicos no contienen credenciales ni DSN."""
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-judge", action="store_true", help="Omite el juez externo.")
    args = parser.parse_args()
    try:
        records = run_comparison(args.skip_judge)
        incomplete = any(value > 0 for record in records for key, value in record["metrics"].items() if key.endswith("/error_count"))
        return 1 if incomplete else 0
    except Exception as error:
        print(f"Evaluación incompleta ({type(error).__name__}); comprueba configuración y servicios locales.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
