# Tasks: Evaluación del agente de triaje

**Input**: Diseño en `specs/006-triage-agent-evals/`.
**Prerequisites**: spec.md, plan.md, research.md, data-model.md y contracts/evaluation.md.
**Tests**: Aceptación offline obligatoria; integración real separada.

## Phase 1: Setup

- [x] T001 Formalizar H006, ADR-007 y ambas constituciones 3.1.0 en docs/ y .specify/memory/constitution.md.
- [x] T002 Capturar integridad de src/, tests/fixtures/triage_baseline.json y ADR-006 en .test-artifacts/evals/triage-before-state.json.

## Phase 2: Foundational

- [x] T003 Verificar configuración y exclusiones; añadir informes de triaje a .gitignore.
- [x] T004 Preparar dobles de clasificadores, contexto y seguimiento con bloqueo de red en tests/test_week4_triage_evals.py.

## Phase 3: US1 — Medición exacta (P1)

**Independent Test**: Referencia inválida rechazada y puntuaciones positivas/negativas independientes.

- [x] T005 [US1] Probar referencia y evaluadores exactos en tests/test_week4_triage_evals.py.
- [x] T006 [US1] Crear evals/datasets/triage_golden.json y su cargador en evals/run_triage_eval.py conforme a data-model.md: TriageCase.case_id, TriageCase.scope, TriageCase.incident_id, TriageCase.raw_text, TriageCase.severity, TriageCase.recommended_team, TriageCase.expected_agent_strategy y TriageCase.notes.
- [x] T007 [US1] Implementar criterios exactos en evals/scorers/triage_scorers.py conforme a data-model.md: CaseFeedback.name, CaseFeedback.value y CaseFeedback.rationale.

## Phase 4: US2 — Fundamentación (P1)

**Independent Test**: Construcción de juez sin red y contexto aislado por consulta.

- [x] T008 [US2] Probar configuración del juez, contexto factual y respaldo en tests/test_week4_triage_evals.py.
- [x] T009 [US2] Construir el juez en evals/scorers/triage_scorers.py y el decorador de contexto en evals/run_triage_eval.py conforme a data-model.md: EvaluatedOutput.strategy, EvaluatedOutput.raw_strategy y EvaluatedOutput.retrieved_context.

## Phase 5: US3 — Comparación aislada (P1)

**Independent Test**: Dos corridas con el mismo entorno, cobertura por identidad y cierre ante fallos.

- [x] T010 [US3] Probar orquestación y errores mediante dobles en tests/test_week4_triage_evals.py.
- [x] T011 [US3] Implementar runner, metadatos, cobertura y recuperación sobre trazas en evals/run_triage_eval.py conforme a data-model.md: CaseFeedback.identity, SavedEvaluation.run_id, SavedEvaluation.dataset_sha256, SavedEvaluation.prediction_sha256 y SavedEvaluation.judge_stage; reutilizar evals/inspect_eval.py y evals/seed_corpus.py.

## Phase 6: US4 — Calibración (P2)

**Independent Test**: Matriz conocida calculada a mano y rechazo de etiquetas incompletas o ajenas.

- [x] T012 [US4] Probar matriz, acuerdo, kappa y vínculo de corrida en tests/test_week4_triage_evals.py.
- [x] T013 [US4] Implementar formulario, revisión ciega y cálculo en evals/calibrate_triage.py conforme a data-model.md: HumanLabels.run_id, HumanLabels.cases, HumanLabels.human_verdict, HumanLabels.comment, CalibrationResult.matrix, CalibrationResult.agreement, CalibrationResult.kappa y CalibrationResult.rows.

## Phase 7: Verificación y evidencia

- [x] T014 Verificar con Ruff y pytest toda la suite y registrar salidas completas en EVALS_LOG.md.
- [x] T015 [US3] Ejecutar comparación real, inspeccionar cobertura y corpus final y registrar corridas en EVALS_LOG.md.
- [x] T016 [US4] Obtener diez valoraciones humanas reales de la corrida identificada y completar calibración en EVALS_LOG.md.
- [x] T017 Registrar resultados reales de duplicados y triaje, límites y evidencia técnica en EVALS_LOG.md, docs/evaluations.md, CONTEXT_LOG.md y SDD_LOG.md.
- [x] T018 Revisar integridad, privacidad y consistencia final de los archivos modificados frente a .test-artifacts/evals/triage-before-state.json.

Estado de integración: las corridas `5d73a3fc4cf5421d8ebad233944bc1ee` y
`43da41d75f2242d89680879147dbf230` conservan sus tres criterios deterministas.
El 2026-12-12 se añadió `gemini-3.5-flash-lite` como juez posterior, con diez
veredictos por alternativa, cero errores y media 0.900 en ambas. Las diez
valoraciones humanas asistidas originales permanecen intactas; la calibración
del agente da TP8/TN0/FP1/FN1, acuerdo 80% y Kappa -0.1111. T015/T016 completadas
con evidencia en EVALS_LOG.md, sin cambiar la rúbrica para elevar el acuerdo.
El 504 del modelo anterior se conserva como diagnóstico histórico.
La ampliación de seguridad cuenta con 373 pruebas aprobadas.

## Dependencies & Execution Order

T001 → T002–T004 → US1 → US2 → US3 → US4 → verificación.
Las pruebas de cada historia preceden a su implementación. T016 depende de
resultados reales y revisión humana; no se marca completa por generar un formulario.
T017 puede registrar resultados parciales explícitos cuando T015 o T016 siguen pendientes.

## Parallel Opportunities

La investigación y comprobación de herramientas no comparten archivos. La
implementación que modifica run_triage_eval.py se ejecuta secuencialmente.
Las pruebas automatizadas y las lecturas de integridad pueden ejecutarse en paralelo.

## Implementation Strategy

Entregar primero referencia y criterios exactos; luego evidencia/juez, orquestación
y calibración. Validar cada incremento sin cambiar políticas ni expectativas para
elevar puntuaciones. Los errores externos y etiquetas faltantes permanecen visibles.
