# IncidentOps — Proyecto Semilla (Semana 1)

## H001: triaje REST y CLI

El primer corte hexagonal expone un reporte por operación, sin persistencia.
Las reglas viven en `src/domain/` y ambas interfaces utilizan `IncidentService`.
Consulta [la especificación](specs/001-triage-endpoint-manual.md) y [el plan](specs/plan.md).

Desde la raíz del repositorio:

```powershell
uv sync
uv run ruff check src/
uv run pytest
uv run incidentops triage --incident-id INC-1001 --text "Todas las transacciones de pago fallan con HTTP 502." --json
uv run uvicorn src.adapters.inbound.api.app:create_app --factory --host 127.0.0.1
```

REST recibe `POST http://127.0.0.1:8000/triage` con JSON
`{"incident_id":"INC-1001","raw_text":"Reporte del incidente"}`.
La documentación interactiva está en `http://127.0.0.1:8000/docs`.
Para permitir el frontend, antes de arrancar el servidor configura en PowerShell
`$env:INCIDENTOPS_CORS_ORIGINS = "http://localhost:5173"` con su origen exacto.
Sin configuración no se permiten orígenes de navegador adicionales; no se admiten comodines.

La CLI funciona sin servidor HTTP. Para texto multilínea usa `--stdin` en lugar
de `--text`, por ejemplo `Get-Content reporte.txt -Raw -Encoding utf8 | uv run incidentops triage --incident-id INC-1001 --stdin --json`.
Omite `--json` para obtener salida legible. Los códigos de salida son 0 (éxito),
1 (contenido inválido o fallo operativo) y 2 (sintaxis u origen de texto incorrectos).
Un P0 o P2 provisional es un resultado exitoso.

---

## H002: resumen de incidentes activos

```powershell
uv run incidentops summary --reference-time "2026-11-09T09:00:00" --json
```

La API expone `GET /api/v1/incidents/summary`, con `component` y `reference_time`
opcionales. La CLI acepta `--component`, `--reference-time` y `--json`; sin esta
última opción muestra una salida legible. Las fechas sin zona representan hora
de Colombia (UTC−05:00).

Para consultar un archivo local existente, configura
`$env:DATABASE_URL = "sqlite:///incidentops.db"` antes de iniciar el servidor o la
CLI. Sin configuración se consulta memoria vacía: no se generan incidentes de
muestra. El resumen incluye los tres estados abiertos, excluye resueltos y
devuelve totales y SLA sin modificar los registros.

El triaje conserva `POST /triage` y también está disponible en
`POST /api/v1/incidents/triage`. Consulta [la especificación H002](specs/002-active-incidents-summary/spec.md)
y [sus contratos](specs/002-active-incidents-summary/contracts/summary.md).

## H003: registro, equivalencias abiertas y auditoría SLA

Para conservar incidentes entre ejecuciones, configura un archivo local:

```powershell
$env:DATABASE_URL = "sqlite:///incidentops.db"
uv run incidentops create --title "Consulta lenta" --text "El reporte tarda varios segundos" --incident-id INC-DEMO --created-at "2026-11-06T17:00:00"
uv run incidentops sla --incident-id INC-DEMO --reference-time "2026-11-09T09:00:00"
```

La auditoría devuelve 120 minutos de 480 y 360 restantes. Los comandos nuevos
emiten JSON por defecto; `--human` cambia la presentación y sus errores de
aplicación usan salida 1. El registro expone `POST /api/v1/incidents` y la
auditoría `GET /api/v1/incidents/{incident_id}/sla`.

Repetir un ID devuelve 409 sin sobrescribir. Un reporte equivalente con otro ID
se guarda y avisa de los equivalentes abiertos, excluyendo resueltos. Crear
`RESOLVED` exige `--resolved-at` no anterior a creación. Las auditorías pasadas
no suman tiempo posterior a la referencia ni al cierre.

Sin archivo configurado, la API conserva memoria mientras permanezca abierta;
la CLI no la conserva entre comandos. El triaje sigue sin exigir base de datos.
Las migraciones añaden campos e índice sin borrar registros anteriores.

## Salud y runtime PostgreSQL

`uv run incidentops health` y `GET /health` comprueban acceso real al origen:
200/salida 0 con `ok/connected`, o 503/salida 1 con `error/unavailable`.
El comando emite JSON por defecto y admite `--human`.

`DATABASE_URL` conserva SQLite local y admite `postgresql://usuario:clave@host:5432/base`.
El adaptador PostgreSQL usa psycopg, consultas parametrizadas e identidades sin
sobrescritura. El triaje continúa funcionando sin conectividad.

Con Docker Desktop activo, crea `.env` siguiendo `.env.example`, sustituye la
clave local y ejecuta:

```powershell
docker compose config -q
docker compose up -d --build
docker compose exec -T api uv run --no-sync incidentops health
```

La API se publica en `127.0.0.1:8000`; PostgreSQL con pgvector usa
`127.0.0.1:5433` por defecto, configurable mediante `DB_PORT`.
El volumen conserva datos tras reinicios. `docker compose down` detiene el
entorno; no añadas `-v` si necesitas conservar los incidentes. Consulta
`specs/004-postgres-container-runtime/quickstart.md` para validar persistencia.

## MCP y duplicados semánticos

El adaptador MCP expone seis herramientas sobre `IncidentService`, incluida
`search_similar_incidents`. La configuración local de Codex lee `.env` sin
incrustar claves. Consulta [la guía MCP](docs/mcp.md) para conectarlo.

Con PostgreSQL y Gemini configurados, pgvector recupera candidatos y LangGraph
verifica equivalencia; sin candidatos no llama al LLM y ante fallos usa la
heurística. La indexación fallida no revierte el registro. SQLite y las pruebas
locales funcionan sin IA externa. El detector no reclasifica incidentes y el SLA
conserva sus reglas.

## H005: triaje agéntico con respaldo determinista

Con Gemini configurado, triaje y registro utilizan el mismo clasificador con
historial opcional de hasta tres incidentes abiertos o resueltos. Sin `GEMINI_API_KEY`,
ante error/timeout o salida inválida, responden mediante las reglas existentes.
Una caída del historial no impide clasificar el reporte.

Triaje añade `strategy` y `similar_incident_ids`; creación añade `triage_strategy`
y las referencias, separadas de los duplicados. Para cargar la configuración
local al ejecutar comandos, utiliza `uv run --env-file .env incidentops`.
Consulta [la especificación H005](specs/005-langgraph-triage-agent/spec.md),
[sus contratos](specs/005-langgraph-triage-agent/contracts/triage.md) y
[ADR-005](docs/adr/005-agente-triaje-langgraph-con-fallback.md).

## Evaluación experimental de duplicados

El perfil `eval` ejecuta PostgreSQL y MLflow aislados de la aplicación. Compara
la referencia heurística con el detector LangGraph sobre ocho casos sintéticos,
con evaluadores deterministas y un juez externo. Los comandos, las guardas de
destino y la interpretación de resultados están en [docs/evaluations.md](docs/evaluations.md).
Los reportes generados permanecen fuera de Git.

H006 añade diez casos de triaje, comparación por severidad/equipo/estrategia y
calibración con revisión humana. Ejecuta `uv run --env-file .env python -m evals.run_triage_eval`;
la evidencia de resultados y calibración se conserva en `EVALS_LOG.md`.
La implementación, las pruebas offline y la evaluación posterior de las salidas
guardadas están verificadas. El juez `gemini-3.5-flash-lite` completó diez
valoraciones por alternativa; la calibración humana asistida obtuvo 80% de acuerdo
y Kappa -0.1111. Los desacuerdos y límites están registrados en `EVALS_LOG.md`;
ese acuerdo no acredita al juez como único criterio de calidad.

## Seguridad y calidad

La observabilidad se activa explícitamente mediante `MLFLOW_TRACING_ENABLED=true`
con las dependencias de evaluación instaladas. `INCIDENTOPS_MCP_READONLY=true`
bloquea la creación desde MCP; las consultas marcan los textos externos como
contenido no confiable. Los candidatos contaminados se ponen en cuarentena antes
de verificar duplicados. Consulta [controles y evidencia](docs/security.md).

El Quality Gate verifica Ruff, análisis de seguridad Ruff S, contratos, cobertura mínima de 80% del núcleo y
Compose. Su configuración está en `.github/workflows/ci.yml`; los resultados
locales y las limitaciones de la evaluación se describen en la documentación.

## Flujo de especificación y calidad

La Constitución vigente está en `docs/constitution.md` y su representación para
Spec Kit en `.specify/memory/constitution.md`. El flujo se ejecuta con Codex:
los workflows de Spec Kit y las habilidades `hexagonal-architecture` y
`bdd-acceptance` y `adr-writer` están en `.agents/skills/` y se cargan bajo demanda.

Las reglas jerárquicas de Ruff bloquean imports de infraestructura en el núcleo
y acceso directo a SQL desde adaptadores primarios. Antes de cerrar un cambio,
ejecuta `uv run ruff check src/` y `uv run pytest -v`.

---

**IncidentOps** es un sistema backend en Python gestionado con [`uv`](https://docs.astral.sh/uv/) que administra reportes de incidentes de software, evalúa acuerdos de nivel de servicio (**SLA**) sobre SQLite y ejecuta reglas de **triaje y enrutamiento de tickets**.

Este repositorio sirve como banco de pruebas práctico para la **Semana 1** de *Ingeniería de Software Asistida por Inteligencia Artificial (ISIA)* bajo un enfoque **100% *AI for Software Engineering***.

---

## Requisitos e Instalación con `uv`

- **Python 3.10+** y **[`uv`](https://docs.astral.sh/uv/)**.
- Dependencias declaradas en [`pyproject.toml`](pyproject.toml):
  - `tiktoken`: Para medir con precisión matemática el consumo de tokens BPE (`o200k_base` / `cl100k_base`) en las distintas estrategias de recolección de contexto.

Para inicializar el entorno virtual e instalar `tiktoken`:

```bash
cd week-1/starter-project
uv sync
```

---

## Comandos Principales para la Práctica

Ejecuta todos los comandos desde `week-1/starter-project/` usando `uv run`:

### 1. Fase 1 — Auditoría de Tokens con `tiktoken`: Fuerza Bruta vs. `grep` vs. LSP
Compara cuántos tokens reales consume leer todos los archivos del repositorio (`glob` + `read`), leer los archivos `.py` coincidentes (`grep` + `read`) o extraer únicamente la definición, firmas de tipos y referencias de un símbolo como lo hace un servidor **LSP**:

```bash
uv run python -m src.context_audit --symbol evaluate_sla_status
uv run python -m src.context_audit --symbol get_active_incidents_summary
uv run python -m src.context_audit --symbol classify_incident_report
```

Para comparar el impacto en tokens de distintos formatos de serialización de datos (JSON indentado, JSON compacto, YAML, CSV):

```bash
uv run python -m src.context_audit --compare-formats
```

### 2. Fase 2 — Benchmark del Repositorio de Incidentes (10,000 registros)
Ejecuta el escenario con deuda técnica (escaneo completo en memoria y problema de consultas N+1 sobre 10,000 incidentes en SQLite):

```bash
uv run python -m src.incident_repository
```

### 3. Fase 3 — Auditoría del Motor de Triaje (`src/triage_rules.py`)
Evalúa cómo el motor heurístico actual clasifica los 10 incidentes de [`data/sample_incidents.json`](data/sample_incidents.json) e identifica sus fallos de diseño:

```bash
uv run python -m src.triage_rules
```

### 4. Verificación del Cálculo Determinista de SLA (`src/sla_calculator.py`)
Ejecuta la demostración del cálculo de SLA y sus presupuestos por severidad:

```bash
uv run python -m src.sla_calculator
```

### Acceso HTTP y variante diagnóstica

Para acceso compartido configura `INCIDENTOPS_API_KEY` localmente y envía
`X-API-Key` en operaciones de incidentes, incluido `/triage`. Sin clave el modo
local permanece abierto. `/health` es público. REST limita ID/título/reporte a
64/200/4000 caracteres; CLI/MCP conservan la validación compartida. Define
`INCIDENTOPS_CORS_ORIGINS` con orígenes explícitos para el frontend.

La imagen predeterminada `production` usa appuser (UID10001) y excluye MLflow.
Para diagnóstico configura `INCIDENTOPS_IMAGE_TARGET=tracing` y
`MLFLOW_TRACING_ENABLED=true`, inicia MLflow del perfil eval y reconstruye API.
Compose usa `http://mlflow:5000` dentro de su red; el laboratorio local continúa
accesible en `http://localhost:5000`. No basta activar el flag en la imagen productiva.
Consulta [seguridad](docs/security.md) y [bitácora de calidad](QA_SECURITY_LOG.md).
