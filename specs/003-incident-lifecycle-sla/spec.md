# Feature Specification: Registro de incidentes, duplicados y auditoría SLA

**Feature Branch**: main; directorio independiente 003-incident-lifecycle-sla.
**Created**: 2026-11-24
**Status**: Implementado y verificado el 2026-11-24.
**Input**: Guardar incidentes al llegar, avisar de equivalentes abiertos y consultar su SLA desde web y terminal.

## Clarifications

### Session 2026-11-24

- Decisión temporal vigente: las fechas sin zona representan hora de Colombia (UTC−05:00), elegida por el usuario.
- La selección del entorno de trabajo está resuelta: todo el flujo se realiza con Codex.
- Q: ¿Qué ocurre si se registra un identificador que ya existe? → A: Rechazar con HTTP 409 o salida CLI 1, sin modificar el incidente existente.
- Q: ¿Se permite crear un incidente directamente como RESOLVED? → A: Sí, exigiendo resolved_at igual o posterior a created_at.
- Q: ¿Hasta cuándo se cuenta el SLA si la consulta precede al cierre de un incidente ya resuelto? → A: Hasta reference_time; si la consulta es posterior al cierre, se limita a resolved_at.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Registrar y advertir equivalencias (Priority: P1)

Operaciones registra un reporte y necesita conservar el incidente junto con su clasificación y advertencias de equivalencia.

**Why this priority**: Permite continuidad operativa entre consultas y ejecuciones.
**Independent Test**: Registrar en un origen aislado y comprobar el resultado y su posterior consulta.

**Acceptance Scenarios**:

1. **Given** un origen sin equivalentes abiertos, **When** se registra un reporte válido, **Then** se conserva el incidente, se responde 201, is_duplicate es falso y duplicate_of es una lista vacía.
2. **Given** otro incidente con igual duplicate_group_key y estado OPEN, IN_PROGRESS o ESCALATION_REQUIRED, **When** se registra uno nuevo, **Then** se responde 201, is_duplicate es verdadero y duplicate_of contiene el identificador anterior.
3. **Given** solo equivalentes RESOLVED, **When** se registra un incidente nuevo, **Then** no se advierte duplicidad.
4. **Given** título o texto vacío o de solo espacios, **When** se intenta registrar, **Then** se rechaza con 422 desde web o salida 1 en terminal, sin escritura.
5. **Given** identificador y fecha de creación omitidos, **When** se registra, **Then** se asignan un identificador INC- seguido de ocho dígitos hexadecimales y la hora actual; el estado predeterminado es OPEN.
6. **Given** un identificador ya registrado, **When** se intenta crear otro incidente con ese identificador, **Then** se responde 409 desde web o salida 1 en terminal y el registro original queda intacto.
7. **Given** un reporte con estado RESOLVED y resolved_at igual o posterior a created_at, **When** se registra, **Then** se conserva como resuelto junto con su fecha de cierre y no se considera un duplicado abierto para registros posteriores.
8. **Given** un reporte con estado RESOLVED sin resolved_at o con cierre anterior a created_at, **When** se intenta registrar, **Then** se rechaza con 422 desde web o salida 1 en terminal, sin guardar el incidente.

### User Story 2 - Auditar SLA para un instante (Priority: P1)

Operaciones consulta un incidente guardado y obtiene una evaluación reproducible para el instante elegido.

**Why this priority**: Hace verificables presupuestos e incumplimientos.
**Independent Test**: Consultar un incidente P2 persistido con fechas fijas.

**Acceptance Scenarios**:

1. **Given** un P2 creado el viernes 2026-11-06T17:00:00 en Colombia, **When** se consulta el lunes 2026-11-09T09:00:00, **Then** elapsed_minutes=120, allowed_minutes=480, remaining_minutes=360, is_breached=false y requires_escalation=false.
2. **Given** un identificador inexistente, **When** se consulta su SLA, **Then** se responde 404 desde web y salida 1 en terminal.
3. **Given** un instante anterior a la creación, **When** se consulta el SLA, **Then** se responde 422 desde web y salida 1 en terminal.
4. **Given** un incidente creado el lunes a las 09:00 y cerrado a las 12:00, **When** se consulta a las 10:00, **Then** se contabilizan 60 minutos; al consultar a las 13:00 se contabilizan 180, sin añadir tiempo posterior al cierre.

### User Story 3 - Operar desde terminal (Priority: P2)

Soporte registra y audita sin levantar un servidor HTTP.

**Why this priority**: Facilita operaciones y pruebas con el mismo origen persistente.
**Independent Test**: Crear y consultar desde dos ejecuciones CLI independientes.

**Acceptance Scenarios**:

1. **Given** el mismo origen y entradas, **When** se ejecutan create y sla en terminal, **Then** sus resultados JSON coinciden con los de web y los incidentes se conservan entre ejecuciones cuando el origen es un archivo.
2. **Given** un fallo del origen, **When** se registra o consulta, **Then** se informa un error sin trazas ni éxito falso.

### Edge Cases

- El propio identificador no se incluye en duplicate_of; la lista es estable y ordenada.
- La advertencia no fusiona incidentes ni impide guardar un reporte equivalente.
- El título no altera las reglas deterministas aplicadas a raw_text.
- El origen en memoria no persiste entre procesos; un archivo configurado sí.
- El triaje sin persistencia y el resumen existente conservan sus contratos.
- Un conflicto de identificador no actualiza el incidente existente ni crea un segundo registro.
- La fecha de resolución se exige al crear un RESOLVED; la comparación con created_at se realiza entre instantes normalizados, interpretando fechas sin zona como Colombia.
- No se acepta resolved_at en estados abiertos, para evitar datos contradictorios. La auditoría limita el tiempo al instante consultado o al cierre, el que ocurra primero; no reconstruye estados históricos ni reactiva escalamiento de incidentes actualmente resueltos.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Exigir title y raw_text no vacíos; conservar título, identidad, fechas, estado y clasificación resultante.
- **FR-002**: Admitir incident_id y created_at opcionales; generar INC-HEX8 y hora actual cuando falten.
- **FR-003**: Devolver clasificación completa, is_duplicate y duplicate_of; usar igualdad de duplicate_group_key sobre los tres estados abiertos y excluir RESOLVED y el propio identificador.
- **FR-004**: Guardar el incidente de forma persistente en el origen configurado, sin fusionar equivalentes.
- **FR-005**: Rechazar el registro de un identificador existente con HTTP 409 o salida CLI 1, sin actualizar el original ni crear otro registro.
- **FR-006**: Aceptar status opcional con OPEN por defecto. Permitir crear RESOLVED únicamente si se proporciona resolved_at igual o posterior a created_at; de lo contrario, rechazar con HTTP 422 o salida CLI 1, sin escritura. Aplicar la zona operativa al comparar instantes.
- **FR-007**: Auditar SLA con reference_time opcional, aplicando la zona operativa vigente, 404 si no existe y 422 si el instante precede a la creación.
- **FR-008**: Medir hasta el menor instante entre reference_time y resolved_at cuando exista cierre; sin cierre, medir hasta reference_time. Conservar el estado actual para el indicador de escalamiento, sin reconstruir transiciones históricas.
- **FR-009**: Exponer creación y auditoría equivalentes en web y terminal; los errores de aplicación de create y sla usan salida CLI 1.
- **FR-010**: Preservar las reglas y contratos existentes que no sean modificados explícitamente por una aclaración.

### Key Entities

- **Incidente registrado**: Identificador, título, componente, severidad, estado, created_at, resolved_at cuando esté resuelto, equipo y clave de correlación.
- **Advertencia de duplicidad**: Indicador y lista de identificadores abiertos equivalentes al registrar.
- **Evaluación SLA**: Tiempo consumido, presupuesto, restante, incumplimiento y escalamiento.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Todos los escenarios BDD acordados pasan de forma equivalente en ambas interfaces.
- **SC-002**: Dos ejecuciones independientes sobre el mismo archivo conservan y consultan el incidente creado.
- **SC-003**: Las advertencias incluyen exactamente los equivalentes abiertos y ninguna operación inválida modifica datos.
- **SC-004**: El cálculo fijo de viernes a lunes devuelve exactamente 120 minutos hábiles, manteniendo los resultados previos fuera de las aclaraciones explícitas.

## Assumptions

- Se mantiene SQLite; el cambio de motor requiere un ADR posterior.
- Las credenciales y los datos reales no forman parte de las pruebas.
- El origen compartido se configura con DATABASE_URL; no se crean semillas automáticamente.
- No se añade reconstrucción general del historial de cambios ni fusión automática de incidentes.
