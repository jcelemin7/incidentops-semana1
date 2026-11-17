"""Motor de triaje determinista de IncidentOps.

Clasifica por impacto y evidencia del evento, no por urgencia expresada. La clave
componente:síntoma indica candidatos a correlación; nunca confirma por sí sola
que dos tickets sean el mismo evento (también importa ventana temporal/causa).
"""

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Dict, List

from src.models import RecommendedTeam, SeverityLevel, TriageResult

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DATA_PATH = PROJECT_ROOT / "data" / "sample_incidents.json"

_TEAM_BY_COMPONENT: Dict[str, RecommendedTeam] = {
    "payments-gateway": "Backend-Core",
    "auth-identity": "Security-IAM",
    "database-cluster": "Data-DBA",
    "infra-certificates": "Platform-SRE",
    "frontend-ui": "Backend-Core",
    "reporting-api": "Backend-Core",
}


def _normalize(raw_text: str) -> str:
    """Uniforma acentos, mayúsculas y espacios sin destruir porcentajes/IDs."""
    lower = unicodedata.normalize("NFKD", raw_text.casefold())
    no_accents = "".join(char for char in lower if not unicodedata.combining(char))
    return " ".join(no_accents.split())


def _contains(text: str, *patterns: str) -> bool:
    return any(pattern in text for pattern in patterns)


def _highest_percentage(text: str) -> float:
    """Extrae porcentajes para evitar reconocer un único literal '94%'."""
    values = re.findall(r"(?<!\d)(\d{1,3}(?:[.,]\d+)?)\s*%", text)
    return max((float(value.replace(",", ".")) for value in values), default=0.0)


def _has_cross_tenant_exposure(text: str) -> bool:
    scope = _contains(text, "company_id", "tenant", "organizacion", "empresa")
    foreign = _contains(
        text, "otra organizacion", "otra empresa", "otras empresas",
        "entre empresas", "otro cliente", "otros clientes", "datos ajenos",
    )
    data_exposure = _contains(
        text, "visualiz", "factura", "documento", "expos", "datos", "acceder",
    )
    return scope and foreign and data_exposure


def _is_systemic_payments_failure(text: str) -> bool:
    payment = _contains(text, "pago", "cobro", "tarjeta", "pasarela", "gateway")
    error = "502" in text or _contains(text, "sin poder cobrar", "servicio caido")
    systemic = _contains(
        text, "todas las transacciones", "ningun comercio", "ninguna transaccion",
        "nuestros clientes", "todos los comercios", "global", "masiva",
        "cayo la pasarela", "cayo el gateway", "cayo el servicio",
    )
    return payment and error and systemic


def classify_incident_report(incident_id: str, raw_text: str) -> TriageResult:
    """Clasifica por alcance comprobable, equipo competente y síntoma estable.

    P0: interrupción sistémica de pagos o exposición de datos entre organizaciones.
    P1: saturación grave de infraestructura de BD compartida (>90%) con timeouts.
    P2: impacto individual o degradación no crítica, sin caída total.
    P3: solicitud cosmética o mantenimiento preventivo en staging.

    Para texto que no coincida, la prioridad queda provisionalmente P2 y la clave
    usa un identificador del contenido para evitar agrupar casos desconocidos.
    """
    if not incident_id.strip() or not raw_text.strip():
        raise ValueError("Se requieren incident_id y raw_text no vacíos.")

    text = _normalize(raw_text)
    severity: SeverityLevel
    component: str
    symptom: str
    rationale: str

    # Prioridad de seguridad sobre palabras inocuas ('PDF', 'reporte', 'hoy').
    if _has_cross_tenant_exposure(text):
        severity, component, symptom = "P0", "reporting-api", "cross-tenant-exposure"
        rationale = "Acceso reportado a datos de otra organización: riesgo de aislamiento P0."
    elif _is_systemic_payments_failure(text):
        severity, component, symptom = "P0", "payments-gateway", "http-502-payments"
        rationale = "HTTP 502 en cobros con evidencia de interrupción compartida: P0."
    elif (
        _contains(text, "postgresql", "base de datos", "pool de conexiones")
        and _contains(text, "conexion", "pool")
        and _highest_percentage(text) > 90.0
        and _contains(text, "timeout", "saturacion", "intermitente")
    ):
        severity, component, symptom = "P1", "database-cluster", "connection-pool-exhaustion"
        rationale = "Pool de base de datos sobre 90% y timeouts; riesgo de caída compartida: P1."
    elif _contains(text, "staging", "preproduccion") and _contains(
        text, "certificado", "tls", "rotacion"
    ):
        severity, component, symptom = "P3", "infra-certificates", "certificate-rotation"
        rationale = "Rotación preventiva de certificado fuera de producción: P3."
    elif _contains(text, "boton", "color", "cosmetico", "apariencia") and _contains(
        text, "color", "estilo", "visual", "resalta", "cosmetico"
    ):
        severity, component, symptom = "P3", "frontend-ui", "cosmetic-change"
        rationale = "Petición visual sin impacto operativo en el servicio: P3."
    elif _contains(text, "cuenta", "ingresar", "inicio de sesion") and _contains(
        text, "bloqueada", "bloqueado", "no puedo ingresar", "intentos"
    ):
        severity, component, symptom = "P2", "auth-identity", "individual-account-lockout"
        rationale = "Bloqueo de acceso de un usuario, sin evidencia de caída general: P2."
    elif _contains(text, "502") and _contains(text, "pago", "cobro", "pasarela", "gateway"):
        severity, component, symptom = "P2", "payments-gateway", "http-502-payments-unconfirmed"
        rationale = "Error de pago reportado sin evidencia de caída global; verificar alcance: P2 provisional."
    elif _contains(text, "tarda", "lenta", "lento", "segundos", "pensando", "latencia"):
        severity = "P2"
        component = "reporting-api"
        if re.search(r"(?<!\d)10[.,]?000(?!\d)", text):
            symptom = "slow-list-10k"
            rationale = "Consulta/listado lento con 10 000 registros, sin indisponibilidad: P2."
        elif _contains(text, "excel", "exportacion", "descarga"):
            symptom = "slow-export"
            rationale = "Exportación lenta que termina correctamente: P2."
        else:
            symptom = "slow-response"
            rationale = "Degradación de rendimiento sin evidencia de caída: P2."
    else:
        severity, component = "P2", "reporting-api"
        symptom = f"needs-review-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:10]}"
        rationale = "Evidencia insuficiente para clasificación definitiva; validar manualmente (P2 provisional)."

    team = "Security-IAM" if symptom == "cross-tenant-exposure" else _TEAM_BY_COMPONENT[component]
    return TriageResult(
        incident_id=incident_id,
        severity=severity,
        component=component,
        rationale=rationale,
        recommended_team=team,
        duplicate_group_key=f"{component}:{symptom}",
    )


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
