"""Persistencia vectorial PostgreSQL y embeddings detrás del puerto semántico."""

import math
import os
from typing import Any, cast

import psycopg
from google import genai
from google.genai.types import HttpOptions, HttpRetryOptions
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from src.domain.models import (
    ACTIVE_INCIDENT_STATUSES,
    IncidentStatus,
    SimilarIncidentMatch,
)


class PgVectorIncidentSemanticStore:
    """Conexiones por operación; los datos de negocio permanecen en incidents."""

    def __init__(self, dsn: str, embedding_provider: Any | None = None) -> None:
        self._dsn = dsn
        self._embeddings = embedding_provider
        with self._connect() as connection:
            connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
            # register_vector necesita ver la extensión ya confirmada.
            connection.commit()
            register_vector(connection)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS incident_embeddings (
                    incident_id TEXT PRIMARY KEY, title TEXT NOT NULL,
                    raw_text TEXT NOT NULL, component TEXT NOT NULL,
                    status TEXT NOT NULL, embedding vector(768) NOT NULL
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_incident_embeddings_cosine
                ON incident_embeddings USING hnsw (embedding vector_cosine_ops)
            """)

    def _connect(self):
        return psycopg.connect(self._dsn, row_factory=dict_row, connect_timeout=3, options="-c statement_timeout=3000")

    def _embed(self, text: str, document: bool = False) -> Vector:
        provider = self._embeddings
        owned = provider is None
        if owned:
            key = os.getenv("GEMINI_API_KEY")
            if not key:
                raise RuntimeError("Proveedor de embeddings no configurado.")
            provider = GoogleGenerativeAIEmbeddings(
                model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
                google_api_key=key, output_dimensionality=768,
            )
            # El cliente público permite fijar timeout y evitar reintentos de cuota.
            provider.client.close()
            provider.client = genai.Client(api_key=key, http_options=HttpOptions(
                timeout=20_000, retry_options=HttpRetryOptions(attempts=1),
            ))
        try:
            values = provider.embed_documents([text])[0] if document else provider.embed_query(text)
        finally:
            if owned:
                provider.client.close()
        if len(values) != 768 or not all(math.isfinite(value) for value in values) or not any(values):
            raise ValueError("El embedding debe contener 768 valores finitos y no ser nulo.")
        return Vector(values)

    def index_incident(self, incident_id: str, title: str, raw_text: str, component: str, status: IncidentStatus) -> None:
        embedding = self._embed(f"{title}\n{raw_text}", document=True)
        with self._connect() as connection:
            register_vector(connection)
            connection.execute("""
                INSERT INTO incident_embeddings (incident_id, title, raw_text, component, status, embedding)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (incident_id) DO UPDATE SET
                    title=EXCLUDED.title, raw_text=EXCLUDED.raw_text, component=EXCLUDED.component,
                    status=EXCLUDED.status, embedding=EXCLUDED.embedding
            """, (incident_id, title, raw_text, component, status, embedding))

    def search_similar(
        self, query_text: str, limit: int = 5, only_open: bool = True,
        exclude_incident_id: str | None = None, min_similarity: float = 0.45,
    ) -> list[SimilarIncidentMatch]:
        embedding = self._embed(query_text)
        query = """
            SELECT i.incident_id, i.title, i.component, i.status, e.raw_text,
                   1 - (e.embedding <=> %s::vector) AS similarity_score
            FROM incident_embeddings e JOIN incidents i USING (incident_id)
            WHERE 1 - (e.embedding <=> %s::vector) >= %s
        """
        parameters: list[Any] = [embedding, embedding, min_similarity]
        if only_open:
            query += " AND i.status IN (%s, %s, %s)"
            parameters.extend(ACTIVE_INCIDENT_STATUSES)
        if exclude_incident_id is not None:
            query += " AND i.incident_id != %s"
            parameters.append(exclude_incident_id)
        query += ' ORDER BY e.embedding <=> %s::vector, i.incident_id COLLATE "C" LIMIT %s'
        parameters.extend([embedding, limit])
        with self._connect() as connection:
            register_vector(connection)
            rows = connection.execute(query, parameters).fetchall()
        return [SimilarIncidentMatch(
            incident_id=row["incident_id"], title=row["title"], component=row["component"],
            status=cast(IncidentStatus, row["status"]), similarity_score=float(row["similarity_score"]),
            snippet=row["raw_text"][:240],
        ) for row in rows]
