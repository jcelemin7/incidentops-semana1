# Feature Specification: Resumen de incidentes activos

**Feature Branch**: main; directorio de feature independiente 002-active-incidents-summary.
**Created**: 2026-11-24
**Status**: Implementado y verificado el 2026-11-24.
**Input**: Consultar incidentes actualmente activos, incumplimientos de SLA y filtrado por componente desde web y terminal.

## Clarifications

### Session 2026-11-24

- Q: ¿Las fechas sin zona representan hora de Colombia o UTC? → A: Hora de Colombia, UTC−05:00; recomendación aceptada por el usuario.
- Revisión: alcance, estados, criterios de vacío y paridad están definidos abajo; no hay otras ambigüedades críticas. Los valores por defecto se registran como supuestos, no como respuestas del usuario.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consultar actividad y SLA (Priority: P1)

Operaciones necesita una lista de incidentes abiertos y reconocer cuáles ya incumplen su presupuesto.

**Why this priority**: Proporciona visibilidad operativa antes de ampliar el ciclo de vida.
**Independent Test**: Consultar datos sintéticos con un instante fijo y comprobar incidentes y totales.

**Acceptance Scenarios**:

1. **Given** incidentes OPEN, IN_PROGRESS, ESCALATION_REQUIRED y RESOLVED, **When** se consulta el resumen, **Then** aparecen exactamente los tres primeros, ordenados por identificador.
2. **Given** un incidente P2 creado el viernes 2026-11-06 a las 17:00 en Colombia, **When** se consulta el lunes 2026-11-09 a las 09:00, **Then** consume 120 minutos, dispone de 480, conserva 360 y no incumple ni requiere escalamiento.
3. **Given** un incidente abierto que consumió más de su presupuesto, **When** se consulta, **Then** aparece como incumplido y contribuye al total de incumplimientos.
4. **Given** ausencia de incidentes activos, **When** se consulta, **Then** se devuelve una lista vacía y ambos totales son cero.

### User Story 2 - Acotar por componente (Priority: P2)

Operaciones necesita revisar un componente sin mezclar incidentes de otros servicios.

**Why this priority**: Reduce ruido y preserva el alcance de cada consulta.
**Independent Test**: Preparar dos componentes y comprobar que el filtro devuelve solo las coincidencias.

**Acceptance Scenarios**:

1. **Given** incidentes activos de dos componentes, **When** se filtra por uno, **Then** lista y totales incluyen únicamente coincidencias exactas.
2. **Given** un componente sin coincidencias, **When** se filtra por él, **Then** se obtiene un resultado vacío, sin error.
3. **Given** un filtro de solo espacios, una fecha inválida o un instante anterior a la creación de un incidente seleccionado, **When** se consulta, **Then** se informa entrada inválida sin resultados parciales.

### User Story 3 - Consultar desde terminal (Priority: P2)

Soporte necesita consultar los mismos datos desde terminal sin levantar el servidor web.

**Why this priority**: Permite diagnóstico local y automatización.
**Independent Test**: Comparar los resultados de ambas interfaces con los mismos datos e instante.

**Acceptance Scenarios**:

1. **Given** el mismo origen de datos y parámetros, **When** se consulta por ambas interfaces, **Then** coinciden lista, instante y totales.
2. **Given** fechas equivalentes sin zona y con desplazamiento explícito de Colombia, **When** se consulta, **Then** la evaluación coincide.
3. **Given** un fallo del origen de datos, **When** se consulta, **Then** se informa un fallo sin trazas internas ni una lista vacía que simule éxito.

### Edge Cases

- Un incidente resuelto queda excluido aunque haya incumplido su SLA.
- El estado consultado es el actual; no se reconstruyen estados históricos.
- Un instante explícito se aplica a toda la consulta; si se omite se toma una sola vez la hora actual.
- Un incidente seleccionado creado después del instante de consulta invalida toda la operación.
- El filtro conserva mayúsculas/minúsculas; se eliminan únicamente espacios exteriores.
- Consultar no registra incidentes ni modifica su estado.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Incluir únicamente OPEN, IN_PROGRESS y ESCALATION_REQUIRED.
- **FR-002**: Permitir consulta global y filtro opcional por componente.
- **FR-003**: Evaluar SLA con las reglas vigentes y un instante opcional; interpretar fechas sin zona como Colombia.
- **FR-004**: Devolver por incidente identificador, título, componente, severidad, estado y evaluación SLA; informar total de activos e incumplidos.
- **FR-005**: Ordenar por identificador ascendente y devolver totales cero cuando no haya resultados.
- **FR-006**: Rechazar filtros vacíos y fechas inválidas o anteriores a la creación de registros seleccionados.
- **FR-007**: Proporcionar resultados equivalentes desde web y terminal; la terminal no necesita servidor HTTP.
- **FR-008**: Consultar el origen configurado sin sembrar ni alterar datos; distinguir fallos de resultados vacíos.
- **FR-009**: Conservar el contrato y los resultados del triaje existente.

### Key Entities

- **Incidente**: Identificador, título, componente, severidad, estado y fechas.
- **Evaluación SLA**: Presupuesto, tiempo consumido y restante, incumplimiento y escalamiento.
- **Resumen**: Instante aplicado, lista ordenada, total de activos y total de incumplimientos.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Todos los escenarios producen el mismo resultado en ambas interfaces con datos e instante equivalentes.
- **SC-002**: Ningún RESOLVED aparece en el resumen; los dos totales coinciden exactamente con la lista devuelta.
- **SC-003**: La consulta y los errores no modifican los datos ni alteran los resultados de triaje previos.

## Assumptions

- Se usa la persistencia local existente; no se introduce un motor nuevo.
- El filtro es opcional y los componentes desconocidos producen lista vacía.
- El entorno local puede comenzar sin registros; los datos se preparan fuera de esta consulta.
- Creación, resolución, correlación de duplicados y consulta histórica de estados quedan fuera de H002.
