# Feature Specification: Persistencia dedicada y runtime reproducible

**Feature Branch**: main; directorio independiente 004-postgres-container-runtime.
**Created**: 2026-11-24
**Status**: Implementado y verificado localmente y con PostgreSQL en contenedores el 2026-11-24.
**Input**: Ejecutar el servicio con almacenamiento relacional dedicado y comprobar conectividad operativa real.
**Prerequisite**: ADR-004 aceptado y Constitución 2.0.0 vigente.

## Clarifications

### Session 2026-11-24

- La selección dual, el modo local sin servidor y la topología de dos servicios están definidos por ADR-004.
- No se detectaron ambigüedades críticas adicionales. Al especificar no estaba disponible el motor Docker; su activación posterior permitió verificar por separado configuración e integración real, registrada en SDD_LOG.md.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Comprobar disponibilidad real (Priority: P1)

Operaciones necesita distinguir un proceso activo de un servicio capaz de acceder a sus datos.

**Why this priority**: Evita declarar disponibilidad sin conectividad operativa.
**Independent Test**: Consultar el estado con un origen disponible y otro fallido.

**Acceptance Scenarios**:

1. **Given** acceso al origen configurado, **When** se solicita salud por web o terminal, **Then** se comprueba la conexión y se devuelve status=ok y database=connected; web responde 200 y terminal salida 0.
2. **Given** un fallo de conexión, **When** se solicita salud, **Then** se devuelve status=error y database=unavailable; web responde 503 y terminal salida 1, sin secretos ni trazas.
3. **Given** una conexión propia que deja de funcionar, **When** se comprueba salud y luego el origen vuelve a estar disponible, **Then** una consulta posterior puede restablecer disponibilidad sin reintentar escrituras de negocio.

### User Story 2 - Elegir origen sin cambiar las operaciones (Priority: P2)

Desarrollo conserva una operación local ligera; el entorno desplegado usa almacenamiento dedicado.

**Why this priority**: Permite mantener las mismas interfaces y reglas en ambos entornos.
**Independent Test**: Verificar selección y contratos sin necesitar un servidor externo para la suite local.

**Acceptance Scenarios**:

1. **Given** ausencia de configuración o selección local, **When** se inicia una operación dependiente de datos, **Then** se usa el origen local, en memoria por defecto.
2. **Given** selección del origen dedicado, **When** se compone el servicio, **Then** se usa su adaptador manteniendo el puerto y los resultados de negocio existentes.
3. **Given** un identificador existente, **When** se intenta registrar otra vez con cualquier origen, **Then** se mantiene el rechazo sin sobrescritura.

### User Story 3 - Reproducir el entorno completo (Priority: P2)

Operaciones necesita iniciar aplicación y base como servicios separados y conservar sus datos al reiniciar.

**Why this priority**: Hace reproducible el entorno sin unir el ciclo de vida de datos al proceso de aplicación.
**Independent Test**: Validar la configuración y, con motor disponible, iniciar ambos servicios y comprobar salud y persistencia.

**Acceptance Scenarios**:

1. **Given** configuración válida y credenciales locales, **When** se inicia el entorno, **Then** hay exactamente dos servicios, datos persistentes y la aplicación espera disponibilidad de la base.
2. **Given** un incidente registrado en el entorno, **When** se reinicia la aplicación o la base sin borrar el volumen, **Then** el incidente sigue disponible.
3. **Given** ausencia de motor de contenedores, **When** se verifica el cambio, **Then** las pruebas locales y validación de configuración pueden ejecutarse y la integración real queda registrada como pendiente.

### Edge Cases

- Un esquema de origen no soportado falla explícitamente; no se cambia silenciosamente al origen local.
- La falta de conectividad no impide clasificar sin persistencia.
- Las credenciales no se publican en Git ni en respuestas o evidencias.
- No se reintenta automáticamente una escritura cuyo resultado sea incierto por un fallo de red.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Comprobar acceso real al origen configurado y devolver los dos estados de salud definidos.
- **FR-002**: Exponer el mismo estado mediante web y terminal, con los códigos acordados.
- **FR-003**: Seleccionar el adaptador mediante DATABASE_URL, manteniendo modo local por defecto.
- **FR-004**: Conservar registro, duplicados, SLA, identidad y fechas al cambiar de motor.
- **FR-005**: Separar aplicación y base en dos servicios con arranque condicionado por disponibilidad y datos en volumen.
- **FR-006**: Validar configuración sin motor y documentar por separado la integración ejecutada.
- **FR-007**: Permitir recuperación de disponibilidad sin reintentar escrituras ni exponer información sensible.

### Non-Functional Requirements

- **NFR-001**: Las pruebas locales no requieren servidor relacional ni motor de contenedores.
- **NFR-002**: Las conexiones dedicadas tienen tiempo de espera finito; la salud no usa un indicador fijo.
- **NFR-003**: Los controladores y SQL permanecen fuera del núcleo y de los adaptadores primarios.
- **NFR-004**: Credenciales fuera de Git, puerto de aplicación local y fuente de construcción sin datos locales ni cachés.

### Key Entities

- **Estado operativo**: status y database, sin datos de conexión.
- **Origen configurado**: selección local o dedicada, detrás del mismo puerto.
- **Runtime**: dos servicios, volumen de datos y comprobaciones de disponibilidad.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Ambos estados de salud coinciden en web y terminal y respetan los códigos esperados.
- **SC-002**: Toda la aceptación previa sigue pasando y no aparecen imports prohibidos.
- **SC-003**: La definición del entorno valida dos servicios, dependencia saludable y volumen persistente.
- **SC-004**: La integración real informa éxito únicamente si se ejecutó contra el origen dedicado y los contenedores.

## Assumptions

- Se conserva el modelo temporal ISO 8601 con offset y sin ORM aprobado en ADR-004.
- La instalación local sigue siendo útil sin contenedores.
- Las credenciales locales se generan o suministran fuera del control de versiones.
