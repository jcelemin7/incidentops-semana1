# Verificación H003

```powershell
$env:DATABASE_URL = "sqlite:///incidentops.db"
uv run incidentops create --title "Consulta lenta" --text "El reporte tarda varios segundos" --incident-id INC-DEMO --created-at "2026-11-06T17:00:00"
uv run incidentops sla --incident-id INC-DEMO --reference-time "2026-11-09T09:00:00"
uv run ruff check src/
uv run pytest -v
```

La auditoría debe devolver 120 minutos consumidos de 480, 360 restantes y ambas
banderas falsas. Repetir el ID debe fallar sin alterar el registro original.
Repetir el texto con otro ID debe avisar de la equivalencia abierta.
La API usa las operaciones de [contracts/lifecycle.md](contracts/lifecycle.md).
