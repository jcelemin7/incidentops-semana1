# Validación de evaluación de triaje

Desde la raíz, con `.env` local y puertos 5434/5000 configurados:

```powershell
uv sync --locked
docker compose --profile eval config -q
docker compose --profile eval up -d db-eval mlflow
uv run ruff check src/ evals/ tests/
uv run pytest -v
uv run --env-file .env python -m evals.run_triage_eval
uv run --env-file .env python -m evals.inspect_eval --experiment incidentops-triage-evals --output .test-artifacts/evals/triage_report.md
```

La comparación completa consume veinte valoraciones nominales del juez. Comprobar
disponibilidad y cuota antes de repetir; `--skip-judge` omite sus llamadas, pero
la clasificación agéntica y embeddings siguen siendo integración real.

Identificar el run_id del agente en el informe. Preparar y completar diez
valoraciones humanas reales, conservando la identidad de esa corrida:

```powershell
uv run --env-file .env python -m evals.calibrate_triage --run-id ID --output .test-artifacts/evals/calibration
uv run --env-file .env python -m evals.calibrate_triage --run-id ID --labels .test-artifacts/evals/calibration/human_labels.json --output .test-artifacts/evals/calibration
```

El contraste admite desacuerdos de calidad; no se espera exactitud perfecta del
agente ni del juez. TRIAGE-10 es exploratorio. Revisar cobertura antes de interpretar
medias, mantener el corpus en ocho IDs y cerrar la evidencia en EVALS_LOG.md.

Si se conservó una corrida completa con `--skip-judge`, añadir sus valoraciones
cuando exista cuota, sin repetir clasificación ni alterar la revisión humana:

```powershell
uv run --env-file .env python -m evals.run_triage_eval --judge-existing ID
```

Este modo admite baseline o agente, pero rechaza predicciones ajenas, incompletas
o con juez ya presente. Conserva run_id y huella de salida y registra la etapa
posterior mediante parámetros posthoc y tag judge_stage.

La evaluación posterior verificada usa `GEMINI_JUDGE_MODEL=gemini-3.5-flash-lite`.
Las dos corridas documentadas en EVALS_LOG.md ya tienen juez completo; no repetir
sus valoraciones. `.gitattributes` conserva LF en el dataset para reproducir su
huella original incluso en Windows. La calibración completada tiene acuerdo80%
y Kappa -0.1111; los desacuerdos forman parte de la evidencia, no se corrigen
alterando etiquetas o predicciones.
