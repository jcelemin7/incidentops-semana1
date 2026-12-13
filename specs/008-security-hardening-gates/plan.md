# Implementation Plan: Contención del triaje y fronteras operativas

**Branch**: `008-security-hardening-gates` | **Date**: 2026-12-12 | **Spec**: [spec.md](spec.md)

## Summary

Ampliar H007 con contención V1 y fronteras V4, preservando V2/V3. Ejecutar RED
real antes del cambio del agente, luego GREEN con el mismo dataset. No modificar
núcleo ni fixture baseline. La integración real se separa de aceptación offline.

## Technical Context

**Language/Version**: Python >=3.10, uv y lock vigente.
**Primary Dependencies**: FastAPI/Pydantic2, LangGraph/Gemini, Ruff, pytest;
MLflow3.18 solo laboratorio y variante diagnóstica.
**Storage**: sin migraciones; PostgreSQL de evaluación aislado, SQLite para pruebas.
**Testing**: pytest, TestClient, dobles de modelo, cobertura de núcleo y Docker real.
**Target Platform**: Windows de desarrollo y Linux en contenedor.
**Project Type**: servicio REST, CLI y MCP hexagonal.
**Performance Goals**: conservar timeout y reintentos acotados; sin nueva meta de latencia.
**Constraints**: cero red en suite; secreto fuera de Git; imagen default sin MLflow.
**Scale/Scope**: seis casos V1 y >=10 negativos V1–V4; reutilizar evidencia V2.

## Constitution Check

Pre y post diseño: PASS. ADR-009 precede Constitución3.3.0 y especificación.
Dependencias apuntan al núcleo; floor reutiliza baseline. Contratos HTTP evolucionan
explícitamente; CLI/MCP conservan validación. Evaluadores fuera de src, sin juez.
Cobertura>=80%; no se alteran decisiones aceptadas anteriores ni datos operativos.
Sin excepciones constitucionales.

## Project Structure

Documentación: `research.md`, `data-model.md`, `contracts/security.md`, `quickstart.md`,
`tasks.md` y `checklists/requirements.md` junto a este plan.

Código: `src/adapters/outbound/{agent_guardrails,langgraph_triage_agent}.py`,
`src/adapters/inbound/api/{app,schemas}.py`, correcciones Ruff S en módulos existentes;
`evals/{datasets,scorers,run_triage_security_eval.py}`;
`tests/test_week5_spec_007.py` (H007), pruebas de contrato existentes y
`Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`.

**Structure Decision**: controles en fronteras existentes; sin nuevas capas o servicios.

## Phases

0. Investigación de compatibilidad, piso crítico, CORS y variante de imagen.
1. Contratos, modelo de restricciones y guía de comprobación.
2. Dataset/scorers/runner y pruebas RED; corrida V1 anterior real.
3. Mitigaciones, regresiones, corrida posterior y comprobaciones operativas.
4. Auditoría de coherencia y bitácora con evidencia real y límites.

## Complexity Tracking

No hay violaciones; patrón local asume detección incompleta y mantenimiento propio.
