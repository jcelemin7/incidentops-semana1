# Contratos H003

## Registro

`POST /api/v1/incidents` recibe JSON con title y raw_text obligatorios;
incident_id, created_at, status y resolved_at son opcionales, con las reglas de
[data-model.md](../data-model.md). Se rechazan campos adicionales y conversiones
implícitas de tipos. Las fechas se reciben como texto ISO 8601.

Respuesta 201 con los doce campos planos de IncidentCreatedResult, incluidas
clasificación completa, fechas ISO con offset, is_duplicate y duplicate_of.
resolved_at es null en estados abiertos. El título se conserva y no participa
en la clasificación. No se devuelve raw_text ni consistency_ratio.

## Auditoría

`GET /api/v1/incidents/{incident_id}/sla` admite reference_time opcional.
Respuesta 200 con los siete campos actuales de SLAEvaluation.
Un cierre no hace crecer el tiempo después de resolved_at ni incorpora tiempo
posterior a reference_time. No se reconstruye el estado histórico.

## Errores REST

Se mantiene la envoltura error con code, message y details de H001.

| Estado | code | Uso |
| --- | --- | --- |
| 422 | VALIDATION_ERROR | Campos, estados o fechas inválidos. |
| 409 | INCIDENT_ALREADY_EXISTS | Alta con ID existente; original intacto. |
| 404 | INCIDENT_NOT_FOUND | Consulta de un ID inexistente. |
| 500 | INTERNAL_ERROR | Fallo inesperado, sin trazas internas. |

## CLI

- `incidentops create --title TEXTO --text REPORTE [--incident-id ID] [--created-at ISO] [--status ESTADO] [--resolved-at ISO]`
- `incidentops sla --incident-id ID [--reference-time ISO]`

Ambos emiten JSON por defecto; --json lo hace explícito y --human permite
presentación legible. Éxito usa salida 0; los errores de aplicación de estos
comandos usan salida 1 y stderr, sin resultados parciales en stdout. Los errores
de sintaxis propios de Typer mantienen su código de uso. H001/H002 no cambian.

Para persistir entre procesos se requiere DATABASE_URL apuntando a un archivo;
sin configuración el origen en memoria dura durante la aplicación HTTP o una operación CLI. Ningún comando
abre un servidor HTTP ni crea registros de muestra.
