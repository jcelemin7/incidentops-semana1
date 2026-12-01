# Modelo de datos de triaje

## TriageResult

Los campos anteriores conservan su significado y `consistency_ratio` permanece
interno. No se modifica el esquema persistente.

| Field | Constraint |
| --- | --- |
| `TriageResult.strategy` | `heuristic` por defecto; `langgraph_agent` o `heuristic_fallback` según ejecución. |
| `TriageResult.similar_incident_ids` | Tupla vacía por defecto; máximo tres IDs únicos recuperados, ordenados por relevancia y distintos del ID propio. JSON utiliza lista. |

## IncidentCreatedResult

| Field | Constraint |
| --- | --- |
| `IncidentCreatedResult.triage_strategy` | Mismos valores y significado que `TriageResult.strategy`; por defecto `heuristic`. |
| `IncidentCreatedResult.similar_incident_ids` | Mismas restricciones que la referencia de triaje; no equivale a `duplicate_of`. |

## TriageVerdict

Respuesta externa transitoria; no es entidad persistente ni esquema del dominio.

| Field | Constraint |
| --- | --- |
| `TriageVerdict.severity` | Literal canónico P0, P1, P2 o P3. |
| `TriageVerdict.component` | Uno de los seis componentes vigentes de FR-008. |
| `TriageVerdict.recommended_team` | Literal canónico Backend-Core, Platform-SRE, Data-DBA o Security-IAM. |
| `TriageVerdict.rationale` | Texto no vacío, máximo 2000 caracteres. |
| `TriageVerdict.duplicate_group_key` | Texto de máximo 256 caracteres, prefijo del componente seguido de `:` y síntoma no vacío. |

No admite campos extra ni coerción de tipos. El ID de incidente y las referencias
se construyen con datos de entrada/recuperación, no con identidades del modelo.

## Entradas y estados

- `TriageInput.incident_id`: texto no vacío, máximo 128 caracteres; no se normaliza su identidad.
- `TriageInput.raw_text`: texto no vacío, máximo 10000 caracteres; se preserva su contenido.
- Registro conserva título no vacío, estados y fechas vigentes y conflicto por
  identidad existente. La feature no añade transiciones ni reclasifica registros.
