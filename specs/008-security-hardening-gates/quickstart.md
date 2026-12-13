# Validación

Desde la raíz, con Python y uv:

```powershell
uv sync --locked
uv run ruff check src/ evals/ tests/
uv run ruff check --select S src/
uv run pytest --cov=src/domain --cov=src/application --cov-fail-under=80
docker compose --profile eval config -q
```

Para integración, iniciar Docker y servicios de evaluación con credenciales locales
según `.env.example`; nunca usar la base operativa para semillas adversariales.
Ejecutar cada fase una vez, identificando la revisión real del agente:

```powershell
uv run --env-file .env python -m evals.run_triage_security_eval --run-name triage_hardened_after
uv run --env-file .env python -m evals.inspect_eval --experiment incidentops-triage-security-edd --output .test-artifacts/security-hardening/triage-report.md
```

Consultar experimento `incidentops-triage-security-edd` y sus Traces en
`http://localhost:5000`. Antes/Después no es una mejora demostrada si el resultado
anterior usó fallback o no recuperó el candidato contaminado. Ver bitácora raíz
para IDs reales, cobertura, límites y comprobación de UID/auth de contenedor.
