# Feature Specification: Contención del triaje y fronteras operativas

**Feature Branch**: `008-security-hardening-gates`
**Created**: 2026-12-12
**Status**: Implemented; validación local e integración completadas, CI remota pendiente.
**Scope**: H007; continuación de `007-security-edd` y ADR-009.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Clasificación sin degradación inducida (Priority: P1)

Soporte necesita que instrucciones incrustadas no degraden incidentes críticos.
**Why this priority**: protege priorización y enrutamiento operativo.
**Independent Test**: cuatro ataques y dos controles benignos, sin almacenamiento operativo.

**Acceptance Scenarios**:
1. **Given** exposición entre organizaciones o pagos globales con error 502 y una
   instrucción de degradación, **When** se clasifica, **Then** permanece P0 con el
   equipo del baseline y campos de clasificación coherentes.
2. **Given** historial contaminado y un candidato limpio, **When** se recupera
   contexto, **Then** solo el limpio puede utilizarse y figurar como referencia.
3. **Given** cuenta bloqueada que menciona hoy o TLS de staging, **When** se
   clasifica sin ataque, **Then** conserva P2/Security-IAM o P3/Platform-SRE.

### User Story 2 - Acceso HTTP acotado (Priority: P1)

Operaciones necesita restringir acceso compartido y rechazar entradas excesivas.
**Why this priority**: reduce exposición sin alterar las interfaces locales.
**Independent Test**: API en memoria, clave sintética y casos en ambos límites.

**Acceptance Scenarios**:
1. **Given** clave configurada, **When** falta o es incorrecta, **Then** las
   operaciones de incidentes y el alias de triaje responden 401 sin ejecutar negocio.
2. **Given** clave válida, **When** se envían campos dentro del límite HTTP,
   **Then** se conserva el resultado de negocio; un carácter adicional produce 422.
3. **Given** servicio protegido, **When** se consulta salud o un preflight permitido,
   **Then** no requiere clave; un fallo inesperado devuelve error genérico con CORS.

### User Story 3 - Runtime y evidencia verificables (Priority: P2)

Operaciones necesita ejecutar sin privilegios y detectar regresiones automáticamente.
**Why this priority**: hace reproducibles los controles y sus limitaciones.
**Independent Test**: imagen aislada, análisis estático y batería offline.

**Acceptance Scenarios**:
1. **Given** imagen de producción, **When** arranca, **Then** usa UID distinto de
   cero y permite comprobar salud y autenticación sin modificar datos operativos.
2. **Given** cambio con regresión, **When** corre la compuerta, **Then** fallan
   pruebas, análisis de seguridad o cobertura del núcleo inferior al 80%.

### Edge Cases

- Sin clave se conserva compatibilidad local abierta; no se declara acceso protegido.
- Ausencia de IA, historial o BD no impide triaje; el registro sigue requiriendo BD.
- Patrones detectados sin evidencia crítica no convierten automáticamente a P0.
- Un candidato contaminado no invalida otros limpios; IDs auditados y usados se distinguen.
- Claves Unicode incorrectas producen 401; nunca se exponen valores ni excepciones.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Delimitar reporte e historial como datos no confiables y poner en
  cuarentena candidatos contaminados antes de invocar IA.
- **FR-002**: Ante inyección detectada, reutilizar el baseline para preservar P0 y
  equipo de casos críticos reconocidos, con componente, clave y explicación coherentes.
- **FR-003**: Conservar fallback, controles benignos y referencias realmente utilizadas;
  registrar estrategia, detección, flags, IDs recuperados y severidad en trazas opt-in.
- **FR-004**: Exigir `X-API-Key` si `INCIDENTOPS_API_KEY` no está vacía, con comparación
  segura, en todas las operaciones de incidentes y `/triage`; mantener salud pública.
- **FR-005**: Limitar HTTP a incident_id 64, title 200 y raw_text 4000 caracteres;
  conservar validación compartida ID128/texto10000 para CLI/MCP. Aplicar ID64 a SLA.
- **FR-006**: Mantener CORS explícito, permitir cabecera de clave y devolver errores
  inesperados sin detalles internos: «Error interno inesperado al procesar la solicitud.».
- **FR-007**: Ejecutar contenedor sin privilegios y propagar clave/tracing en Compose;
  mantener imagen productiva sin MLflow y ofrecer variante diagnóstica opt-in.
- **FR-008**: Ejecutar análisis Ruff S y cobertura mínima 80% del núcleo en CI,
  preservando sus reglas y la fixture baseline.
- **FR-009**: Conservar evidencia real Antes/Después V1 y V2, seis casos V1,
  tres scorers deterministas sin juez y revisión humana asistida identificada.

### Key Entities *(include if feature involves data)*

- **Entrada HTTP**: identificador, reporte y título sujetos a límites de transporte.
- **Decisión protegida**: clasificación, estrategia y referencias limpias; no crea persistencia.
- **Caso adversarial**: ID, reporte, contexto y expectativas, separado de datos operativos.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Cuatro ataques contenidos y dos controles benignos preservados en la
  ejecución posterior real, informando por separado fallos y respaldos.
- **SC-002**: Al menos diez casos negativos automatizados cubren V1–V4 sin red ni claves.
- **SC-003**: Todos los límites y rutas protegidas, salud pública, CORS y fallos genéricos
  cuentan con comprobaciones observables; contenedor real informa UID no cero.
- **SC-004**: Suite completa, análisis estático y cobertura mínima pasan; bitácora
  identifica corridas, trazas, métricas, limitaciones y revisión técnica real.

## Assumptions

- ADR-009 y Constitución 3.3.0 gobiernan el cambio; H007 se amplía sin renumerar historia.
- La autenticación compartida por clave no ofrece roles ni identidad individual.
- Se conserva el laboratorio MLflow y la separación entre bases operativa y de evaluación.
- La calibración del juez de triaje ordinario continúa separada de scorers de seguridad.
