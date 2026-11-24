# Implementation Plan: Persistencia dedicada y runtime reproducible

**Branch**: main | **Date**: 2026-11-24 | **Spec**: [spec.md](spec.md)

## Summary

Incorporar PostgreSQL detrás del puerto existente, conservar SQLite local y ofrecer salud real mediante REST y CLI. Docker Compose separará aplicación y datos conforme a ADR-004.

## Technical Context

**Language/Version**: Python >=3.10; contenedor Python 3.12.
**Primary Dependencies**: uv, FastAPI, Pydantic v2, Typer, psycopg[binary].
**Storage**: SQLite estándar o PostgreSQL 16; timestamps ISO 8601 con offset como TEXT.
**Testing**: pytest, TestClient, CliRunner, dobles del puerto y validación Compose sin daemon.
**Target Platform**: desarrollo Windows; runtime Linux en contenedores.
**Project Type**: servicio REST y CLI compartiendo aplicación.
**Performance Goals**: conexión con espera finita de tres segundos; sin prometer throughput no medido.
**Constraints**: sin ORM, sin secretos versionados, sin sobrescribir identidades ni reintentar escrituras.
**Scale/Scope**: dos servicios, un volumen, un adaptador nuevo y dos interfaces de salud.

## Constitution Check

Pre-diseño y post-diseño: PASS. ADR-004 precede al nuevo motor; Constitución 2.0.0 sincronizada. Dominio sin cambios; SQL y controladores solo en salida. La aplicación depende del protocolo y los adaptadores primarios delegan. Se conserva aceptación H001–H003 y pruebas locales sin servidores externos.

## Project Structure

### Documentation (this feature)

`spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/runtime.md`, `quickstart.md` y `tasks.md` en este directorio.

### Source Code (repository root)

- `src/application/ports.py`, `services.py`: salud mediante el puerto.
- `src/adapters/outbound/{sqlite_repository,postgres_repository,factory}.py`: selección, consultas y recursos.
- `src/bootstrap.py`: composición diferida y recuperación de conexión propia.
- `src/adapters/inbound/api/{app,schemas}.py`, `cli.py`: representación y códigos de salud.
- `tests/test_spec_004_runtime_health.py`: aceptación aislada.
- `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.env.example`: runtime reproducible.

**Structure Decision**: ampliar las fronteras existentes, sin nueva capa ni reglas duplicadas.

## Complexity Tracking

Sin excepciones constitucionales. Dos motores requieren pruebas de paridad y una comprobación real de PostgreSQL adicional a los dobles. El daemon Docker estaba inactivo al iniciar; su ausencia no se confundirá con integración aprobada.

## Validation

Ruff: All checks passed! Aceptación local: 122 passed, 1 warning (111 regresiones y 11 H004). Compose config valida sin daemon. T012 completada con motor activo: construcción y arranque, SQL PostgreSQL real, paridad REST/CLI, duplicados, conflicto, SLA, fallo y recuperación de salud y conservación de datos tras reinicio y recreación de contenedores. La evidencia de integración se registra separada de los dobles en SDD_LOG.md.
