# Contratos de clasificación y registro

## Triaje

REST conserva `POST /api/v1/incidents/triage` y el alias `POST /triage`.
CLI conserva `incidentops triage --incident-id ID --text TEXTO --json` y stdin.
MCP conserva `triage_incident(incident_id, raw_text)`.

La [evolución de seguridad H007](../../008-security-hardening-gates/contracts/security.md)
añade autenticación HTTP cuando hay clave configurada y límites REST
ID64/título200/reporte4000. La validación compartida de CLI/MCP permanece
ID128/reporte10000. Las referencias representan candidatos limpios utilizables;
el historial en cuarentena se excluye también del respaldo. Los campos de salida
no cambian.

Los seis campos anteriores permanecen; se agregan:

```json
{"strategy": "langgraph_agent", "similar_incident_ids": ["INC-HISTORICAL"]}
```

HTTP 200 y CLI exit 0 también representan éxito con respaldo. Ausencia de
`GEMINI_API_KEY` o fallo de IA devuelve `heuristic_fallback`; ausencia de clasificador inyectado
mantiene `heuristic`. No se persiste el reporte.

## Registro

REST conserva `POST /api/v1/incidents`, CLI `incidentops create` y MCP
`create_incident`. Conserva todos sus campos y agrega:

```json
{"triage_strategy": "langgraph_agent", "similar_incident_ids": ["INC-HISTORICAL"]}
```

No agrega `strategy` en creación. `is_duplicate` y `duplicate_of` siguen siendo
la advertencia independiente del detector de duplicados. Las referencias no se
guardan en la tabla de incidentes ni alteran la evaluación SLA.

## Validación y fallos

- ID/reporte inválido: HTTP 422, CLI exit 1 y `VALIDATION_ERROR` en MCP.
- CLI con opciones faltantes/desconocidas o fuente incorrecta: exit 2.
- Identidad ya registrada: HTTP 409 y errores previos CLI/MCP, sin sobrescritura.
- Registro con persistencia no disponible: mantiene error operativo; triaje
  directo continúa con IA sin historial o respaldo.
- Error/timeout del modelo y salida inválida: respuesta de clasificación por
  reglas, sin diagnóstico privado en los resultados.
- Stdout contiene únicamente JSON, salida humana solicitada o protocolo MCP,
  según interfaz; los diagnósticos van a stderr.
