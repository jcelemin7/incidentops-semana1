"""Fachada y demostración del SLA; el cálculo vive en el dominio."""

from datetime import datetime

from src.domain.models import Incident
from src.domain.sla_calculator import (
    SLA_POLICY_TABLE,
    evaluate_sla_status,
    get_sla_rule_for_severity,
)

__all__ = ["SLA_POLICY_TABLE", "evaluate_sla_status", "get_sla_rule_for_severity"]


def _run_demo() -> None:
    """Demuestra resultados comprobados con al menos cinco casos borde."""
    scenarios = [
        ("P2: viernes 17:00 → lunes 09:00", "P2", datetime(2026, 11, 6, 17), datetime(2026, 11, 9, 9), 120),
        ("P2: viernes 18:30 → lunes 08:30", "P2", datetime(2026, 11, 6, 18, 30), datetime(2026, 11, 9, 8, 30), 30),
        ("P2: sábado 10:00 → lunes 09:00", "P2", datetime(2026, 11, 7, 10), datetime(2026, 11, 9, 9), 60),
        ("P3: dos semanas y fines de semana", "P3", datetime(2026, 11, 6, 17), datetime(2026, 11, 23, 9), 6120),
        ("P0: viernes 18:30 → lunes 08:30 (24/7)", "P0", datetime(2026, 11, 6, 18, 30), datetime(2026, 11, 9, 8, 30), 3720),
        ("P1: lunes 09:00 → lunes 12:00 (24/7)", "P1", datetime(2026, 11, 9, 9), datetime(2026, 11, 9, 12), 180),
    ]
    print("=== Pruebas de demostración del cálculo SLA ===")
    for index, (label, severity, start, end, expected) in enumerate(scenarios, start=1):
        incident = Incident(
            incident_id=f"INC-DEMO-{index}", title="Caso de prueba", component="reporting-api",
            severity=severity, status="OPEN", created_at=start,
        )
        result = evaluate_sla_status(incident, end)
        if result.elapsed_minutes != expected:
            raise RuntimeError(f"Resultado SLA inesperado en la demostración: {label}")
        print(f"OK | {label}: {result.elapsed_minutes} min (esperados: {expected})")


if __name__ == "__main__":
    _run_demo()
