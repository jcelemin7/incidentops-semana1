# Modelo de datos H002

## SummaryQuery

| Campo | Restricción canónica |
| --- | --- |
| SummaryQuery.component | Texto opcional; al indicarlo se quitan espacios exteriores y se rechaza vacío. Coincidencia exacta y sensible a mayúsculas. |
| SummaryQuery.reference_time | Fecha y hora ISO 8601 opcionales; una fecha sin hora se rechaza. Sin zona significa Colombia. Al omitirla se toma el reloj una sola vez. No puede preceder a la creación de un incidente seleccionado. |

## ActiveIncidentItem

Proyección de los modelos existentes, sin límites nuevos: `incident_id`, `title`,
`component` y `severity` se conservan de Incident. `status` solo puede ser OPEN,
IN_PROGRESS o ESCALATION_REQUIRED. `elapsed_minutes`, `allowed_minutes`,
`remaining_minutes`, `is_breached` y `requires_escalation` conservan exactamente
la semántica de SLAEvaluation. El resultado no incluye incidentes RESOLVED.

## ActiveIncidentSummary

| Campo | Restricción canónica |
| --- | --- |
| ActiveIncidentSummary.reference_time | Instante aplicado, serializado ISO 8601 en Colombia, con offset -05:00 explícito. |
| ActiveIncidentSummary.total_active | Entero no negativo, igual a la longitud de incidents. |
| ActiveIncidentSummary.breached_count | Entero no negativo, igual al número de elementos con is_breached verdadero. |
| ActiveIncidentSummary.incidents | Lista de ActiveIncidentItem ordenada por incident_id ascendente; vacía cuando no haya coincidencias. |

Los registros persistidos mantienen el esquema actual de Incident, sin campos
nuevos en H002. La consulta no cambia fechas ni estados almacenados.
