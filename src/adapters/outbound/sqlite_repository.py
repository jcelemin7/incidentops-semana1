"""Lectura SQLite de incidentes, sin políticas SLA ni coordinación de casos de uso."""

import sqlite3
from datetime import datetime
from threading import RLock
from typing import cast

from src.application.ports import IncidentAlreadyExistsError
from src.domain.models import (
    ACTIVE_INCIDENT_STATUSES,
    Incident,
    IncidentStatus,
    RecommendedTeam,
    SeverityLevel,
)
from src.domain.sla_calculator import normalize_datetime


class SQLiteIncidentRepository:
    """Adaptador compatible con el esquema heredado y con conexiones explícitas."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self._lock = RLock()
        self._connection = sqlite3.connect(db_path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        try:
            self._connection.execute("BEGIN IMMEDIATE")
            self._connection.execute("""
                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    component TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    resolved_at TEXT,
                    recommended_team TEXT,
                    duplicate_group_key TEXT
                )
            """)
            columns = {row["name"] for row in self._connection.execute("PRAGMA table_info(incidents)")}
            for column in ("recommended_team", "duplicate_group_key"):
                if column not in columns:
                    # Nombres constantes del esquema; los valores de negocio se parametrizan.
                    self._connection.execute(f"ALTER TABLE incidents ADD COLUMN {column} TEXT")
            self._connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_incidents_status_component ON incidents(status, component)"
            )
            self._connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_incidents_dup_key ON incidents(duplicate_group_key, status)"
            )
            self._connection.commit()
        except Exception:
            self._connection.close()
            raise

    def list_active_incidents(self, component_filter: str | None = None) -> list[Incident]:
        query = """
            SELECT *
            FROM incidents WHERE status IN (?, ?, ?)
        """
        parameters = list(ACTIVE_INCIDENT_STATUSES)
        if component_filter is not None:
            query += " AND component = ?"
            parameters.append(component_filter)
        query += " ORDER BY incident_id"
        with self._lock:
            rows = self._connection.execute(query, parameters).fetchall()
        return [self._to_incident(row) for row in rows]

    @staticmethod
    def _to_incident(row: sqlite3.Row) -> Incident:
        return Incident(
            incident_id=row["incident_id"], title=row["title"], component=row["component"],
            severity=cast(SeverityLevel, row["severity"]),
            status=cast(IncidentStatus, row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            resolved_at=datetime.fromisoformat(row["resolved_at"]) if row["resolved_at"] else None,
            recommended_team=cast(RecommendedTeam | None, row["recommended_team"]),
            duplicate_group_key=row["duplicate_group_key"],
        )

    def save_incident(self, incident: Incident) -> None:
        with self._lock:
            try:
                self._connection.execute("""
                    INSERT INTO incidents
                        (incident_id, title, component, severity, status, created_at,
                         resolved_at, recommended_team, duplicate_group_key)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    incident.incident_id, incident.title, incident.component,
                    incident.severity, incident.status,
                    normalize_datetime(incident.created_at).isoformat(),
                    normalize_datetime(incident.resolved_at).isoformat() if incident.resolved_at else None,
                    incident.recommended_team, incident.duplicate_group_key,
                ))
                self._connection.commit()
            except sqlite3.Error as exc:
                self._connection.rollback()
                if isinstance(exc, sqlite3.IntegrityError):
                    exists = self._connection.execute(
                        "SELECT 1 FROM incidents WHERE incident_id = ?", (incident.incident_id,),
                    ).fetchone()
                    if exists:
                        raise IncidentAlreadyExistsError("Ya existe un incidente con ese identificador.") from None
                raise

    def get_incident(self, incident_id: str) -> Incident | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,),
            ).fetchone()
        return self._to_incident(row) if row is not None else None

    def find_open_duplicates(self, group_key: str, exclude_id: str) -> list[str]:
        with self._lock:
            rows = self._connection.execute("""
                SELECT incident_id FROM incidents
                WHERE duplicate_group_key = ? AND status IN (?, ?, ?) AND incident_id != ?
                ORDER BY incident_id
            """, (group_key, *ACTIVE_INCIDENT_STATUSES, exclude_id)).fetchall()
        return [row["incident_id"] for row in rows]

    def check_health(self) -> bool:
        """Comprueba la conexión mediante una consulta real."""
        with self._lock:
            try:
                return self._connection.execute("SELECT 1").fetchone()[0] == 1
            except sqlite3.Error:
                return False

    def close(self) -> None:
        """Cierra una conexión propiedad de la composición o del llamador."""
        with self._lock:
            self._connection.close()
