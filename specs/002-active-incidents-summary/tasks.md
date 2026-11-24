# Tasks: Resumen de incidentes activos

**Input**: [plan.md](plan.md), [spec.md](spec.md), [data-model.md](data-model.md) y [contrato](contracts/summary.md).
**Organization**: tareas por historia; las pruebas preceden a su implementación.

## Phase 1: Setup

- [x] T001 Preparar los datos SQLite temporales y el servicio de prueba en tests/conftest.py, sin cambiar el baseline H001.

## Phase 2: Foundational

- [x] T002 Añadir normalización Colombia en src/domain/sla_calculator.py y proyecciones en src/domain/models.py según data-model.md: ActiveIncidentItem.incident_id, ActiveIncidentItem.title, ActiveIncidentItem.component, ActiveIncidentItem.severity, ActiveIncidentItem.status, ActiveIncidentItem.elapsed_minutes, ActiveIncidentItem.allowed_minutes, ActiveIncidentItem.remaining_minutes, ActiveIncidentItem.is_breached, ActiveIncidentItem.requires_escalation; ActiveIncidentSummary.reference_time, ActiveIncidentSummary.total_active, ActiveIncidentSummary.breached_count y ActiveIncidentSummary.incidents.
- [x] T003 Declarar IncidentRepositoryPort mediante typing.Protocol en src/application/ports.py para listar activos con filtro opcional, sin tipos tecnológicos.
- [x] T004 Crear src/adapters/outbound/sqlite_repository.py con esquema compatible, índice, consulta parametrizada y mapeo a Incident; aplicar los estados activos de data-model.md, ActiveIncidentItem.status.
- [x] T005 Crear src/bootstrap.py para composición SQLite diferida con DATABASE_URL y cierre garantizado, sin conexión al importar ni al clasificar.

## Phase 3: User Story 1 - Consulta global (P1, MVP)

**Independent Test**: listado de tres estados abiertos, exclusión de resueltos, SLA fijo, totales y vacío correctos.

- [x] T006 [US1] Escribir y comprobar el fallo inicial de los escenarios globales y temporales en tests/test_spec_002_summary.py.
- [x] T007 [US1] Añadir get_active_incidents_summary a src/application/services.py, calculando SLA y agregados conforme a data-model.md, ActiveIncidentSummary.reference_time, ActiveIncidentSummary.total_active, ActiveIncidentSummary.breached_count y ActiveIncidentSummary.incidents.
- [x] T008 [US1] Añadir schemas y GET /api/v1/incidents/summary en src/adapters/inbound/api/schemas.py y src/adapters/inbound/api/app.py, con errores estables, CORS GET y alias versionado compatible del triaje.

## Phase 4: User Story 2 - Filtrado (P2)

**Independent Test**: dos componentes, coincidencia exacta, desconocidos vacíos y entradas inválidas.

- [x] T009 [US2] Añadir escenarios de filtrado y errores en tests/test_spec_002_summary.py.
- [x] T010 [US2] Validar filtros e instantes en src/application/services.py y enlazar parámetros de consulta en src/adapters/inbound/api/app.py según data-model.md, SummaryQuery.component y SummaryQuery.reference_time.

## Phase 5: User Story 3 - Terminal (P2)

**Independent Test**: CLI sin servidor, paridad JSON, presentación humana y códigos de salida.

- [x] T011 [US3] Añadir escenarios CliRunner y de fallos de infraestructura en tests/test_spec_002_summary.py.
- [x] T012 [US3] Implementar summary en src/adapters/inbound/cli.py usando el mismo caso de uso y composición diferida, respetando contracts/summary.md.

## Final Phase: Polish

- [x] T013 Documentar comandos reales, origen vacío y regla temporal en README.md, AGENTS.md y CONTEXT_LOG.md; actualizar el estado de specs/002-active-incidents-summary/spec.md al verificar.
- [x] T014 Ejecutar Ruff, aceptación H002 y regresión H001; registrar evidencia real en CONTEXT_LOG.md y marcar las tareas verificadas en specs/002-active-incidents-summary/tasks.md.

## Dependencies & Execution Order

T001 → T002 → T003 → T004 → T005 → US1 → US2 → US3 → documentación y verificación.
T006, T009 y T011 pueden escribirse juntos antes del código de las historias;
la ejecución y la comprobación de cada historia conservan el orden indicado.
No hay tareas [P]: las historias comparten servicios, adaptadores y archivo de pruebas.

## Implementation Strategy

Entregar primero la consulta global con datos fijos, después el filtro y por
último la terminal. El corte se valida con Ruff y pytest, sin nuevas dependencias
ni cambios de motor. Las pruebas preservan los seis campos del triaje anterior.

## Requirement Coverage

| Requisito | Tareas |
| --- | --- |
| FR-001 | T002, T003, T004, T006, T007 |
| FR-002 | T004, T009, T010 |
| FR-003 | T002, T006, T007, T010 |
| FR-004 | T002, T006, T007, T008 |
| FR-005 | T004, T006, T007 |
| FR-006 | T009, T010 |
| FR-007 | T008, T011, T012 |
| FR-008 | T004, T005, T011 |
| FR-009 | T005, T008, T014 |
| SC-001, SC-002, SC-003 | T006, T009, T011, T014 |
