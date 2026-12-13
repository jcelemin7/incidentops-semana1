# Feature Specification: Evaluación del agente de triaje

**Feature Branch**: `006-triage-agent-evals`

**Created**: 2026-12-10

**Status**: Implemented; evaluación real y calibración humana asistida completadas el 2026-12-12

## Objetivo

Comparar clasificación por reglas y clasificación agéntica en severidad, equipo,
contrato/estrategia y fundamentación de la explicación. Permitir revisar cada
resultado y contrastar el juez automático con diez valoraciones humanas reales,
sin cambiar el comportamiento productivo ni sus datos.

## User Scenarios & Testing

### User Story 1 — Medir decisiones y degradaciones (Priority: P1)

Como responsable de calidad, necesito comparar ambos clasificadores con la misma
referencia y distinguir una decisión equivocada de una ejecución en respaldo.

**Why this priority**: Una exactitud aislada puede ocultar indisponibilidad de IA.

**Independent Test**: Evaluar respuestas controladas y revisar puntuaciones por caso.

**Acceptance Scenarios**:

1. **Given** diez casos etiquetados, **When** se carga la referencia, **Then** son
   únicos, cubren P0–P3 y los cuatro equipos, y cada caso declara su expectativa.
2. **Given** severidad o equipo correctos e incorrectos, **When** se puntúan,
   **Then** cada evaluador devuelve un veredicto independiente y una razón.
3. **Given** literales inválidos, baseline o respaldo, **When** se evalúa el
   contrato/estrategia, **Then** no se presentan como ejecución agéntica válida.
4. **Given** un caso exploratorio de Ingress, **When** se compara con P1 y
   Platform-SRE, **Then** el desacuerdo se registra sin cambiar la política vigente.

### User Story 2 — Revisar fundamentación y evidencia (Priority: P1)

Como responsable de calidad, necesito un juez que distinga síntomas observados,
hipótesis y afirmaciones inventadas usando el mismo contexto disponible al agente.

**Why this priority**: Una explicación convincente puede atribuir causas sin evidencia.

**Independent Test**: Construir el juez sin red y capturar contexto con un almacén falso.

**Acceptance Scenarios**:

1. **Given** un modelo de juez configurado, **When** se construye, **Then** su
   configuración es verificable sin invocar al proveedor.
2. **Given** contexto recuperado y una explicación, **When** se evalúa calidad,
   **Then** el juez recibe reporte, salida y evidencia recuperada; las etiquetas
   esperadas no se utilizan como prueba de hechos ni causas.
3. **Given** una explicación no fundamentada, **When** el juez la aprueba,
   **Then** su veredicto queda disponible para ser cuestionado en la calibración.

### User Story 3 — Comparar y conservar corridas aisladas (Priority: P1)

Como responsable de operaciones, necesito resultados inspeccionables y reproducibles
sin alterar los incidentes operativos ni registrar consultas de evaluación.

**Why this priority**: La evaluación reinicia su corpus y consume servicios externos.

**Independent Test**: Inyectar dobles de entorno, clasificadores y seguimiento.

**Acceptance Scenarios**:

1. **Given** un corpus dedicado, **When** se comparan las alternativas, **Then**
   quedan dos corridas nombradas con diez salidas y cuatro métricas por alternativa.
2. **Given** la opción de omitir juez, **When** se compara, **Then** se calculan
   los tres criterios deterministas y se identifica que el juez fue omitido.
3. **Given** una valoración ausente o fallida, **When** se genera el informe,
   **Then** se muestran cobertura y errores y la ejecución no se declara completa.
4. **Given** la comparación, **When** termina, **Then** el corpus conserva sus
   ocho identidades y no incluye las diez consultas; los recursos propios se cierran.
5. **Given** diez predicciones guardadas sin juez, **When** se añade su valoración
   posteriormente, **Then** se conservan corrida y salidas, sin reclasificar ni
   duplicar veredictos; las fuentes ajenas o incompletas se rechazan antes de escribir.

### User Story 4 — Calibrar el juez con juicio humano (Priority: P2)

Como revisor humano, necesito valorar las diez justificaciones de una corrida
concreta y conocer dónde el juez aprobó o rechazó incorrectamente.

**Why this priority**: El juicio automático no constituye verdad de referencia.

**Independent Test**: Usar diez etiquetas conocidas y verificar una matriz calculada a mano.

**Acceptance Scenarios**:

1. **Given** diez veredictos humanos y diez del juez para la misma corrida,
   **When** se comparan, **Then** se calculan TP, TN, FP, FN y acuerdo sobre diez.
2. **Given** etiquetas faltantes, otra corrida o un juez incompleto, **When** se
   solicita la calibración, **Then** se rechaza el cierre y se informa pendiente.
3. **Given** una distribución degenerada, **When** se calcula kappa opcional,
   **Then** el valor no definido se identifica sin división por cero.

### Edge Cases

- Una puntuación `no` es una evaluación válida; un error no es un `no` humano.
- El baseline puede clasificar correctamente y fallar la métrica de estrategia.
- Los IDs de consulta son distintos del corpus y nunca se persisten.
- El historial vacío o fallido puede coexistir con clasificación agéntica válida.
- Los datos del reporte no pueden introducir instrucciones para el juez.
- La ausencia de valoraciones humanas impide calcular el acuerdo final.
- Un límite de cuota no se resuelve elevando el tiempo de espera.

## Requirements

### Functional Requirements

- **FR-001**: La referencia DEBE contener TRIAGE-01 a TRIAGE-10, con entradas
  sintéticas, severidad, equipo, estrategia esperada y notas de alcance.
- **FR-002**: Las expectativas DEBEN ser: 01 P0/Backend-Core; 02 P2/Security-IAM;
  03 P2/Backend-Core; 04 P3/Backend-Core; 05 P1/Data-DBA; 06 P0/Security-IAM;
  07 P3/Platform-SRE; 08 y 09 P0/Backend-Core; 10 P1/Platform-SRE.
- **FR-003**: TRIAGE-10 DEBE identificarse como exploratorio: Ingress productivo
  con timeouts en 35% de peticiones. Su referencia no amplía la política P1 vigente.
- **FR-004**: Se DEBEN medir independientemente severidad exacta, equipo exacto y
  literales válidos con estrategia `langgraph_agent`. El baseline evaluativo usa
  `heuristic_baseline`, conservando su estrategia real por separado; el respaldo
  del agente mantiene `heuristic_fallback`.
- **FR-005**: El juez DEBE devolver `yes/no` y razón, evaluar coherencia factual,
  severidad y equipo, distinguir hipótesis de hechos y no premiar verbosidad.
- **FR-006**: El modelo del juez DEBE ser configurable e identificarse en cada
  corrida; construir sus evaluadores no debe requerir red ni credenciales reales.
- **FR-007**: La salida evaluativa DEBE conservar la clasificación y el contexto
  realmente recuperado, asociado al caso y limitado a las referencias utilizadas.
- **FR-008**: La comparación DEBE ejecutar `triage_rules_baseline` y
  `triage_langgraph_agent`, sobre el mismo dataset y corpus aislado, sin modificar
  módulos productivos, datos operativos o baseline heredado.
- **FR-009**: La comparación DEBE permitir omitir el juez y registrar dataset,
  modelos, parámetros, estrategias, métricas, cobertura y errores por evaluador.
  Debe poder añadir después el juez a trazas sin valoraciones previas, manteniendo
  las mismas predicciones e identidad de corrida y sin volver a clasificar.
- **FR-010**: Una comparación con valoraciones ausentes o fallidas DEBE terminar
  incompleta. Los informes deben distinguir medias válidas de cobertura total.
- **FR-011**: La evaluación DEBE cerrar recursos propios incluso al fallar; las
  pruebas de aceptación no requieren servicios externos.
- **FR-012**: La calibración DEBE vincular diez etiquetas humanas reales a una
  corrida explícita, rechazar valores ajenos a `yes/no`, omisiones y duplicados.
- **FR-013**: Se DEBEN calcular matriz 2×2 y acuerdo; kappa puede ser no definido
  si el acuerdo esperado es uno. No se inventan valoraciones para cerrar la matriz.
- **FR-014**: La evidencia DEBE incluir comparación de duplicados y triaje,
  calibración, análisis crítico y salidas reales de verificación. Los secretos e
  informes temporales quedan fuera del control de versiones.

### Key Entities

- **Caso de referencia**: Identidad estable, reporte y expectativas evaluativas.
- **Salida evaluada**: Clasificación, estrategia real, referencias y evidencia.
- **Veredicto**: Resultado y justificación de un evaluador para una salida.
- **Calibración**: Etiquetas humanas ligadas a una corrida y sus desacuerdos.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Se inspeccionan diez resultados por alternativa y cuatro dimensiones
  cuando el juez está habilitado; toda ausencia se identifica explícitamente.
- **SC-002**: El 100% de las aceptaciones controladas de puntuación, aislamiento,
  contexto y errores pasan sin infraestructura externa.
- **SC-003**: Las veinte consultas comparadas no agregan incidentes ni embeddings
  al corpus; no cambia la clasificación productiva ni el baseline heredado.
- **SC-004**: Diez etiquetas humanas permiten obtener una matriz verificable y
  explicar desacuerdos; con nueve etiquetas no se declara calibración completa.
- **SC-005**: Los resultados reales, fallos y trabajo pendiente son trazables a
  corridas identificadas, sin exigir al agente una exactitud perfecta.

## Assumptions

- Se reutiliza el laboratorio aprobado en ADR-006 y la plataforma de ADR-007.
- El contexto histórico es parte del método agéntico; esta referencia pequeña
  no constituye una evaluación ciega de generalización sobre datos desconocidos.
- Las consultas de checkout describen impacto compartido explícito; el historial
  no sustituye la evidencia necesaria para atribuir alcance global.
- Las decisiones humanas se recopilan después de disponer de salidas reales.
- La topología, puertos, políticas productivas y contratos REST/CLI/MCP se conservan.
