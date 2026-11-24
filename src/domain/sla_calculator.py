"""Cálculo determinista de SLA: tiempo 24/7 o minutos laborales L–V 08:00–18:00.

Las fechas naïve representan hora de Colombia (UTC-05:00). Las fechas aware
conservan su instante; la zona de creación define el calendario laboral y la
fecha final se convierte a esa zona. No se excluyen festivos.
"""

from datetime import datetime, time, timedelta, timezone
from typing import Dict

from src.domain.models import Incident, SeverityLevel, SLAEvaluation, SLARule

OPERATIONAL_TIMEZONE = timezone(timedelta(hours=-5), name="UTC-05:00")


def normalize_datetime(value: datetime) -> datetime:
    """Explicita Colombia para fechas sin zona sin cambiar instantes aware."""
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=OPERATIONAL_TIMEZONE)
    return value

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
    start_time = normalize_datetime(incident.created_at)
    end_time = normalize_datetime(reference_time).astimezone(start_time.tzinfo)
    if _elapsed_seconds(start_time, end_time) < 0:
        raise ValueError("El tiempo de referencia no puede ser anterior a la creación.")
    if (incident.status == "RESOLVED") != (incident.resolved_at is not None):
        raise ValueError("El estado y la fecha de resolución deben ser coherentes.")
    if incident.resolved_at is not None:
        resolved = normalize_datetime(incident.resolved_at).astimezone(start_time.tzinfo)
        if _elapsed_seconds(start_time, resolved) < 0:
            raise ValueError("La resolución no puede preceder a la creación.")
        if _elapsed_seconds(resolved, end_time) >= 0:
            end_time = resolved

    if rule.operates_24x7:
        seconds = _elapsed_seconds(start_time, end_time)
    else:
        seconds = _business_seconds(start_time, end_time)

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
