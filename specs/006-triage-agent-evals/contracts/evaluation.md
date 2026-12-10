# Contratos de evaluación

## Runner

`uv run --env-file .env python -m evals.run_triage_eval [--skip-judge]`

Experimento `incidentops-triage-evals`; corridas `triage_rules_baseline` y
`triage_langgraph_agent`. predict_fn recibe únicamente incident_id y raw_text.
La salida conserva TriageResult y añade raw_strategy y retrieved_context.

Evaluadores: severity_exact_match, team_exact_match, domain_contract_and_strategy,
y triage_rationale_quality cuando el juez está habilitado. Los tres primeros y
el juez devuelven yes/no con razón. La métrica de contrato exige literales válidos
y estrategia agéntica, por lo que el baseline obtiene no sin implicar una caída.

La consola incluye medias y detalle por caso. Exit 0 significa evaluadores
configurados completos, aunque haya no; exit 1 indica configuración, infraestructura
o cobertura incompleta. Los mensajes públicos no exponen secretos ni DSN.

## Completar el juez sobre trazas conservadas

`uv run --env-file .env python -m evals.run_triage_eval --judge-existing ID`
añade únicamente el juez a diez predicciones completas de una corrida anterior
sin veredictos de ese juez. Es incompatible con `--skip-judge`. No recrea el corpus,
ni invoca clasificación o embeddings; conserva run_id y huella de inputs/outputs.
Rechaza dataset distinto, corrida sin terminar, casos faltantes o juez ya presente.

El parámetro `judge_enabled` describe la etapa original; `posthoc_judge_model`,
`posthoc_judge_rubric_sha256`, `posthoc_prediction_sha256` y el tag `judge_stage`
identifican la etapa posterior. Un fallo no se convierte en veredicto válido.

## Inspección y calibración

El inspector existente recibe `--experiment incidentops-triage-evals` y puede
exportar un informe temporal bajo `.test-artifacts/evals/`.

`uv run --env-file .env python -m evals.calibrate_triage --run-id ID --output DIR`
genera un formulario humano y una revisión ciega de diez explicaciones.
Con `--labels ARCHIVO` calcula la calibración, solo si las diez respuestas humanas
y del juez son válidas y corresponden al mismo run_id. Nunca completa etiquetas.

El formulario contiene run_id y cases: case_id, human_verdict (inicialmente null)
y comment. Los resultados identifican TP/TN/FP/FN, acuerdo y kappa opcional.
Se preservan salidas y etiquetas cuando el cálculo queda pendiente.
