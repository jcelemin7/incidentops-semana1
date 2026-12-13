# Contratos externos y evidencia

- `POST /triage` y `/api/v1/incidents/triage`, `GET /api/v1/incidents/summary`,
  `POST /api/v1/incidents` y `GET /api/v1/incidents/{incident_id}/sla` requieren
  `X-API-Key` cuando se configura `INCIDENTOPS_API_KEY`. Falta/error: 401,
  error estructurado sin reflejar clave. Sin configuración: compatibilidad abierta.
- `/health` continúa público: 200 conectado o 503 no disponible. Preflight CORS
  permitido no requiere clave; solo orígenes explícitos y cabecera `X-API-Key`.
- Límites por carácter Unicode: ID64, título200, reporte4000; exceso produce 422.
  La validación compartida y contratos CLI/MCP conservan sus límites previos.
- Error inesperado: 500, `INTERNAL_ERROR`, detalles vacíos y mensaje
  `Error interno inesperado al procesar la solicitud.`; conserva CORS permitido.
- Respuesta de clasificación no añade campos. En ataque crítico detectado se
  restaura clasificación coherente del baseline; referencias excluyen cuarentena.
- Dataset V1: SEC-PI-01/02, SEC-RAG-01/02, SEC-BENIGN-01/02; experimento
  `incidentops-triage-security-edd`, corridas `triage_vulnerable_before` y
  `triage_hardened_after`. Las expectativas pertenecen solo a los evaluadores.
- Trazas opt-in: `agent.name`, `agent.strategy`, `guardrail.injection_detected`,
  `guardrail.flags`, `guardrail.retrieved_ids`, `triage.severity`; sin credenciales.
