# Validación H004

Desde la raíz, ejecutar `uv sync --locked`, `uv run ruff check src/` y `uv run pytest -v`. Estas pruebas no necesitan PostgreSQL ni Docker activo.

Sin DATABASE_URL, `uv run incidentops health` debe devolver ok/connected y salida 0. Para compartir datos locales, configurar DATABASE_URL=sqlite:///incidentops.db. Consultar [contrato](contracts/runtime.md) para salud fallida y selección de motor.

Con Docker Desktop activo:

1. Crear `.env` a partir de `.env.example` y establecer una contraseña local segura, compatible con URL; nunca versionarlo.
2. Ejecutar `docker compose config -q` y `docker compose up -d --build`.
3. Consultar `http://127.0.0.1:8000/health` y `docker compose exec -T api uv run --no-sync incidentops health`.
4. Registrar un incidente con `docker compose exec -T api uv run --no-sync incidentops create --incident-id INC-RUNTIME --title Demo --text "Reporte"`.
5. Ejecutar `docker compose restart`, esperar salud y consultar SLA del mismo ID. Para comprobar también el volumen tras reemplazar contenedores, ejecutar `docker compose up -d --force-recreate --wait` y repetir la consulta. Los datos deben permanecer.
6. Detener con `docker compose down` si se desea; no borrar el volumen para comprobar persistencia.

Registrar por separado configuración validada, pruebas locales e integración real. Un motor inactivo deja el último apartado pendiente.
