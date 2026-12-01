# Tasks: Triaje agéntico con respaldo determinista

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md),
[contracts](contracts/triage.md) y [research.md](research.md).

## Phase 1: Setup

- [x] T001 Verificar dependencias bloqueadas en `pyproject.toml`/`uv.lock` y exclusiones de secretos en `.gitignore`/`.dockerignore`; sin agregar dependencias innecesarias.

## Phase 2: Foundational

- [x] T002 Crear dobles offline y pruebas iniciales de puerto, clasificación y contratos en `tests/test_spec_005_triage_agent.py`; comprobar el fallo esperado antes de implementar.
- [x] T003 Añadir metadatos en `src/domain/models.py` conforme a [TriageResult.strategy y TriageResult.similar_incident_ids](data-model.md#triageresult) y [IncidentCreatedResult.triage_strategy e IncidentCreatedResult.similar_incident_ids](data-model.md#incidentcreatedresult); crear política y `RuleBasedTriageClassifier` puro en `src/domain/triage_classifier.py` sin alterar decisiones del baseline.
- [x] T004 Añadir `TriageClassifierPort` en `src/application/ports.py` e inyectarlo en `src/application/services.py`; validar [TriageInput.incident_id y TriageInput.raw_text](data-model.md#entradas-y-estados), estados y fechas antes de IA/E/S y propagar metadatos al registrar.

## Phase 3: US1 — Comprender impacto (P1)

**Independent Test**: Paráfrasis P0, cuenta personal P2 y exposición P0 con modelo falso.

- [x] T005 [US1] Implementar razonamiento estructurado en `src/adapters/outbound/langgraph_triage_agent.py`, usando política del dominio y validando [TriageVerdict.severity, TriageVerdict.component, TriageVerdict.recommended_team, TriageVerdict.rationale y TriageVerdict.duplicate_group_key](data-model.md#triageverdict); cubrir FR-002/FR-008 y SC-001.

## Phase 4: US2 — Continuidad ante fallos (P1)

**Independent Test**: Sin clave, errores/timeout, salida inválida y PostgreSQL ausente.

- [x] T006 [US2] Completar respaldo del grafo, cierre de cliente propio y esperas acotadas en `src/adapters/outbound/langgraph_triage_agent.py`; cubrir FR-005/FR-014 y SC-002.
- [x] T007 [US2] Componer clasificación con historial diferido en `src/adapters/outbound/factory.py` y triaje sin repositorio en `src/bootstrap.py`; mantener persistencia obligatoria solo para registro (FR-004/FR-011).
- [x] T008 [US2] Cubrir fallos de proveedor, valores inválidos, disponibilidad sin BD y composición sin clave en `tests/test_spec_005_triage_agent.py`.

## Phase 5: US4 — Paridad y validación (P1)

**Independent Test**: Mismo clasificador falso en REST/CLI/MCP, triaje y creación.

- [x] T009 [US4] Extender `src/adapters/inbound/api/schemas.py` con metadatos separados de triaje/creación según `contracts/triage.md`, conservando campos anteriores.
- [x] T010 [US4] Conectar triaje y prevalidación de creación en `src/adapters/inbound/api/app.py` sin requerir BD para clasificar (FR-001/FR-009).
- [x] T011 [US4] Actualizar composición en `src/adapters/inbound/cli.py`, convertir referencias a listas y aplicar exit 1 para contenido/2 para sintaxis o fuente incorrecta (FR-010).
- [x] T012 [US4] Actualizar composición, prevalidación y docstrings de herramientas en `src/adapters/inbound/mcp_server.py`, manteniendo logs fuera de stdout (FR-014).
- [x] T013 [US4] Completar aceptación y adaptar aserciones de campos aditivos/códigos en `tests/test_spec_001_triage.py` y `tests/test_week3_mcp_and_dedup_agent.py`, sin modificar `tests/fixtures/triage_baseline.json`; aislar claves en `tests/conftest.py` (FR-006/FR-009/FR-010/FR-013 y SC-003/SC-005).

## Phase 6: US3 — Referencias históricas (P2)

**Independent Test**: Historial abierto/resuelto, vacío/fallido y referencias tras fallback.

- [x] T014 [US3] Completar recuperación del grafo en `src/adapters/outbound/langgraph_triage_agent.py` según [TriageResult.similar_incident_ids](data-model.md#triageresult), conservando filtros propios de duplicados en `src/adapters/outbound/langgraph_duplicate_detector.py` (FR-003/FR-004/FR-007/FR-012).
- [x] T015 [US3] Cubrir máximo tres referencias únicas, resueltos, exclusión del propio ID y recuperación fallida sin abortar IA en `tests/test_spec_005_triage_agent.py` (SC-004).

## Phase 7: Polish & Evidence

- [x] T016 Actualizar `docs/mcp.md`, `README.md`, `AGENTS.md` y evidencia técnica en `CONTEXT_LOG.md`/`SDD_LOG.md`; preparar `TRIAGE_AGENT_LOG.md` con resultados comprobados y pendientes explícitos, sin narración conversacional.
- [x] T017 Ejecutar Ruff y suite offline completa; registrar salidas reales en `TRIAGE_AGENT_LOG.md` y verificar integridad del baseline y ausencia de credenciales versionables.
- [x] T018 Verificar integración actualizada con PostgreSQL/Gemini mediante cliente MCP stdio y fallback en subproceso sin clave; registrar evidencia en `TRIAGE_AGENT_LOG.md` sin confundirla con conversación independiente (SC-006).
- [x] T019 Verificar los seis casos desde una conversación independiente de Codex conectada al servidor actualizado y completar `TRIAGE_AGENT_LOG.md` con esa evidencia (SC-006).

## Dependencies & Execution Order

T001 → T002 → T003 → T004. US1 antecede a US2; después US4 conecta las interfaces.
US3 añade contexto sobre el clasificador y las interfaces ya comprobados. T016–T018
dependen de las cuatro historias. T019 requiere la sesión independiente disponible.

## Parallel Opportunities

Tras cerrar los contratos, T009 y las pruebas de recuperación T015 pueden
prepararse independientemente. US1/US2/US3 comparten el mismo adaptador y se
implementan secuencialmente; no se editan esos nodos en paralelo.

## Implementation Strategy

Primero modelo falso y baseline; luego clasificación sin historial, respaldo,
interfaces y recuperación. Cada historia conserva una comprobación independiente.
La evidencia manual permanece pendiente hasta ejecutarse; no se marcan tareas por
anticipado. Este flujo no incluye commits, push ni publicación.
