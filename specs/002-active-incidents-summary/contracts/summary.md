# Contratos H002

## REST

`GET /api/v1/incidents/summary` admite `component` y `reference_time` opcionales.
`reference_time` requiere fecha y hora ISO 8601; en URLs se debe codificar el signo `+` si aparece. La respuesta presenta el instante equivalente en Colombia (-05:00).
Respuesta `200`, con JSON:

```json
{
  "reference_time": "2026-11-09T09:00:00-05:00",
  "total_active": 1,
  "breached_count": 0,
  "incidents": [{
    "incident_id": "INC-P2",
    "title": "Consulta lenta",
    "component": "reporting-api",
    "severity": "P2",
    "status": "OPEN",
    "elapsed_minutes": 120,
    "allowed_minutes": 480,
    "remaining_minutes": 360,
    "is_breached": false,
    "requires_escalation": false
  }]
}
```

Validación: `422` con el contrato `error.code=VALIDATION_ERROR`, `message` y
`details` por campo ya usado en H001. Fallos inesperados: `500`,
`error.code=INTERNAL_ERROR`, mensaje genérico y sin trazas. Una consulta vacía
devuelve `200`, ambos totales cero y `incidents=[]`.

Se conserva `POST /triage` y se añade `POST /api/v1/incidents/triage` como alias
con exactamente el mismo contrato. CORS permite GET y POST solo desde los
orígenes configurados.

## CLI

`incidentops summary [--component TEXTO] [--reference-time ISO] [--json]`.
No utiliza HTTP. Con `--json`, stdout contiene únicamente el mismo objeto del
REST; sin esa opción, muestra totales y los campos de cada incidente.
Errores en stderr: salida 2 para entrada inválida y 1 para fallos inesperados;
éxito, incluso sin coincidencias, salida 0. El contrato de triage no cambia.

## Configuración

`DATABASE_URL=sqlite:///ruta/al/archivo.db` selecciona un archivo SQLite; su
directorio padre debe existir. Sin variable, o con `sqlite:///:memory:`, se usa
memoria vacía. No se aceptan otros esquemas todavía. Desde H003 la API conserva
la conexión diferida durante su lifespan y la CLI la cierra al terminar cada
comando. No se crean registros de muestra automáticamente.
