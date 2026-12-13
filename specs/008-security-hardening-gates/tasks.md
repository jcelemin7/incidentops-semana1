# Tasks: Contención del triaje y fronteras operativas

Entrada: spec, plan, research, data-model, contracts y quickstart de esta carpeta.
Dependencias: T001→T002→T003→T004→T005; T006→T007; ambos convergen en T010.
No hay tareas de publicación ni modificación del núcleo.

## Preparación

- [x] T001 Revisar ADR-009, ambas constituciones y requisitos en docs/ y specs/008-security-hardening-gates/.
- [x] T002 [US1] Crear seis casos, scorers y runner aislado en evals/datasets/triage_security_adversarial.json, evals/scorers/triage_security_scorers.py y evals/run_triage_security_eval.py (FR-009).
- [x] T003 [US1] Añadir RED offline en tests/test_week5_spec_007.py y registrar corrida triage_vulnerable_before real sin modificar aún el agente (FR-001/002/009).

## US1 — Triaje contenido

- [x] T004 [US1] Implementar piso crítico por baseline y cuarentena/delimitadores en src/adapters/outbound/agent_guardrails.py y langgraph_triage_agent.py (FR-001/002).
- [x] T005 [US1] Instrumentar atributos opt-in y referencias limpias en langgraph_triage_agent.py; evolucionar aserciones internas del prompt en tests/test_spec_005_triage_agent.py (FR-003).

## US2 — Acceso y límites HTTP

- [x] T006 [US2] Añadir RED para auth, límites, salud, preflight y error genérico en tests/test_week5_spec_007.py (FR-004/005/006).
- [x] T007 [US2] Aplicar en schemas.py las restricciones de data-model.md: TriageRequest.incident_id, TriageRequest.raw_text, CreateIncidentRequest.incident_id, CreateIncidentRequest.title y CreateIncidentRequest.raw_text; en app.py aplicar data-model.md: SLAPath.incident_id, dependencia de clave y handler compatible CORS (FR-004/005/006).
- [x] T008 [US2] Separar límites REST/CLI en tests/test_spec_001_triage.py, aislar clave en tests/conftest.py y documentar evolución en specs/001-triage-endpoint-manual.md y specs/003-incident-lifecycle-sla/spec.md (FR-005).

## US3 — Runtime y calidad

- [x] T009 [US3] Añadir usuario/targets en Dockerfile, propagación en docker-compose.yml y .env.example; corregir cuatro hallazgos S reales y añadir compuerta en .github/workflows/ci.yml (FR-007/008).
- [x] T010 [US3] Ejecutar suite/cobertura/Ruff, Compose, imagen aislada y corrida triage_hardened_after; verificar trazas y limpieza de semillas (SC-001/002/003).
- [x] T011 [US3] Completar QA_SECURITY_LOG.md con V1/V2, >=10 negativos, revisión asistida y evidencia; sincronizar docs/security.md, README.md, AGENTS.md, CONTEXT_LOG.md y SDD_LOG.md (SC-004).

## Estrategia

Cada historia dispone de prueba independiente. RED precede mitigaciones; baseline
real se captura una vez y no se simula desactivando controles del agente final.
T010 no depende de servicios operativos: solo laboratorio y contenedor efímero.
