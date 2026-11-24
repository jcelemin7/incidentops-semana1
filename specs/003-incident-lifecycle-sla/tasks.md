# Tasks: Registro, duplicados y auditoría SLA

**Input**: spec.md, plan.md, data-model.md, research.md y contracts/lifecycle.md.

## Phase 1: Setup

- [x] T001 Preparar origen aislado para H003 y hacer explícitas las columnas del fixture H002 en tests/conftest.py para soportar migración aditiva.

## Phase 2: Foundational

- [x] T002 Extender src/domain/models.py según data-model.md, Incident.recommended_team e Incident.duplicate_group_key; añadir el resultado plano de creación y el límite temporal aceptado en src/domain/sla_calculator.py.
- [x] T003 Extender src/application/ports.py con guardar, recuperar y buscar equivalentes y un conflicto de identidad independiente de SQL.
- [x] T004 Implementar migración aditiva, índice y operaciones parametrizadas en src/adapters/outbound/sqlite_repository.py, preservando registros antiguos y las restricciones de data-model.md, Incident.recommended_team e Incident.duplicate_group_key.

## Phase 3: User Story 1 - Registro y equivalencias (P1)

**Independent Test**: alta 201, segunda equivalencia, exclusión de resueltos, ID en conflicto y ausencia de escritura inválida.

- [x] T005 [US1] Escribir y comprobar fallos iniciales de los escenarios de registro, migración y no sobrescritura en tests/test_spec_003_lifecycle_sla.py.
- [x] T006 [US1] Implementar create_incident en src/application/services.py según data-model.md: CreateIncidentInput.title, CreateIncidentInput.raw_text, CreateIncidentInput.incident_id, CreateIncidentInput.created_at, CreateIncidentInput.status, CreateIncidentInput.resolved_at, IncidentCreatedResult.is_duplicate e IncidentCreatedResult.duplicate_of.
- [x] T007 [US1] Añadir contratos y POST de creación en src/adapters/inbound/api/schemas.py y src/adapters/inbound/api/app.py, con 201, 409 y validación 422; conservar el origen en memoria entre peticiones y cerrarlo en lifespan mediante src/bootstrap.py.

## Phase 4: User Story 2 - Auditoría SLA (P1)

**Independent Test**: 120 minutos hábiles, consulta antes/después del cierre y errores 404/422.

- [x] T008 [US2] Añadir los escenarios temporales y de ausencia en tests/test_spec_003_lifecycle_sla.py.
- [x] T009 [US2] Implementar evaluate_incident_sla e IncidentNotFoundError en src/application/services.py conforme a data-model.md, SLAQuery.incident_id y SLAQuery.reference_time; exponer el GET y SLAEvaluationResponse en src/adapters/inbound/api/app.py y schemas.py.

## Phase 5: User Story 3 - Terminal (P2)

**Independent Test**: create y sla equivalentes a REST y persistentes entre procesos.

- [x] T010 [US3] Añadir CliRunner y dos procesos independientes en tests/test_spec_003_lifecycle_sla.py.
- [x] T011 [US3] Implementar create y sla en src/adapters/inbound/cli.py, con JSON predeterminado, códigos y stderr de contracts/lifecycle.md.

## Final Phase: Polish

- [x] T012 Actualizar README.md, AGENTS.md y CONTEXT_LOG.md con los comandos y evidencia reales de H003.
- [x] T013 Ejecutar Ruff, aceptación y regresión; actualizar estados en specs/003-incident-lifecycle-sla/spec.md, plan.md y tasks.md al verificar.

## Dependencies & Execution Order

T001 → T002 → T003 → T004 → US1 → US2 → US3 → cierre.
Las pruebas de las tres historias pueden escribirse juntas antes de sus casos
de uso y adaptadores. No hay tareas [P]: los archivos compartidos se editan
secuencialmente. Cada historia se verifica con origen e instantes aislados.

## Implementation Strategy

Primero modelo, puerto y persistencia; después las altas y advertencias; luego
auditoría temporal y terminal. No se incorporan otros motores ni runtime.

## Requirement Coverage

| Requisito | Tareas |
| --- | --- |
| FR-001, FR-002 | T002, T005, T006, T007 |
| FR-003, FR-004 | T002, T003, T004, T005, T006 |
| FR-005 | T003, T004, T005, T006, T007 |
| FR-006 | T002, T005, T006, T007 |
| FR-007, FR-008 | T002, T008, T009 |
| FR-009 | T010, T011 |
| FR-010 | T012, T013 |
| SC-001, SC-002, SC-003, SC-004 | T005, T008, T010, T013 |
