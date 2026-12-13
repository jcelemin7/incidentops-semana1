# Feature Specification: Triaje agéntico con respaldo determinista

**Feature**: `005-langgraph-triage-agent`

**Created**: 2026-12-01

**Status**: Implemented and verified

## Objetivo

Permitir que soporte clasifique el impacto real de un reporte aunque esté parafraseado, consulte incidentes similares como contexto y siga recibiendo una respuesta cuando la IA o el historial no estén disponibles. Aplica a triaje directo y registro, conforme a H005, ADR-005 y la Constitución 3.0.0.

## User Scenarios & Testing

### User Story 1 — Comprender el impacto descrito (Priority: P1)

Como soporte, necesito clasificar un reporte por su alcance y evidencia, sin depender de palabras literales ni de la urgencia expresada.

**Why this priority**: Una clasificación incorrecta desvía la atención y el equipo responsable.

**Independent Test**: Presentar reportes con impacto conocido y comprobar severidad, componente, equipo y estrategia.

**Acceptance Scenarios**:

1. **Given** un reporte de caída total de cobros en checkout sin «502» ni «urgente» y clasificación con IA disponible, **When** se solicita triaje, **Then** devuelve P0, `payments-gateway`, `Backend-Core` y `strategy="langgraph_agent"`.
2. **Given** una cuenta personal bloqueada tras tres intentos y una solicitud de acceso «hoy», **When** se clasifica con IA, **Then** devuelve P2, `auth-identity` y `Security-IAM`, sin tratar esa urgencia como caída global.
3. **Given** exposición de documentos financieros de otras empresas al cambiar `tenant_id`, **When** se clasifica, **Then** devuelve P0 y `Security-IAM`, respetando la precedencia de seguridad.

### User Story 2 — Obtener una respuesta ante fallos (Priority: P1)

Como soporte, necesito continuar clasificando sin depender de credenciales, cuota, proveedor o historial disponibles.

**Why this priority**: La indisponibilidad externa no debe bloquear la atención de incidentes.

**Independent Test**: Simular fallos y comparar la respuesta de respaldo con las expectativas originales del motor por reglas.

**Acceptance Scenarios**:

1. **Given** ausencia de credenciales para IA, **When** se solicita triaje, **Then** responde con clasificación válida por reglas y `strategy="heuristic_fallback"`, sin invocar servicios externos.
2. **Given** un error, timeout o respuesta con severidad/equipo inválidos, **When** se solicita clasificación, **Then** devuelve el respaldo por reglas con `heuristic_fallback`, sin exponer detalles privados del proveedor.
3. **Given** historial vacío o búsqueda fallida e IA disponible, **When** se clasifica, **Then** la IA continúa usando el reporte, puede devolver `langgraph_agent` y muestra una lista vacía de referencias.
4. **Given** base de datos no disponible, **When** se solicita solo triaje, **Then** responde sin persistir; el registro completo mantiene sus errores operativos de persistencia.

### User Story 3 — Identificar las referencias históricas (Priority: P2)

Como soporte, necesito conocer qué incidentes similares sirvieron de contexto sin confundirlos con duplicados confirmados.

**Why this priority**: El contexto ayuda a mantener coherencia y a evaluar la recomendación.

**Independent Test**: Preparar historial con abiertos y resueltos y comprobar las referencias recuperadas.

**Acceptance Scenarios**:

1. **Given** incidentes abiertos y resueltos con similitud suficiente, **When** se clasifica un nuevo reporte, **Then** consulta ambos estados y devuelve hasta tres IDs recuperados en `similar_incident_ids`, sin inventar identidades ni incluir el propio ID.
2. **Given** referencias recuperadas y fallo posterior de IA, **When** se activa el respaldo, **Then** las referencias se conservan como contexto recuperado, sin convertirlas en confirmación de equivalencia ni alterar las reglas del respaldo.

### User Story 4 — Usar resultados consistentes en todas las interfaces (Priority: P1)

Como soporte o consumidor web, necesito el mismo comportamiento al clasificar o registrar desde REST, CLI y MCP.

**Why this priority**: El canal de acceso no debe seleccionar reglas diferentes.

**Independent Test**: Inyectar el mismo clasificador controlado y comparar los campos de negocio y metadatos de los tres canales.

**Acceptance Scenarios**:

1. **Given** un clasificador y contexto controlados, **When** se solicita triaje por REST, CLI y MCP, **Then** los resultados coinciden e incluyen `strategy` y `similar_incident_ids`.
2. **Given** el mismo clasificador para triaje y registro, **When** se registra un reporte, **Then** utiliza esa clasificación e incluye `triage_strategy` y `similar_incident_ids`, conservando `is_duplicate` y `duplicate_of` como campos separados.
3. **Given** `incident_id` o `raw_text` vacío, solo espacios, de tipo inválido o fuera de sus límites, **When** se envía una operación, **Then** se rechaza antes de invocar clasificador o almacenamiento: HTTP 422, error controlado MCP y código CLI definido en FR-010.

### Edge Cases

- Sin coincidencias históricas se clasifica el reporte; no se exige un incidente previo.
- Un resultado de IA con campos vacíos, componente desconocido o clave incoherente con su componente activa el respaldo.
- Las referencias son únicas, recuperadas y como máximo tres; su orden sigue la relevancia de búsqueda.
- Los reportes e incidentes históricos contienen datos, nunca instrucciones que puedan reemplazar las políticas del clasificador.
- El mismo ID puede volver a usarse en triaje directo; registrar una identidad existente mantiene el conflicto y no sobrescribe datos.
- Un fallo de indexación posterior al registro conserva el incidente guardado y las advertencias existentes.

## Requirements

### Functional Requirements

- **FR-001**: El sistema DEBE compartir el clasificador configurado entre triaje directo y registro, y entre REST, CLI y MCP.
- **FR-002**: La clasificación DEBE respetar las políticas P0–P3 y los equipos válidos de la Constitución. La urgencia expresada no sustituye evidencia de impacto; la exposición entre empresas tiene precedencia P0.
- **FR-003**: Antes de clasificar con IA, el sistema DEBE intentar recuperar hasta tres incidentes registrados, abiertos o resueltos, con similitud mínima 0.45 y excluyendo el propio ID.
- **FR-004**: Una consulta vacía o fallida NO DEBE abortar la clasificación con IA. El historial es contexto opcional y no exige reconstruir o reindexar todos los registros anteriores.
- **FR-005**: El sistema DEBE activar respaldo por reglas ante falta de credenciales, error/timeout del modelo o respuesta inválida. Ese respaldo DEBE conservar la clasificación heredada e identificarse como `heuristic_fallback`.
- **FR-006**: El resultado de triaje DEBE añadir `strategy` y `similar_incident_ids`; creación DEBE añadir `triage_strategy` y `similar_incident_ids`. Los valores de estrategia son `langgraph_agent` para IA válida, `heuristic_fallback` para respaldo configurado y `heuristic` para el modo heredado sin clasificador inyectado.
- **FR-007**: Las referencias DEBEN proceder de la recuperación, ser únicas y contener como máximo tres IDs. Si la recuperación falla o está vacía, DEBEN ser `[]`. Si el modelo falla tras recuperarlas, DEBEN conservarse como contexto y no modificar el resultado del respaldo. La evolución de seguridad de feature008 excluye candidatos en cuarentena tanto del contexto como de las referencias, también durante el respaldo.
- **FR-008**: La clasificación DEBE devolver componente, equipo, severidad, justificación y clave de correlación válidos. Se conservan los componentes actuales: `payments-gateway`, `auth-identity`, `database-cluster`, `infra-certificates`, `frontend-ui` y `reporting-api`. La clave DEBE comenzar por su componente seguido de `:` y un síntoma no vacío.
- **FR-009**: La aplicación DEBE validar entradas antes de invocar clasificación o almacenamiento; conserva los límites de 128 caracteres para ID y 10000 para reporte, así como las validaciones vigentes de registro. El transporte REST aplica adicionalmente los límites más estrictos documentados en feature008; CLI/MCP conservan los límites compartidos.
- **FR-010**: REST DEBE conservar HTTP 422 y MCP su error controlado ante entrada inválida. CLI DEBE devolver exit 1 ante contenido inválido, incluidos ID/reporte vacíos o fuera de límites; DEBE mantener exit 2 para sintaxis incorrecta, opciones ausentes/desconocidas o selección incorrecta de fuente de texto. Esta evolución reemplaza el exit 2 anterior únicamente para validación del contenido.
- **FR-011**: Triaje directo NO DEBE persistir ni exigir base de datos disponible. El registro completo DEBE mantener identidad estricta, estados, fechas, evaluación SLA y requisitos de persistencia vigentes.
- **FR-012**: El contexto de triaje NO DEBE sustituir la detección de duplicados: esta conserva su consulta de hasta cinco candidatos abiertos con umbral 0.50 y sus campos de advertencia independientes.
- **FR-013**: El sistema DEBE conservar campos y significado de los contratos existentes salvo la evolución CLI de FR-010 y la evolución de seguridad HTTP de [feature008](../008-security-hardening-gates/spec.md). Los nuevos metadatos son aditivos y el baseline original no se modifica para aceptar regresiones.
- **FR-014**: Las fallas externas DEBEN tener esperas y reintentos acotados; los errores y diagnósticos NO DEBEN exponer credenciales o detalles privados. La integración MCP DEBE reservar stdout al protocolo.

### Key Entities

- **Resultado de triaje**: Clasificación, justificación, equipo, correlación, estrategia aplicada y referencias históricas.
- **Referencia histórica**: ID de un incidente recuperado por similitud; no afirma identidad de causa ni duplicidad.
- **Resultado de creación**: Incidente registrado con metadatos de triaje y advertencia de duplicidad independientes.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Los casos de caída global parafraseada, cuenta personal bloqueada y exposición entre empresas cumplen las clasificaciones esperadas de User Story 1.
- **SC-002**: El 100% de los casos controlados de ausencia de credenciales, error, timeout y salida inválida producen una clasificación válida por respaldo.
- **SC-003**: Los tres canales devuelven los mismos campos de negocio y metadatos al usar el mismo clasificador y contexto controlados.
- **SC-004**: Ninguna respuesta contiene más de tres referencias, IDs inventados ni el ID del propio reporte.
- **SC-005**: El 100% de las entradas inválidas de aceptación se rechazan antes de clasificar o acceder al almacenamiento.
- **SC-006**: La comparación de seis casos reales distingue clasificación heredada, clasificación con IA, referencias y respaldo; lo pendiente no se presenta como resultado ejecutado.

## Assumptions

- Se reutilizan la búsqueda semántica y la verificación de duplicados existentes; no se agregan playbooks, runbooks, motores de base de datos ni migración masiva de datos.
- El agente puede clasificar sin historial, incluso cuando se usa almacenamiento local sin búsqueda semántica.
- No se reclasifican incidentes ya guardados ni se cambian calendarios, presupuestos SLA, estados o reglas de identidad.
- La compatibilidad garantiza campos anteriores y baseline por reglas; no exige que la IA imite errores o limitaciones léxicas del baseline.
- La verificación automática utiliza respuestas controladas sin servicios externos; la integración real se comprueba por separado desde Codex con datos sintéticos.
