# Contrato operativo

## Salud

GET /health y `uv run incidentops health` consultan el mismo caso de uso.

| Origen | HTTP | CLI | JSON |
| --- | --- | --- | --- |
| Accesible mediante SELECT 1 | 200 | 0 | {"status":"ok","database":"connected"} |
| Conexión o consulta fallida | 503 | 1 | {"status":"error","database":"unavailable"} |

CLI emite JSON en stdout por defecto; `--human` muestra los mismos campos. No imprime secretos ni trazas. Salud describe acceso al origen; no certifica todas las operaciones de negocio.

Conexión dedicada: espera de conexión y consulta limitadas a tres segundos cada una. Una conexión HTTP propia fallida se descarta para permitir reconexión posterior. Ninguna escritura se reintenta automáticamente.

## Selección y compatibilidad

DATABASE_URL admite ausencia, sqlite:///ruta y postgresql://usuario:clave@host:puerto/base. Los adaptadores satisfacen IncidentRepositoryPort, incluyendo check_health y close. Los contratos H001–H003 se conservan; identidad repetida sigue siendo 409 REST y salida 1 CLI.

## Contenedores

Compose contiene api y db, volumen persistente, pg_isready, comprobación de /health y dependencia service_healthy. Las credenciales se leen del entorno local ignorado; `.env.example` documenta los nombres sin contener secretos reales. La configuración se valida sin daemon; inicio y reinicios requieren motor activo.
