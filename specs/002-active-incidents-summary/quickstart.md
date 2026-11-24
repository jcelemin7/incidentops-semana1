# Verificación H002

Desde la raíz:

```powershell
uv sync
uv run ruff check src/
uv run pytest -v
uv run incidentops summary --reference-time "2026-11-09T09:00:00" --json
uv run uvicorn src.adapters.inbound.api.app:create_app --factory --host 127.0.0.1
```

Sin origen configurado, el resumen queda vacío. Para leer datos locales ya
existentes, configura `$env:DATABASE_URL = "sqlite:///incidentops.db"` antes de
ejecutar CLI o servidor. No se crean datos al consultar.

El servidor expone `/api/v1/incidents/summary`; admite filtro por componente e
instante opcional. Los casos con datos sintéticos se verifican automáticamente
en `tests/test_spec_002_summary.py`, incluyendo paridad, errores y límites de SLA.
