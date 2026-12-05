"""Inspección de corridas y veredictos mediante consola o Markdown."""

import argparse
import json
import os
import sys
from pathlib import Path

import mlflow

from evals import configure_console


def select_latest_runs(runs: list, run_name: str | None = None) -> list:
    """Selecciona la corrida más reciente de cada nombre, con orden estable."""
    latest = {}
    for run in sorted(runs, key=lambda item: (item.info.start_time or 0, item.info.run_id), reverse=True):
        name = run.data.tags.get("mlflow.runName", run.info.run_id)
        if run_name is None or name == run_name:
            latest.setdefault(name, run)
    return [latest[name] for name in sorted(latest)]


def _decode(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return value
    return value


def normalize_trace(trace) -> dict:
    """Extrae entradas, expectativas y Feedback públicos del SDK instalado."""
    row = trace.to_pandas_dataframe_row()
    expectations, feedback = {}, []
    for assessment in row.get("assessments", []):
        name = assessment.get("assessment_name", assessment.get("name", "unknown"))
        if "expectation" in assessment:
            expected = assessment["expectation"]
            expectations[name] = (_decode(expected["serialized_value"].get("value"))
                                  if "serialized_value" in expected else expected.get("value"))
        if "feedback" in assessment or assessment.get("error"):
            result = assessment.get("feedback", {})
            feedback.append({"name": name, "value": result.get("value"),
                             "rationale": assessment.get("rationale", ""),
                             "error": assessment.get("error") or result.get("error")})
    return {"inputs": _decode(row.get("request")) or {}, "outputs": _decode(row.get("response")),
            "expectations": expectations, "feedback": feedback, "state": str(row.get("state", ""))}


def load_run_records(experiment_id: str, runs: list) -> list[dict]:
    """Consulta trazas por corrida sin mezclar versiones históricas del experimento."""
    records = []
    for run in runs:
        traces = mlflow.search_traces(locations=[experiment_id], run_id=run.info.run_id, return_type="list", flush=True)
        cases = [normalize_trace(trace) for trace in traces]
        cases = [case for case in cases if isinstance(case["inputs"], dict) and "incident_id" in case["inputs"]]
        records.append({"run_name": run.data.tags.get("mlflow.runName", run.info.run_id),
                        "run_id": run.info.run_id, "status": run.info.status,
                        "metrics": run.data.metrics, "params": run.data.params,
                        "cases": cases})
    return records


def render_experiment_markdown(experiment: str, runs: list[dict]) -> str:
    """Renderiza datos ya cargados sin depender de red, reloj ni servidor."""
    def text(value) -> str:
        return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")

    def code(value) -> str:
        return "```json\n" + json.dumps(value, ensure_ascii=False, indent=2).replace("```", "\\u0060\\u0060\\u0060") + "\n```"

    metrics = sorted({key for run in runs for key in run["metrics"] if key.endswith("/mean")})
    lines = [f"# {experiment}", "", "| Corrida | " + " | ".join(metrics) + " |",
             "| --- | " + " | ".join("---" for _ in metrics) + " |"]
    for run in runs:
        values = [f"{run['metrics'][key]:.3f}" if key in run["metrics"] else "—" for key in metrics]
        lines.append("| " + text(run["run_name"]) + " | " + " | ".join(values) + " |")
    for run in runs:
        lines += ["", f"## {run['run_name']}", "", f"Run: `{run['run_id']}`. Estado: {run.get('status', 'unknown')}."]
        coverage = {key: value for key, value in run["metrics"].items() if key.endswith(("/coverage", "/error_count", "/pass_rate_total"))}
        lines += ["", "Cobertura, errores y proporción sobre todos los casos:", "", code(coverage)]
        for case in sorted(run["cases"], key=lambda item: str(item["inputs"].get("incident_id", ""))):
            lines += ["", f"### {case['inputs'].get('incident_id', 'sin identidad')}", "", "Entrada:", "", code(case["inputs"]),
                      "", "Salida (incluye rationale):", "", code(case["outputs"]),
                      "", "Expectativas:", "", code(case["expectations"]),
                      "", "| Feedback | Valor | Rationale / error |", "| --- | --- | --- |"]
            for feedback in case["feedback"]:
                reason = feedback.get("rationale") or feedback.get("error") or "Sin justificación"
                if isinstance(reason, dict):
                    reason = f"{reason.get('error_code', 'ERROR')}: {reason.get('error_message', 'Sin detalle')}"
                lines.append(f"| {text(feedback['name'])} | {text(feedback['value'])} | {text(reason)} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    """Selecciona últimas corridas y exporta opcionalmente una copia temporal."""
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", default="incidentops-dedup-evals")
    parser.add_argument("--run-name")
    parser.add_argument("--tracking-uri", default=os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        mlflow.set_tracking_uri(args.tracking_uri)
        experiment = mlflow.get_experiment_by_name(args.experiment)
        if experiment is None:
            raise ValueError("Experimento inexistente.")
        runs = mlflow.search_runs(experiment_ids=[experiment.experiment_id], output_format="list", order_by=["start_time DESC"])
        selected = select_latest_runs(runs, args.run_name)
        if not selected:
            raise ValueError("No hay corridas coincidentes.")
        report = render_experiment_markdown(args.experiment, load_run_records(experiment.experiment_id, selected))
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(report, encoding="utf-8")
        print(report)
        return 0
    except Exception as error:
        print(f"Inspección incompleta ({type(error).__name__}); comprueba servidor, experimento y corrida.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
