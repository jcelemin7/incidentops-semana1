"""Fachada y demostración del triaje; las reglas viven en el dominio."""

import json
from pathlib import Path
from typing import Dict, List

from src.domain.triage_rules import classify_incident_report

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DATA_PATH = PROJECT_ROOT / "data" / "sample_incidents.json"


def _run_triage_audit() -> None:
    """Muestra clasificación, equipo y grupo para los diez casos canónicos."""
    incidents: List[Dict[str, str]] = json.loads(SAMPLE_DATA_PATH.read_text(encoding="utf-8"))

    print("=== Auditoría del Motor de Triaje Refactorizado ===")
    print(f"{'ID':<10} | {'Sev.':<4} | {'Componente':<19} | {'Equipo':<13} | Clave duplicados")
    print("-" * 111)
    for item in incidents:
        result = classify_incident_report(item["id"], item["raw_text"])
        print(
            f"{result.incident_id:<10} | {result.severity:<4} | {result.component:<19} | "
            f"{result.recommended_team:<13} | {result.duplicate_group_key}"
        )
    print("-" * 111)
    print("Nota: la clave identifica candidatos a duplicidad, no confirma la causa raíz.")


if __name__ == "__main__":
    _run_triage_audit()
