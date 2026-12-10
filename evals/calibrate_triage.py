"""Revisión ciega y calibración del juez con diez etiquetas humanas reales."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import mlflow

from evals import configure_console
from evals.inspect_eval import load_run_records
from evals.run_triage_eval import CASE_IDS, DATASET_PATH, EXPERIMENT_NAME


def _case_index(cases: list[dict]) -> dict:
    reference = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    identities = {item["inputs"]["incident_id"]: item["case_id"] for item in reference}
    indexed = {}
    for case in cases:
        identity = case["inputs"].get("incident_id")
        case_id = identities.get(identity)
        if (
            case_id is None
            or case_id in indexed
            or not isinstance(case.get("outputs"), dict)
        ):
            raise ValueError(
                "Se necesitan diez salidas únicas de la referencia actual."
            )
        if (
            not isinstance(case["outputs"].get("rationale"), str)
            or not case["outputs"]["rationale"].strip()
        ):
            raise ValueError("Toda salida debe conservar una justificación real.")
        indexed[case_id] = case
    if set(indexed) != set(CASE_IDS):
        raise ValueError("Faltan casos para completar la revisión.")
    return indexed


def calculate_calibration(cases: list[dict], labels: dict, run_id: str) -> dict:
    """Calcula una matriz verificable; nunca rellena etiquetas ni resultados ausentes."""
    indexed = _case_index(cases)
    if (
        not isinstance(run_id, str)
        or not run_id.strip()
        or labels.get("run_id") != run_id
    ):
        raise ValueError("Las etiquetas deben pertenecer a la corrida indicada.")
    if (
        set(labels) != {"run_id", "cases"}
        or not isinstance(labels["cases"], list)
        or len(labels["cases"]) != 10
    ):
        raise ValueError("Se requieren exactamente diez valoraciones humanas.")
    human = {}
    for item in labels["cases"]:
        if not isinstance(item, dict) or set(item) != {
            "case_id",
            "human_verdict",
            "comment",
        }:
            raise ValueError("Esquema de etiqueta humana inválido.")
        case_id = item["case_id"]
        if (
            not isinstance(case_id, str)
            or case_id not in CASE_IDS
            or case_id in human
            or item["human_verdict"] not in ("yes", "no")
            or not isinstance(item["comment"], str)
        ):
            raise ValueError("Valoración humana ausente, inválida o repetida.")
        human[case_id] = item
    matrix = {"TP": 0, "TN": 0, "FP": 0, "FN": 0}
    rows = []
    for case_id in CASE_IDS:
        case = indexed[case_id]
        feedback = [
            item
            for item in case["feedback"]
            if item["name"] == "triage_rationale_quality"
        ]
        if (
            len(feedback) != 1
            or feedback[0]["value"] not in ("yes", "no")
            or feedback[0].get("error")
        ):
            raise ValueError(
                "La calibración requiere diez veredictos válidos del juez."
            )
        h, j = human[case_id]["human_verdict"], feedback[0]["value"]
        key = (
            "TP"
            if h == j == "yes"
            else "TN"
            if h == j == "no"
            else "FP"
            if h == "no"
            else "FN"
        )
        matrix[key] += 1
        rows.append(
            {
                "case_id": case_id,
                "human_verdict": h,
                "judge_verdict": j,
                "agreement": h == j,
                "severity": case["outputs"].get("severity"),
                "recommended_team": case["outputs"].get("recommended_team"),
                "comment": human[case_id]["comment"],
                "judge_rationale": feedback[0].get("rationale", ""),
            }
        )
    agreement = (matrix["TP"] + matrix["TN"]) / 10
    human_yes = matrix["TP"] + matrix["FN"]
    judge_yes = matrix["TP"] + matrix["FP"]
    expected = (human_yes * judge_yes + (10 - human_yes) * (10 - judge_yes)) / 100
    return {
        "run_id": run_id,
        "matrix": matrix,
        "agreement": agreement,
        "kappa": None if expected == 1 else (agreement - expected) / (1 - expected),
        "rows": rows,
    }


def render_blind_review(cases: list[dict], run_id: str) -> str:
    """Presenta evidencia y explicación sin anclar al revisor al veredicto automático."""
    indexed = _case_index(cases)
    lines = [
        "# Revisión de justificaciones",
        "",
        f"Corrida: `{run_id}`.",
        "",
        "Valora yes/no según evidencia, coherencia de severidad/equipo y ausencia de causas inventadas.",
        "Las hipótesis deben identificarse como inciertas; el contexto no prueba impacto global.",
    ]
    for case_id in CASE_IDS:
        case = indexed[case_id]
        evidence = {
            key: case["outputs"].get(key)
            for key in (
                "severity",
                "recommended_team",
                "rationale",
                "retrieved_context",
            )
        }
        evidence["report"] = case["inputs"]["raw_text"]
        lines += [
            "",
            f"## {case_id}",
            "",
            "```json",
            json.dumps(evidence, ensure_ascii=False, indent=2),
            "```",
        ]
    return "\n".join(lines) + "\n"


def load_agent_cases(run_id: str) -> list[dict]:
    """Rechaza mezclar experimentos, versiones de referencia o corridas sin terminar."""
    run = mlflow.get_run(run_id)
    experiment = mlflow.get_experiment_by_name(EXPERIMENT_NAME)
    if (
        experiment is None
        or run.info.experiment_id != experiment.experiment_id
        or run.data.tags.get("mlflow.runName") != "triage_langgraph_agent"
        or run.info.status != "FINISHED"
        or run.data.params.get("dataset_sha256")
        != hashlib.sha256(DATASET_PATH.read_bytes()).hexdigest()
    ):
        raise ValueError("La corrida no corresponde al agente y referencia actuales.")
    cases = load_run_records(experiment.experiment_id, [run])[0]["cases"]
    _case_index(cases)
    return cases


def main() -> int:
    """Genera un formulario pendiente o calcula con etiquetas explícitas, sin IA adicional."""
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--labels", type=Path)
    parser.add_argument(
        "--output", type=Path, default=Path(".test-artifacts/evals/triage-calibration")
    )
    args = parser.parse_args()
    try:
        mlflow.set_tracking_uri(
            os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
        )
        cases = load_agent_cases(args.run_id)
        target = args.output / "human_labels.json"
        if (
            target.exists()
            and json.loads(target.read_text(encoding="utf-8")).get("run_id")
            != args.run_id
        ):
            raise ValueError("El formulario existente pertenece a otra corrida.")
        result = None
        if args.labels:
            result = calculate_calibration(
                cases, json.loads(args.labels.read_text(encoding="utf-8")), args.run_id
            )
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "blind_review.md").write_text(
            render_blind_review(cases, args.run_id), encoding="utf-8"
        )
        if result is not None:
            (args.output / "calibration_result.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            if not target.exists():
                form = {
                    "run_id": args.run_id,
                    "cases": [
                        {"case_id": identity, "human_verdict": None, "comment": ""}
                        for identity in CASE_IDS
                    ],
                }
                target.write_text(
                    json.dumps(form, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            print(
                f"Formulario conservado en {target}; calibración pendiente de diez valoraciones humanas."
            )
        return 0
    except Exception as error:
        print(
            f"Calibración incompleta ({type(error).__name__}); comprueba corrida, cobertura y etiquetas.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
