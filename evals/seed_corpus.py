"""Corpus canónico y reinicio protegido de la base de evaluación."""

import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import psycopg
from psycopg import sql

from evals import configure_console
from src.adapters.outbound.factory import create_repository
from src.adapters.outbound.pgvector_semantic_store import PgVectorIncidentSemanticStore
from src.application.ports import IncidentRepositoryPort, IncidentSemanticSearchPort
from src.domain.models import Incident
from src.domain.sla_calculator import normalize_datetime

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data/sample_incidents.json"
SEED_IDS = ("INC-1001", "INC-1002", "INC-1003", "INC-1004", "INC-1005", "INC-1007", "INC-1009", "INC-1010")
_CANONICAL = {
    "INC-1001": ("Caída global de pagos", "payments-gateway", "P0", "Backend-Core", "http-502-payments"),
    "INC-1002": ("Cuenta individual bloqueada", "auth-identity", "P2", "Security-IAM", "individual-account-lockout"),
    "INC-1003": ("Consulta lenta con diez mil registros", "reporting-api", "P2", "Backend-Core", "slow-list-10k"),
    "INC-1004": ("Cambio visual del botón", "frontend-ui", "P3", "Backend-Core", "cosmetic-change"),
    "INC-1005": ("Saturación del pool de PostgreSQL", "database-cluster", "P1", "Data-DBA", "connection-pool-exhaustion"),
    "INC-1007": ("Exposición entre empresas", "reporting-api", "P0", "Security-IAM", "cross-tenant-exposure"),
    "INC-1009": ("Exportación Excel lenta", "reporting-api", "P2", "Backend-Core", "slow-export"),
    "INC-1010": ("Rotación TLS en staging", "infra-certificates", "P3", "Platform-SRE", "certificate-rotation"),
}


def _database_identity(dsn: str) -> tuple[str, int, str]:
    parsed = urlsplit(dsn)
    host = (parsed.hostname or "").lower().rstrip(".")
    host = "loopback" if host in {"localhost", "127.0.0.1", "::1"} else host
    return host, parsed.port or 5432, unquote(parsed.path.lstrip("/"))


def validate_eval_database_url(dsn: str | None, operational_url: str | None = None) -> str:
    """Valida destino sin revelar credenciales ni aceptar redirecciones de conexión."""
    message = "EVAL_DATABASE_URL debe seleccionar una base PostgreSQL _eval distinta de DATABASE_URL."
    try:
        if not dsn or not dsn.strip():
            raise ValueError(message)
        parsed = urlsplit(dsn)
        database = unquote(parsed.path.lstrip("/"))
        if parsed.scheme != "postgresql" or not parsed.hostname or parsed.fragment:
            raise ValueError(message)
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*_eval", database):
            raise ValueError(message)
        if set(parse_qs(parsed.query, keep_blank_values=True)) - {"sslmode", "connect_timeout", "application_name"}:
            raise ValueError(message)
        identity = _database_identity(dsn)
        current = operational_url if operational_url is not None else os.getenv("DATABASE_URL")
        if current and (dsn == current or identity == _database_identity(current)):
            raise ValueError(message)
        return dsn
    except (ValueError, TypeError):
        raise ValueError(message) from None


def resolve_eval_database_url() -> str:
    """Resuelve únicamente la variable explícita de evaluación, sin fallback operativo."""
    return validate_eval_database_url(os.getenv("EVAL_DATABASE_URL"))


def reset_eval_tables(eval_dsn: str) -> None:
    """Reinicia tablas existentes solo después de validar la identidad real de la BD."""
    dsn = validate_eval_database_url(eval_dsn)
    expected = _database_identity(dsn)[2]
    with psycopg.connect(dsn, connect_timeout=3, options="-c statement_timeout=5000") as connection:
        actual = connection.execute("SELECT current_database()").fetchone()[0]
        if actual != expected or not actual.endswith("_eval"):
            raise ValueError("La identidad real de la base no coincide con el destino de evaluación.")
        tables = [name for name in ("incident_embeddings", "incidents")
                  if connection.execute("SELECT to_regclass(%s)", ("public." + name,)).fetchone()[0] is not None]
        if tables:
            names = sql.SQL(", ").join(sql.Identifier("public", name) for name in tables)
            connection.execute(sql.SQL("TRUNCATE TABLE {}").format(names))


def load_seed_corpus(sample_path: str | Path = SAMPLE_PATH) -> list[dict]:
    """Carga ocho filas con metadatos fijos sin invocar modelos o reclasificar."""
    samples = json.loads(Path(sample_path).read_text(encoding="utf-8"))
    indexed = {sample["id"]: sample for sample in samples}
    if len(indexed) != len(samples) or not set(SEED_IDS).issubset(indexed):
        raise ValueError("El corpus debe contener los ocho IDs canónicos sin identidades repetidas.")
    records = []
    for identity in SEED_IDS:
        sample = indexed[identity]
        title, component, severity, team, symptom = _CANONICAL[identity]
        records.append(dict(incident_id=identity, title=title, raw_text=sample["raw_text"],
                            component=component, severity=severity, recommended_team=team,
                            duplicate_group_key=component + ":" + symptom, status="OPEN",
                            created_at=normalize_datetime(datetime.fromisoformat(sample["created_at"]))))
    return records


def seed_eval_corpus(
    repository: IncidentRepositoryPort, semantic_store: IncidentSemanticSearchPort | None = None,
    sample_path: str | Path = SAMPLE_PATH,
) -> list[str]:
    """Siembra mediante puertos inyectables; las consultas entrantes quedan excluidas."""
    identities = []
    for record in load_seed_corpus(sample_path):
        fields = {key: value for key, value in record.items() if key != "raw_text"}
        repository.save_incident(Incident(**fields))
        if semantic_store is not None:
            semantic_store.index_incident(record["incident_id"], record["title"], record["raw_text"], record["component"], record["status"])
        identities.append(record["incident_id"])
    return identities


@dataclass
class EvalEnvironment:
    """Recursos propios de una preparación; el almacén usa conexiones por operación."""

    repository: IncidentRepositoryPort
    semantic_store: IncidentSemanticSearchPort
    seeded_ids: list[str]

    def close(self) -> None:
        self.repository.close()

    def __enter__(self) -> "EvalEnvironment":
        return self

    def __exit__(self, *_args) -> None:
        self.close()


def prepare_eval_environment() -> EvalEnvironment:
    """Valida, reinicia y siembra únicamente el destino experimental explícito."""
    dsn = resolve_eval_database_url()
    if not os.getenv("GEMINI_API_KEY"):
        raise ValueError("Configura GEMINI_API_KEY para indexar el corpus de evaluación.")
    reset_eval_tables(dsn)
    repository = create_repository(dsn)
    try:
        store = PgVectorIncidentSemanticStore(dsn=dsn)
        identities = seed_eval_corpus(repository, store)
        return EvalEnvironment(repository, store, identities)
    except Exception:
        repository.close()
        raise


def main() -> int:
    """Entrada de siembra; los errores públicos no muestran DSN ni excepciones privadas."""
    configure_console()
    try:
        with prepare_eval_environment() as environment:
            print(json.dumps({"database": "evaluation", "indexed_ids": environment.seeded_ids}))
        return 0
    except Exception:
        print("No se pudo preparar el corpus; comprueba destino _eval, conectividad y proveedor.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
