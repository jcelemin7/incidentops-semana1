# MCP local de IncidentOps

El servidor usa el SDK oficial MCP v2 y reutiliza `IncidentService`. Transporte
stdio: stdout contiene solo el protocolo; los diagnósticos se envían a stderr.

## Ejecutar y conectar con Codex

Desde la raíz, ejecutar `uv sync --locked`. La configuración local está en
`.codex/config.toml`, ignorada por Git. Su estructura es:

```toml
[mcp_servers.incidentops]
command = "uv"
args = ["run", "--env-file", ".env", "--no-sync", "python", "-m", "src.adapters.inbound.mcp_server"]
cwd = "RUTA_ABSOLUTA_DEL_REPOSITORIO"
startup_timeout_sec = 30
tool_timeout_sec = 90
default_tools_approval_mode = "prompt"

[mcp_servers.incidentops.env]
PYTHONUTF8 = "1"
```

La configuración instalada usa rutas locales absolutas para evitar depender del
directorio o PATH de la aplicación. `codex mcp get incidentops` comprueba el
registro; una sesión nueva de Codex debe descubrir sus seis herramientas.
La conexión usa la configuración MCP nativa de Codex.

## Herramientas y efectos

| Herramienta | Efecto |
| --- | --- |
| triage_incident | Clasifica sin persistencia, con historial opcional y respuesta disponible sin BD. |
| create_incident | Registra OPEN y advierte equivalencias; no sobrescribe IDs. |
| get_active_incidents_summary | Consulta activos y sus SLA; admite componente y referencia. |
| evaluate_incident_sla | Audita un ID persistido para un instante ISO 8601. |
| check_health | Comprueba acceso real al origen configurado. |
| search_similar_incidents | Busca candidatos por similitud coseno; no confirma duplicidad. |

Las fechas sin zona representan Colombia UTC-05:00. Los resultados incluyen JSON
estructurado y contenido textual compatible. Los errores de herramienta usan
VALIDATION_ERROR, INCIDENT_ALREADY_EXISTS, INCIDENT_NOT_FOUND, INTERNAL_ERROR
o SEMANTIC_SEARCH_UNAVAILABLE;
las respuestas no muestran credenciales ni excepciones privadas.

## Verificación local

`uv run ruff check src/` verifica fronteras. `uv run pytest -v` cubre invocación
directa, descubrimiento con el SDK y transporte stdio en un proceso real.
SQLite mantiene datos entre llamadas; `incidentops_dev.db` queda fuera de Git.

La configuración del servidor no acredita por sí sola la conexión de una sesión
interactiva. En Codex, `/mcp` debe mostrar incidentops y sus seis herramientas.

## PostgreSQL, embeddings y detección

Compose utiliza `pgvector/pgvector:pg16` con el volumen existente. PostgreSQL se
publica solo en `127.0.0.1:${DB_PORT:-5433}`; la API usa `db:5432` internamente.
`docker compose up -d --build --wait` inicia los dos servicios.

`.env` configura DATABASE_URL local, GEMINI_API_KEY, GEMINI_MODEL y
GEMINI_EMBEDDING_MODEL. Los modelos predeterminados son gemini-3.5-flash-lite y
gemini-embedding-001. No se incrustan credenciales en la configuración MCP.
Para ejecutar CLI con esos mismos valores, usar `uv run --env-file .env incidentops`.
Sin clave o con SQLite, el registro utiliza coincidencia léxica y la búsqueda
semántica informa que no está configurada.

El almacén genera embeddings de 768 dimensiones y mantiene un índice HNSW coseno.
La búsqueda filtra el estado actual del incidente y excluye el propio ID durante
la detección. LangGraph recupera hasta cinco candidatos con umbral 0.50: termina
sin LLM si no hay candidatos, verifica la falla probable si existen y usa fallback
léxico ante errores. El verificador solo puede seleccionar IDs recuperados.

La indexación ocurre tras guardar el incidente; su fallo conserva el registro.
REST, CLI y MCP comparten esta composición y conservan los campos de creación.
La búsqueda directa usa umbral 0.45 y devuelve una lista; el protocolo MCP la
presenta estructurada bajo `result`. Las conexiones SQL y las esperas de IA son
acotadas. Las trazas no incluyen credenciales ni mensajes privados del proveedor.

## Resultado observado del control léxico

Se cargaron los diez reportes de muestra exclusivamente mediante MCP. Los casos
INC-3101 e INC-3102 quedaron sin coincidencias; el primero usa la clave de pagos
sin alcance confirmado y el segundo recibe una clave de revisión manual. El texto
de INC-3101 no demuestra una caída global, por lo que conserva P2 provisional.

Un control adicional, INC-3103, repitió exactamente el reporte de INC-1001 y detectó
INC-1001 e INC-1006 como equivalentes. El resumen posterior confirmó 13 activos.
Esto documenta la limitación actual sin cambiar reglas para forzar un resultado.

## Resultado de detección semántica

En PostgreSQL, INC-3202 detectó INC-3201 como duplicado aunque la clave léxica era
distinta. INC-3203 describe Redis sin memoria y no quedó marcado como duplicado.
En la consulta de pagos, Redis obtuvo similitud 0.6765: ese valor ilustra por qué
la recuperación vectorial debe separarse de la verificación de equivalencia.

En ese control previo, la clasificación literal asignó P2, reporting-api y
Backend-Core al reporte parafraseado. El detector de duplicados no reclasifica.
La búsqueda semántica no confirma causa raíz por sí sola.

Los dobles locales cubren paráfrasis, falso positivo de Redis, cortocircuito,
fallback y fallo de indexación. La demostración real utilizó Gemini y pgvector
mediante un cliente MCP stdio; la conexión interactiva desde Codex se comprueba
separadamente con `/mcp`.

## Triaje agéntico y respaldo

Conforme a [ADR-005](adr/005-agente-triaje-langgraph-con-fallback.md), el triaje
directo y el registro comparten `TriageClassifierPort`. Con clave configurada,
`LangGraphTriageAgent` consulta hasta tres incidentes abiertos o resueltos con
umbral 0.45 y clasifica con el reporte y ese contexto. Una búsqueda vacía o fallida
permite continuar sin historial; no se convierte en una dependencia de disponibilidad.

El triaje devuelve `strategy` y `similar_incident_ids`; creación devuelve
`triage_strategy` y las mismas referencias, separadas de `duplicate_of`.
IA válida usa `langgraph_agent`; falta de clave, error/timeout o salida inválida
usa `heuristic_fallback`. El servicio heredado sin clasificador inyectado conserva
`heuristic`. Los IDs de referencia proceden de búsqueda, no del modelo.

Los criterios y valores válidos permanecen en dominio; los SDKs quedan en outbound.
El modelo usa un intento y timeout HTTP de 20 segundos por solicitud; recuperación,
clasificación y detección pueden acumular sus esperas. IA no implica reproducibilidad.
El SLA conserva sus reglas deterministas y no se reclasifican datos previos.

La especificación, contratos y guía de verificación están en
[`specs/005-langgraph-triage-agent/`](../specs/005-langgraph-triage-agent/).
`TRIAGE_AGENT_LOG.md` distingue pruebas offline, integración stdio y comprobación
desde conversación independiente de Codex.
