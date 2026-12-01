# Implementation Plan: Registro, duplicados y auditoría SLA

**Branch**: main | **Date**: 2026-11-24 | **Spec**: [spec.md](spec.md)

**Estado**: Implementado; 42 pruebas H003 y 69 regresiones previas aprobadas.

## Summary

Extender el puerto y el adaptador SQLite existentes para registrar incidentes,
buscar equivalentes abiertos y recuperar registros para auditar SLA. REST y CLI
delegan exclusivamente en IncidentService. Los identificadores existentes se
rechazan; las fechas conservan la zona operativa y los límites de auditoría vigentes.

## Technical Context

- **Language/Version**: Python >=3.10.
- **Primary Dependencies**: FastAPI, Pydantic v2 y Typer; sin dependencias nuevas.
- **Storage**: SQLite estándar, migración aditiva de dos columnas e índice de correlación.
- **Testing**: pytest, TestClient, CliRunner y procesos CLI independientes sobre SQLite temporal.
- **Target Platform**: Windows/Linux local.
- **Project Type**: servicio HTTP y CLI.
- **Performance Goals**: duplicados mediante consulta indexada; sin escanear incidentes resueltos en aplicación.
- **Constraints**: conflicto de identidad atómico; ninguna entrada inválida escribe; dominio sin E/S.
- **Scale/Scope**: registro individual, consulta por ID y preservación de H001/H002.

## Constitution Check

| Regla | Antes del diseño | Después del diseño |
| --- | --- | --- |
| Dominio determinista | Conforme | Normalización y límite temporal en dominio |
| Dependencias hacia dentro | Conforme | Puertos y errores sin tipos SQL |
| Casos de uso compartidos | Conforme | create_incident y evaluate_incident_sla |
| SQLite sin ORM | Conforme | Migración aditiva y consultas parametrizadas |
| Calidad ejecutable | Conforme | BDD, no sobrescritura, paridad y regresión |

No hay excepciones constitucionales. PostgreSQL y contenedores quedan fuera de H003.

## Project Structure

### Documentation (this feature)

spec.md, plan.md, research.md, data-model.md, contracts/lifecycle.md,
quickstart.md, tasks.md y checklists/requirements.md.

### Source Code (repository root)

- src/domain/models.py: TeamName, dos campos opcionales de Incident y resultado de creación.
- src/domain/sla_calculator.py: auditoría limitada por referencia y resolución.
- src/application/ports.py: guardar, recuperar y buscar equivalentes; conflicto tipado.
- src/application/services.py: creación, validación, auditoría y errores de ausencia.
- src/adapters/outbound/sqlite_repository.py: migración, índice, escritura y lectura.
- src/bootstrap.py: servicio diferido compartido durante la aplicación HTTP; cierre en lifespan y cierre por comando CLI.
- src/adapters/inbound/api/{schemas,app}.py: contratos y operaciones REST.
- src/adapters/inbound/cli.py: create y sla, JSON por defecto.
- tests/conftest.py y tests/test_spec_003_lifecycle_sla.py: datos y aceptación.

**Structure Decision**: extender el corte existente; la composición diferida se
mantiene en src/bootstrap.py y el ejercicio heredado no pasa a ser dependencia del núcleo.

## Phase 0: Research

[research.md](research.md) registra las alternativas descartadas y las decisiones.

## Phase 1: Design

[data-model.md](data-model.md) es la fuente de restricciones;
[contracts/lifecycle.md](contracts/lifecycle.md) define el contrato observable;
[quickstart.md](quickstart.md) contiene comprobaciones.

## Complexity Tracking

Sin excepciones. No se añade ORM, bus de eventos, reconstrucción histórica de
estados ni endpoints de transición que no se hayan solicitado.
