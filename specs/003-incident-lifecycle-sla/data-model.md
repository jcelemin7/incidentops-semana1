# Modelo de datos H003

## CreateIncidentInput

| Campo | Restricción canónica |
| --- | --- |
| CreateIncidentInput.title | Texto obligatorio, no vacío ni de solo espacios; conservar el valor recibido. |
| CreateIncidentInput.raw_text | Texto obligatorio no vacío, máximo 10 000 caracteres, igual que triaje. |
| CreateIncidentInput.incident_id | Texto opcional; si se proporciona, no vacío y máximo 128 caracteres. Si falta se genera INC-HEX8. Una identidad existente se rechaza sin sobrescritura. |
| CreateIncidentInput.created_at | Fecha y hora ISO 8601 opcionales; si falta, reloj actual una sola vez. Naïve = Colombia; conservar el instante y zona explícitos. |
| CreateIncidentInput.status | OPEN por defecto; enum del dominio. |
| CreateIncidentInput.resolved_at | Obligatoria para RESOLVED y no anterior a created_at; se rechaza en estados abiertos. Mismas reglas temporales que created_at. |

## Incident

Se conservan los campos anteriores y se añaden:

| Campo | Restricción canónica |
| --- | --- |
| Incident.recommended_team | TeamName opcional, None para registros anteriores; valores del enum RecommendedTeam existente. |
| Incident.duplicate_group_key | Texto opcional, None para registros anteriores; las nuevas altas usan la clave producida por el dominio. |

TeamName es un alias del tipo de equipos existente, no un segundo catálogo.
Las fechas se guardan como ISO 8601 en TEXT, sin perder sus offsets explícitos.

## IncidentCreatedResult

Proyección plana: incident_id, title, component, severity, status, created_at,
resolved_at, rationale, recommended_team y duplicate_group_key conservan los
tipos y restricciones anteriores del dominio. No incluyen consistency_ratio.

| Campo | Restricción canónica |
| --- | --- |
| IncidentCreatedResult.is_duplicate | Booleano igual a bool(duplicate_of). |
| IncidentCreatedResult.duplicate_of | Lista ordenada de IDs abiertos con la misma clave, sin el propio ID ni RESOLVED. |

## SLAQuery

| Campo | Restricción canónica |
| --- | --- |
| SLAQuery.incident_id | ID requerido no vacío, máximo 128 caracteres; inexistente implica 404. |
| SLAQuery.reference_time | Fecha y hora opcionales; se toma el reloj si falta. No puede preceder a la creación. La evaluación se detiene en el menor instante entre referencia y cierre. |

El resultado reutiliza SLAEvaluation. La brecha conserva el criterio existente
de superar estrictamente el presupuesto; escalamiento respeta el estado actual.
