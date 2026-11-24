# Investigación H004

- **Decisión:** psycopg 3 con conexión síncrona, filas por nombre y transacciones explícitas. **Razón:** encaja con el puerto síncrono y evita ORM. **Alternativa:** convertir toda la aplicación a async añade alcance sin necesidad actual. [Documentación oficial](https://www.psycopg.org/psycopg3/docs/basic/usage.html).
- **Decisión:** INSERT estricto y traducción de conflicto de identidad. **Razón:** preservar la decisión aprobada en H003. **Alternativa descartada:** upsert que reemplaza incidentes.
- **Decisión:** SELECT 1 real, connect_timeout=3 y statement_timeout=3000; descartar conexiones propias fallidas y reconectar en una consulta posterior. **Razón:** disponibilidad verificable sin repetir escrituras. **Alternativa:** indicador fijo no prueba conectividad.
- **Decisión:** timestamps TEXT ISO 8601 en ambos motores. **Razón:** conservar offset y calendario del SLA sin alterar el dominio. **Alternativa:** normalizar almacenamiento a UTC perdería la zona de creación relevante.
- **Decisión:** imagen Python 3.12-slim, uv 0.12.9, dependencias bloqueadas, PostgreSQL 16-alpine y volumen separado. **Razón:** entorno reproducible con dependencias del sistema acotadas. [uv y Docker](https://docs.astral.sh/uv/guides/integration/docker/).
- **Decisión:** depends_on service_healthy, pg_isready y comprobación HTTP de la aplicación. **Razón:** arranque dependiente de disponibilidad. [Compose](https://docs.docker.com/compose/how-tos/startup-order/).

No quedan decisiones de producto pendientes. Las pruebas con dobles no acreditan SQL ejecutado en PostgreSQL; esa evidencia requiere integración real.
