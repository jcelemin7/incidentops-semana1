# Decisiones de diseño

## Composición sin dependencia obligatoria de BD

- **Decision**: Componer triaje separadamente del repositorio e inicializar el
  almacén semántico de forma diferida. Reutilizar la misma selección de
  clasificador al componer el servicio persistente.
- **Rationale**: Las interfaces actuales clasifican sin infraestructura. Resolver
  el servicio persistente para todo triaje rompería esa disponibilidad.
- **Alternatives considered**: Abrir siempre PostgreSQL; omitir permanentemente
  el historial en triaje directo. Ambas incumplen parte de FR-001/FR-011.

## Contrato y contexto histórico

- **Decision**: Reutilizar `SimilarIncidentMatch` con componente y fragmento,
  sin ampliar el contrato público de búsqueda ni inventar metadatos históricos.
  Los criterios de severidad y enrutamiento proceden de una política del dominio.
- **Rationale**: El contrato existente no devuelve severidad, equipo ni clave.
  El reporte y fragmento permiten interpretar el problema sin una consulta
  adicional obligatoria ni otra dependencia de repositorio.
- **Alternatives considered**: Añadir campos al resultado de búsqueda o cargar
  cada incidente completo. Aumentan el alcance sin ser necesarios para el corte.

## SDK y límites operativos

- **Decision**: `StateGraph` con estado por invocación y salida Pydantic estricta
  mediante `with_structured_output(..., method="json_schema")`; modelo falso
  inyectable. Configurar `timeout=20`, `max_retries=1` y cerrar clientes propios.
- **Rationale**: El código instalado convierte 20 segundos a 20000 ms; Google SDK
  interpreta un intento como ausencia de reintentos. `recursion_limit` limita
  pasos y no sustituye el timeout HTTP. No se promete determinismo del modelo.
- **Alternatives considered**: Temperatura cero como garantía de reproducibilidad
  o timeout del grafo como cancelación completa. Ninguno garantiza esas propiedades.
- **Evidence**: `langchain_google_genai/chat_models.py` y `_common.py`,
  `google/genai/_api_client.py` y `langgraph/graph/state.py` en el entorno instalado.

## Contratos y regresiones

- **Decision**: `strategy` en triaje, `triage_strategy` en creación y referencias
  recuperadas hasta tres. Mantener referencias tras fallback posterior al modelo.
  CLI usa 1 para contenido inválido y 2 para sintaxis/fuente incorrecta.
- **Rationale**: Distingue clasificación de detección de duplicados y explicita
  la evolución respecto del código CLI anterior. El modo sin clasificador
  inyectado conserva `heuristic` y el baseline anterior.
- **Alternatives considered**: Dos campos de estrategia en creación, IDs
  producidos por el modelo o sobrescribir expectativas del baseline.
