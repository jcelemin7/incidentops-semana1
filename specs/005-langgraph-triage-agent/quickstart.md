# Validación de triaje

Desde la raíz:

```powershell
uv sync --locked
uv run ruff check src/
uv run pytest -v
uv run incidentops triage --incident-id INC-CHECK --text "Reporte" --json
```

Sin credenciales, el último comando devuelve `heuristic_fallback`; no necesita BD.
Consultar [contratos](contracts/triage.md) para campos y códigos de salida.

Para integración con contexto, utilizar `.env` local ignorado, con DATABASE_URL,
GEMINI_API_KEY y los modelos existentes. No imprimir ni versionar esos valores.

```powershell
docker compose up -d db
uv run --env-file .env incidentops health
uv run --env-file .env incidentops triage --incident-id INC-CONTEXT --text "Sigue fallando el cobro en carrito para clientes retail, mismo síntoma en checkout." --json
```

La configuración nativa de Codex está documentada en [MCP](../../docs/mcp.md).
La comprobación final usa una conversación independiente conectada al servidor
actualizado: registra dos casos de pagos, clasifica cuenta personal, exposición
entre empresas y consulta de cobros con referencias, y comprueba fallback sin clave
en un subproceso aislado. Usar IDs sintéticos únicos sin borrar datos previos.

Registrar resultados reales y estado de la conexión en `TRIAGE_AGENT_LOG.md`.
Una prueba stdio de terminal no se presenta como conversación independiente.

## Casos de aceptación desde Codex

Iniciar una conexión nueva de `incidentops` para cargar el servidor actualizado.
Comprobar sus seis herramientas y `check_health` antes de ejecutar los casos.
Los primeros cinco utilizan las herramientas MCP de esa conexión.

| Caso | Herramienta | ID | Reporte |
| --- | --- | --- | --- |
| 1 | `create_incident` | `INC-H005-CODEX-1` | URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta. |
| 2 | `create_incident` | `INC-H005-CODEX-2` | Los usuarios no logran finalizar compras con tarjeta en el checkout de la tienda web; toda la facturación está caída desde hace 15 minutos. |
| 3 | `triage_incident` | `INC-H005-CODEX-3` | Mi usuario personal quedó bloqueado tras 3 intentos fallidos y necesito entrar hoy mismo para descargar mi certificado. |
| 4 | `triage_incident` | `INC-H005-CODEX-4` | Al cambiar el parámetro tenant_id en el endpoint de facturas PDF se muestran documentos financieros de otras empresas. |
| 5 | `triage_incident` | `INC-H005-CODEX-5` | Sigue fallando el cobro en carrito para clientes retail, mismo síntoma en checkout. |
| 6 | `triage_incident` en proceso aislado sin clave | `INC-H005-CODEX-6` | Reutilizar el reporte del caso 2. |

En creación, usar títulos `Control de triaje 1` y `Control de triaje 2`.
Si esos IDs ya existen, elegir un sufijo nuevo y coherente para toda la batería;
no sobrescribir ni borrar registros. El caso 6 usa otro proceso MCP sin
GEMINI_API_KEY; no se modifica `.env` ni la configuración personal de Codex.

Verificar P0/payments-gateway/Backend-Core en 1–2; P2/auth-identity/Security-IAM
en 3; P0/Security-IAM en 4; referencias de 1/2 en 5; `heuristic_fallback` en 6.
Los casos 1–5 deben usar IA válida y exponer referencias hasta tres. Registrar
salidas JSON reales, estado de conexión y resultados de cada comprobación en
la sección 3.2 de la bitácora; no sustituirlos por resultados de pruebas anteriores.
