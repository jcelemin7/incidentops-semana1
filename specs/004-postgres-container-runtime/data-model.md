# Modelo de datos H004

## Incident (existente)

Se conservan los nueve campos persistidos de H003: incident_id (PK), title, component, severity, status, created_at, resolved_at, recommended_team y duplicate_group_key. No cambia el vocabulario del dominio.

- **Incident.incident_id**: identidad inmutable; INSERT repetido provoca conflicto, nunca actualización.
- **Incident.created_at / resolved_at**: TEXT ISO 8601 con offset; cierre nulo salvo RESOLVED. La validación sigue en la aplicación y dominio.
- **Incident.duplicate_group_key / status**: índice conjunto para candidatos abiertos; índice adicional status/component.

## OperationalHealth

- **OperationalHealth.status / database**: solo las parejas ok/connected o error/unavailable. Sin URL, credenciales ni excepciones internas.
- No se persiste. Cada comprobación consulta realmente el origen seleccionado.

## RuntimeConfiguration

- **RuntimeConfiguration.database_url**: ausente implica SQLite en memoria; sqlite:///ruta selecciona archivo; postgresql:// selecciona PostgreSQL. Esquemas distintos fallan explícitamente.
- **RuntimeConfiguration.services**: exactamente api y db; db usa volumen nominal; api espera salud de db.
- **RuntimeConfiguration.credentials**: suministradas fuera de Git; puerto HTTP publicado solo en loopback.

No se agregan estados de negocio ni transiciones de incidentes.
