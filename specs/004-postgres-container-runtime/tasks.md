# Tasks: Persistencia dedicada y runtime reproducible

**Input**: spec.md, plan.md, research.md, data-model.md y contracts/runtime.md.

## Phase 1: Setup

- [x] T001 Incorporar psycopg[binary] en `pyproject.toml` y `uv.lock` conforme a ADR-004.

## Phase 2: Foundational

- [x] T002 Ampliar `src/application/ports.py` con check_health y close sin tipos de infraestructura.

## Phase 3: US1 — Salud real (P1)

**Independent Test**: ambas interfaces, éxito, fallo y recuperación con SQLite/dobles.

- [x] T003 [US1] Escribir aceptación fallida de salud y recuperación en `tests/test_spec_004_runtime_health.py`; respetar OperationalHealth.status / database de `data-model.md`.
- [x] T004 [US1] Implementar SELECT 1 en `src/adapters/outbound/sqlite_repository.py` y caso de uso en `src/application/services.py`.
- [x] T005 [US1] Incorporar GET /health y comando health en `src/adapters/inbound/api/app.py`, `schemas.py` y `src/adapters/inbound/cli.py`; preservar OperationalHealth.status / database.
- [x] T006 [US1] Descartar conexiones propias fallidas en `src/bootstrap.py` para recuperación posterior sin reintentar escrituras.

## Phase 4: US2 — Persistencia intercambiable (P2)

**Independent Test**: selección sin red y contrato del adaptador con dobles; integración SQL real separada.

- [x] T007 [US2] Añadir aceptación fallida de selección, conservación de fechas y conflicto en `tests/test_spec_004_runtime_health.py`; citar Incident.incident_id y Incident.created_at / resolved_at.
- [x] T008 [US2] Implementar `src/adapters/outbound/postgres_repository.py` con SQL parametrizado, transacciones, límites de espera e índices; conservar Incident.incident_id, Incident.created_at / resolved_at y Incident.duplicate_group_key / status.
- [x] T009 [US2] Crear `src/adapters/outbound/factory.py` y conectar `src/bootstrap.py` según RuntimeConfiguration.database_url; sin conexión anticipada en triaje.

## Phase 5: US3 — Runtime reproducible (P2)

**Independent Test**: Compose config sin daemon; salud y persistencia con daemon.

- [x] T010 [US3] Añadir validación Compose en `tests/test_spec_004_runtime_health.py`; comprobar RuntimeConfiguration.services y RuntimeConfiguration.credentials sin revelar secretos.
- [x] T011 [US3] Crear `Dockerfile`, `docker-compose.yml`, `.dockerignore` y `.env.example`; actualizar `.gitignore` conforme a RuntimeConfiguration.services y RuntimeConfiguration.credentials.
- [x] T012 [US3] Validar `docker compose config -q` y ejecutar, con motor disponible, construcción, salud, registro y persistencia tras reiniciar; registrar evidencia en `CONTEXT_LOG.md`.

## Phase 6: Polish

- [x] T013 Ejecutar Ruff y pytest completos; actualizar `README.md`, `AGENTS.md`, `CONTEXT_LOG.md` y estado de `spec.md` con resultados reales.

## Dependencies & Implementation Strategy

T001 → T002 → US1 → US2 → US3 → T013. En cada historia, escribir y ejecutar pruebas antes de implementar. No se marcan tareas paralelas porque comparten archivos. La integración de T012 requiere motor; su ausencia se registra expresamente sin declarar SQL PostgreSQL validado.

T012 completada el 2026-11-24: Compose config, build y arranque saludables; registro REST/CLI, duplicados, conflicto sin sobrescritura, SLA de 120 minutos, fallo y recuperación de salud, reinicio y recreación de contenedores conservando el volumen. Evidencia real en SDD_LOG.md.
