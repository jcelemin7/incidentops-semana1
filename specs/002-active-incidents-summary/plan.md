# Implementation Plan: Resumen de incidentes activos

**Branch**: main | **Date**: 2026-11-24 | **Spec**: [spec.md](spec.md)
**Input**: specs/002-active-incidents-summary/spec.md

**Estado**: Implementado; 24 pruebas H002 y 45 regresiones H001 aprobadas.

## Summary

Añadir un puerto de lectura, un adaptador SQLite y un caso de uso compartido.
REST y CLI exponen el resumen sin duplicar SQL ni reglas SLA. La composición abre
y cierra el repositorio solo al consultar, conservando el triaje independiente de BD.

## Technical Context

- **Language/Version**: Python >=3.10.
- **Primary Dependencies**: FastAPI, Pydantic v2, Typer; sin dependencias nuevas.
- **Storage**: sqlite3 estándar; DATABASE_URL acepta sqlite:///ruta o ausencia para memoria.
- **Testing**: pytest, TestClient, CliRunner, SQLite temporal y dobles del puerto.
- **Target Platform**: entorno local Windows/Linux.
- **Project Type**: servicio HTTP y CLI con núcleo compartido.
- **Performance Goals**: una consulta SELECT de incidentes por resumen, sin N+1.
- **Constraints**: no sembrar datos al consultar; fechas naïve = Colombia; no cambiar triaje.
- **Scale/Scope**: consulta sin paginación para el volumen local de referencia de 10 000 incidentes.

## Constitution Check

| Principio | Antes del diseño | Después del diseño |
| --- | --- | --- |
| Dominio puro y determinista | Conforme | Normalización y cálculo en dominio; reloj fuera del dominio |
| Dependencias hacia el núcleo | Conforme | Puerto en aplicación; SQL en adaptador secundario |
| Interfaces compartidas | Conforme | Ambos adaptadores invocan get_active_incidents_summary |
| SQLite sin ORM | Conforme | No cambia motor; no requiere otro ADR |
| Aceptación y evidencia | Conforme | Escenarios y regresión H001, Ruff y pytest |

No hay excepciones constitucionales.

## Project Structure

### Documentation (this feature)

spec.md, plan.md, research.md, data-model.md, contracts/summary.md,
quickstart.md, tasks.md y checklists/requirements.md en este directorio.

### Source Code (repository root)

- src/domain/models.py: estados abiertos y resultados tipados.
- src/domain/sla_calculator.py: normalización Colombia, conservando zonas explícitas.
- src/application/ports.py: IncidentRepositoryPort con lectura de activos.
- src/application/services.py: validación, instante único, agregación y SLA.
- src/adapters/outbound/sqlite_repository.py: esquema compatible, SELECT parametrizado e índice.
- src/bootstrap.py: composición temporal SQLite y cierre garantizado de conexiones.
- src/adapters/inbound/api/{schemas,app}.py: contrato y ruta de resumen.
- src/adapters/inbound/cli.py: summary con presentación humana o JSON.
- tests/conftest.py y tests/test_spec_002_summary.py: aceptación y regresión.

**Structure Decision**: extender las capas existentes; el repositorio heredado
permanece como ejercicio compatible y no es dependencia de los casos de uso.

## Phase 0: Research

Las decisiones y alternativas están resumidas en [research.md](research.md).
Sin ambigüedades técnicas pendientes.

## Phase 1: Design

[data-model.md](data-model.md) define campos y restricciones;
[contracts/summary.md](contracts/summary.md) fija transporte y errores;
[quickstart.md](quickstart.md) contiene verificaciones reproducibles.

## Complexity Tracking

Sin violaciones ni infraestructura anticipada. PostgreSQL, health y ciclo de vida quedan fuera de H002.
