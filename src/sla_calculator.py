"""Cálculo determinista de SLA: tiempo 24/7 o minutos laborales L–V 08:00–18:00.

Las fechas deben ser ambas naïve (zona local de la operación) o ambas aware.
Si incluyen zona, la de creación define el calendario laboral y la fecha final
se convierte a esa zona. Los festivos no están contemplados por el enunciado.
"""

from datetime import datetime, time, timedelta, timezone
from typing import Dict

from src.models import Incident, SLAEvaluation, SLARule, SeverityLevel

SLA_POLICY_TABLE: Dict[SeverityLevel, SLARule] = {
    "P0": SLARule(severity="P0", max_resolution_minutes=60, operates_24x7=True),
    "P1": SLARule(severity="P1", max_resolution_minutes=240, operates_24x7=True),
    "P2": SLARule(severity="P2", max_resolution_minutes=480, operates_24x7=False),
    "P3": SLARule(severity="P3", max_resolution_minutes=1440, operates_24x7=False),
}


def get_sla_rule_for_severity(severity: SeverityLevel) -> SLARule:
    """Obtiene la regla de SLA; rechaza severidades desconocidas."""
    if severity not in SLA_POLICY_TABLE:
        raise ValueError(f"Severidad no válida: {severity}")
    return SLA_POLICY_TABLE[severity]


def _is_aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


def _elapsed_seconds(start: datetime, end: datetime) -> float:
    """Resta instantes con cuidado de transiciones de horario de verano."""
    if _is_aware(start):
        return (end.astimezone(timezone.utc) - start.astimezone(timezone.utc)).total_seconds()
    return (end - start).total_seconds()


def _business_seconds(start: datetime, end: datetime) -> float:
    """Suma intersecciones con [08:00, 18:00) de lunes a viernes en O(D)."""
    seconds = 0.0
    current_day = start.date()
    last_day = end.date()
    tz = start.tzinfo

    while current_day <= last_day:
        if current_day.weekday() < 5:
            day_open = datetime.combine(current_day, time(8, 0), tzinfo=tz)
            day_close = datetime.combine(current_day, time(18, 0), tzinfo=tz)
            overlap_start = max(start, day_open)
            overlap_end = min(end, day_close)
            if overlap_end > overlap_start:
                seconds += _elapsed_seconds(overlap_start, overlap_end)
        current_day += timedelta(days=1)

    return seconds


def evaluate_sla_status(incident: Incident, reference_time: datetime) -> SLAEvaluation:
    """Evalúa SLA sin modificar la firma pública original.

    Si existe resolved_at, se mide hasta el cierre. La bandera de escalamiento
    solo aplica a incidentes abiertos, aunque su SLA ya esté vencido.
    """
    rule = get_sla_rule_for_severity(incident.severity)
    end_time = incident.resolved_at or reference_time

    if _is_aware(incident.created_at) != _is_aware(end_time):
        raise ValueError("created_at y la fecha final deben tener ambas zona o carecer de ella.")
    if _is_aware(incident.created_at):
        end_time = end_time.astimezone(incident.created_at.tzinfo)
    if _elapsed_seconds(incident.created_at, end_time) < 0:
        raise ValueError("El tiempo de referencia no puede ser anterior a la creación.")

    if rule.operates_24x7:
        seconds = _elapsed_seconds(incident.created_at, end_time)
    else:
        seconds = _business_seconds(incident.created_at, end_time)

    # Minutos completos para mostrar, segundos reales para no perder brechas
    # ni umbrales durante los últimos 59 segundos de cada minuto.
    elapsed_minutes = int(seconds // 60)
    remaining_minutes = rule.max_resolution_minutes - elapsed_minutes
    is_breached = seconds > (rule.max_resolution_minutes * 60)
    is_unresolved = incident.status != "RESOLVED" and incident.resolved_at is None
    requires_escalation = is_unresolved and (
        seconds >= rule.max_resolution_minutes * rule.escalation_threshold_ratio * 60
        or is_breached
    )

    return SLAEvaluation(
        incident_id=incident.incident_id,
        severity=incident.severity,
        elapsed_minutes=elapsed_minutes,
        allowed_minutes=rule.max_resolution_minutes,
        remaining_minutes=remaining_minutes,
        is_breached=is_breached,
        requires_escalation=requires_escalation,
    )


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
        assert result.elapsed_minutes == expected, (label, result.elapsed_minutes, expected)
        print(f"OK | {label}: {result.elapsed_minutes} min (esperados: {expected})")


if __name__ == "__main__":
    _run_demo()
