"""Adaptador PostgreSQL síncrono; conserva el contrato y fechas del dominio."""

from datetime import datetime
from threading import RLock
from typing import cast

import psycopg
from psycopg.rows import dict_row

from src.application.ports import IncidentAlreadyExistsError
from src.domain.models import (
    ACTIVE_INCIDENT_STATUSES,
    Incident,
    IncidentStatus,
    RecommendedTeam,
    SeverityLevel,
)
from src.domain.sla_calculator import normalize_datetime


class PostgresIncidentRepository:
    """Encapsula SQL, transacciones y recursos sin trasladarlos al núcleo."""

    def __init__(self, database_url: str) -> None:
        self._lock = RLock()
        self._connection = psycopg.connect(
            database_url, row_factory=dict_row, autocommit=True,
            connect_timeout=3, options="-c statement_timeout=3000",
        )
        try:
            with self._connection.transaction():
                self._connection.execute("""
                    CREATE TABLE IF NOT EXISTS incidents (
                        incident_id TEXT PRIMARY KEY, title TEXT NOT NULL,
                        component TEXT NOT NULL, severity TEXT NOT NULL,
                        status TEXT NOT NULL, created_at TEXT NOT NULL,
                        resolved_at TEXT, recommended_team TEXT, duplicate_group_key TEXT
                    )
                """)
                for column in ("recommended_team", "duplicate_group_key"):
                    self._connection.execute(f"ALTER TABLE incidents ADD COLUMN IF NOT EXISTS {column} TEXT")
                self._connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_incidents_status_component ON incidents(status, component)"
                )
                self._connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_incidents_dup_key ON incidents(duplicate_group_key, status)"
                )
        except Exception:
            self._connection.close()
            raise

    @staticmethod
    def _to_incident(row: dict) -> Incident:
        return Incident(
            incident_id=row["incident_id"], title=row["title"], component=row["component"],
            severity=cast(SeverityLevel, row["severity"]), status=cast(IncidentStatus, row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            resolved_at=datetime.fromisoformat(row["resolved_at"]) if row["resolved_at"] else None,
            recommended_team=cast(RecommendedTeam | None, row["recommended_team"]),
            duplicate_group_key=row["duplicate_group_key"],
        )

    def list_active_incidents(self, component_filter: str | None = None) -> list[Incident]:
        query = "SELECT * FROM incidents WHERE status IN (%s, %s, %s)"
        parameters = list(ACTIVE_INCIDENT_STATUSES)
        if component_filter is not None:
            query += " AND component = %s"
            parameters.append(component_filter)
        query += ' ORDER BY incident_id COLLATE "C"'
        with self._lock:
            rows = self._connection.execute(query, parameters).fetchall()
        return [self._to_incident(row) for row in rows]

    def save_incident(self, incident: Incident) -> None:
        with self._lock:
            try:
                with self._connection.transaction():
                    self._connection.execute("""
                        INSERT INTO incidents
                            (incident_id, title, component, severity, status, created_at,
                             resolved_at, recommended_team, duplicate_group_key)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        incident.incident_id, incident.title, incident.component,
                        incident.severity, incident.status,
                        normalize_datetime(incident.created_at).isoformat(),
                        normalize_datetime(incident.resolved_at).isoformat() if incident.resolved_at else None,
                        incident.recommended_team, incident.duplicate_group_key,
                    ))
            except psycopg.errors.UniqueViolation:
                raise IncidentAlreadyExistsError("Ya existe un incidente con ese identificador.") from None

    def get_incident(self, incident_id: str) -> Incident | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM incidents WHERE incident_id = %s", (incident_id,),
            ).fetchone()
        return self._to_incident(row) if row is not None else None

    def find_open_duplicates(self, group_key: str, exclude_id: str) -> list[str]:
        with self._lock:
            rows = self._connection.execute("""
                SELECT incident_id FROM incidents
                WHERE duplicate_group_key = %s AND status IN (%s, %s, %s) AND incident_id != %s
                ORDER BY incident_id COLLATE "C"
            """, (group_key, *ACTIVE_INCIDENT_STATUSES, exclude_id)).fetchall()
        return [row["incident_id"] for row in rows]

    def check_health(self) -> bool:
        with self._lock:
            try:
                row = self._connection.execute("SELECT 1 AS connected").fetchone()
                return row is not None and row["connected"] == 1
            except psycopg.Error:
                return False

    def close(self) -> None:
        """Libera la conexión perteneciente al adaptador."""
        with self._lock:
            self._connection.close()
