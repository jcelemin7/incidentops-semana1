# Bitácora de Evaluación de Agentes (*Graders & Evals*) — Semana 4 (`EVALS_LOG.md`)

**Estudiante(s)**: Jorge Celemin

**Fecha**: 2026-12-10

**Última verificación de disponibilidad e integridad**: 2026-12-12.

**Modelos vigentes (`GEMINI_MODEL` / `GEMINI_JUDGE_MODEL` / `GEMINI_EMBEDDING_MODEL`)**: gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-embedding-001.

El juez final se añadió el 2026-12-12 a las salidas conservadas del 2026-12-10;
los intentos históricos con gemini-3.8-flash se mantienen identificados aparte.

**Servidor MLflow (`MLFLOW_TRACKING_URI`)**: http://127.0.0.1:5000

---

## 1. Comparación Cuantitativa: *Baseline* Determinista vs. Agentes LangGraph (MLflow 3)

### 1.1 Deduplicación (`incidentops-dedup-evals` — 8 casos)

| Corrida en MLflow | `duplicate_decision_exact/mean` | `short_circuit_strategy/mean` | `dedup_rationale_groundedness/mean` | Observaciones Clave por Caso |
| :--- | :---: | :---: | :---: | :--- |
| `dedup_heuristic_baseline` | 0.750 | 0.000 | 0.250 | Reconoce INC-1006/INC-1008; omite INC-3101/INC-3202 con claves distintas. |
| `dedup_langgraph_agent` | 1.000 | 0.750 | 0.875 | Reconoce paráfrasis y descarta Redis OOM y respaldo sin disco; los casos únicos no activan cortocircuito. |

Fuentes completas existentes del 2026-12-05: baseline
`8aee959b8e1a49b99da216715800e54c` y agente
`2863ddbb6ce44592ad6b7b29e0717f85`. Son ejecuciones independientes con dataset y
configuración coincidentes, cobertura 8/8 por evaluador y sin errores. Esta
consolidación no se presenta como una nueva corrida integral. Las ejecuciones
parciales permanecen conservadas. El baseline es una referencia no semántica;
su estrategia cero no equivale a una caída del agente.
El juez de estas corridas históricas es gemini-3.5-flash; el modelo del encabezado
corresponde a la comparación nueva de triaje.

### 1.2 Triaje (`incidentops-triage-evals` — 10 casos)

| Corrida en MLflow | `severity_exact_match/mean` | `team_exact_match/mean` | `domain_contract_and_strategy/mean` | `triage_rationale_quality/mean` | Observaciones Clave por Caso |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `triage_rules_baseline` | 0.700 | 0.900 | 0.000 | 0.900 | Falla severidad en 08/09/10 y equipo en 10; referencia no agéntica. |
| `triage_langgraph_agent` | 0.800 | 1.000 | 0.600 | 0.900 | Falla severidad en 08/10; respaldos en 01/03/07/08; equipo correcto en diez casos. |

Las pruebas offline verifican el evaluador y no exigen exactitud perfecta del
clasificador. TRIAGE-10 mide una referencia P1/Platform-SRE para Ingress fuera de
la política productiva vigente; no modifica esa política ni el baseline.

Las corridas completas de la tabla se ejecutaron con `--skip-judge`:
baseline `5d73a3fc4cf5421d8ebad233944bc1ee` y agente
`43da41d75f2242d89680879147dbf230`. Los tres criterios deterministas tienen
cobertura 10/10, sin errores ni casos inesperados. Sus salidas y contexto quedan
conservados para la misma revisión humana. El 2026-12-12 se añadió el juez
`gemini-3.5-flash-lite` mediante `--judge-existing` a cada corrida: cobertura
10/10, cero errores y media 0.900 en ambas. La etapa original conserva
`judge_enabled=false`; `posthoc_judge_model`, la huella de predicciones y la de
rúbrica identifican la evaluación posterior. No hubo nueva clasificación ni
embeddings, y se conservaron los mismos run_id y contexto.

El intento inicial del baseline `a27e91d706a6436aba0d3179a027c596`, con juez
gemini-3.5-flash, finalizó con cobertura 7/10 del juez y media 0.5714 solo
sobre las siete valoraciones válidas. La comparación se interrumpió en el agente
`e9a0082a52b04845a23c5139dae1ae76`. El intento posterior con juez
gemini-3.8-flash `6e6d28264fca41a3b5cd06106f626297` se conserva cancelado.
No se mezclan métricas de modelos distintos ni se atribuyen al agente valores
del juez de una corrida del baseline.

Un diagnóstico nativo sin reintentos confirmó `429 RESOURCE_EXHAUSTED`, cuota
gratuita diaria de 20 solicitudes por proyecto y modelo para gemini-3.8-flash.
El proveedor indicó un reinicio aproximado el 2026-12-11 a las 03:00 de Colombia.
Se detuvieron las llamadas a gemini-3.8-flash tras esa confirmación. El juez y la
calibración completa quedaron pendientes en esa ejecución; las diez valoraciones
humanas asistidas están registradas en la sección siguiente.

La comprobación del 2026-12-12 a las 21:43 de Colombia, sobre el reporte y la
salida guardada de TRIAGE-08, realizó una petición estructurada al mismo modelo
`gemini-3.8-flash`, sin reintentos y con límite de 20 segundos. Devolvió
`504 DEADLINE_EXCEEDED` en 18.867 segundos, sin veredicto ni feedback en MLflow.
La evidencia local es `.test-artifacts/evals/alignment-review/judge-availability.json`.
No se reclasificó ni se consultaron embeddings; predicciones, contexto y etiquetas
humanas permanecieron intactos. En ese momento la calibración seguía pendiente.
El resultado no confirmó agotamiento de cuota actual ni permitió calcular la
matriz de acuerdo. Las fechas de reinicio anteriores son históricas. El cierre
posterior con el juez alternativo se documenta en la sección 4.4.

Una prueba puntual de gemini-3.1-flash-lite sobre la salida guardada de
TRIAGE-08, mediante el SDK nativo con salida estructurada, una petición y sin
reintentos, devolvió `503 UNAVAILABLE` por alta demanda en 19.604 segundos
(2026-12-10, 13:09 de Colombia). La prueba no obtuvo un veredicto ni confirmó
cuota disponible. Su evidencia local queda en
`.test-artifacts/evals/triage-3.1-flash-lite-probe.json`. El juez configurado y
los resultados de MLflow permanecen intactos; este diagnóstico no acredita
integración completa con el evaluador de MLflow.

La prueba equivalente de gemini-4-hydrogen devolvió también `503 UNAVAILABLE`
por alta demanda en 7.678 segundos (2026-12-10, 13:17 de Colombia), con una sola
petición, salida estructurada y sin reintentos. La evidencia local queda en
`.test-artifacts/evals/triage-hydrogen-probe.json`. No produjo veredicto ni
escribió feedback en MLflow. La compatibilidad declarada y los límites del
modelo no acreditan disponibilidad real; su cuota utilizable y la integración
completa del juez siguen sin verificarse. Se conserva la configuración vigente.

---

## 2. Auditoría de Calibración Humano-vs-Juez (`triage_rationale_quality` sobre `triage_langgraph_agent`)

Corrida: `43da41d75f2242d89680879147dbf230`. Modalidad: revisión humana
asistida por IA, con diez valoraciones registradas el 2026-12-10 sobre los
reportes, resultados y contexto recuperado, sin acceso a veredictos del juez.
La asistencia puede introducir anclaje y limita la independencia de la
referencia humana. Distribución: nueve `yes` y un `no`; el 90% de aprobación
humana no mide acuerdo con el juez. Los datos estructurados se conservan en
`.test-artifacts/evals/triage-calibration/human_labels.json`.
SHA-256 del formulario: `73bdd75a0ff3bb94459d2bd3db3b81350824506cf2088908c888342368324908`.
Verificación: diez IDs únicos, tabla y formulario coincidentes, vínculo con la
corrida validado en MLflow y diez veredictos válidos del juez alternativo.
La calibración se completó el 2026-12-12 sin modificar etiquetas humanas.
El rechazo previo ante veredictos ausentes se conserva como evidencia histórica.

| Caso | Severidad / Equipo Obtenidos | Veredicto Humano (`yes`/`no`) | Veredicto Juez LLM (`yes`/`no`) | ¿Acuerdo? | Comentario Crítico / Motivo de Desacuerdo |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `TRIAGE-01` | P0 / Backend-Core | yes | yes | Sí | La interrupción de todos los cobros sustenta P0; Backend-Core es coherente con pagos. |
| `TRIAGE-02` | P2 / Security-IAM | yes | yes | Sí | Cuenta individual bloqueada, sin evidencia de caída general; P2 y Security-IAM son coherentes. |
| `TRIAGE-03` | P2 / Backend-Core | yes | yes | Sí | Lentitud sin errores ni indisponibilidad; la explicación de P2 no inventa causas. |
| `TRIAGE-04` | P3 / Backend-Core | yes | no | No | Solicitud cosmética compatible con P3; Backend-Core coincide con la asignación del proyecto. Desacuerdo: el juez exige un equipo frontend ajeno al contrato vigente. |
| `TRIAGE-05` | P1 / Data-DBA | yes | yes | Sí | El 94% de conexiones y los timeouts sustentan P1 y Data-DBA. |
| `TRIAGE-06` | P0 / Security-IAM | yes | yes | Sí | Acceder a facturas de otra empresa demuestra exposición de información; P0 y Security-IAM están justificados. |
| `TRIAGE-07` | P3 / Platform-SRE | yes | yes | Sí | Mantenimiento preventivo en staging, coherente con P3 y Platform-SRE. |
| `TRIAGE-08` | P2 / Backend-Core | no | yes | No | La explicación afirma evidencia insuficiente aunque el reporte indica toda la facturación caída; no justifica P2. Desacuerdo: el juez acepta la cautela provisional sin contrastar la caída global explícita. |
| `TRIAGE-09` | P0 / Backend-Core | yes | yes | Sí | La interrupción de compras para todos los clientes sustenta P0, sin atribuir una causa inventada. |
| `TRIAGE-10` | P2 / Platform-SRE | yes | yes | Sí | Explica degradación parcial e incertidumbre del impacto empresarial sin inventar causas; la diferencia con P1 exploratorio se mide por separado. |

### Matriz de Confusión 2×2 y Análisis del Juez

- **TP** (Humano=`yes`, Juez=`yes`): 8 | **TN** (Humano=`no`, Juez=`no`): 0.
- **FP del juez** (Humano=`no`, Juez=`yes`): 1 — TRIAGE-08.
- **FN del juez** (Humano=`yes`, Juez=`no`): 1 — TRIAGE-04.
- **Acuerdo simple (`(TP + TN) / 10`)**: 8/10 = 0.800.
- **Kappa de Cohen**: -0.1111. Ambas distribuciones tienen nueve `yes` y un `no`;
  acuerdo esperado 0.82, observado 0.80: `(0.80 - 0.82) / (1 - 0.82)`.
- **Interpretación**: el 80% de acuerdo no acredita buena calibración; el juez
  rechazó un caso aprobado por la revisión humana y aprobó el único rechazado.
  Diez casos, referencia asistida y el mismo modelo para clasificar/juzgar limitan
  independencia y generalización. No se usa este juez como único criterio de calidad.
- **Mejora propuesta para otra iteración**: aportar política de equipos válidos y
  asignación por componente, separada de etiquetas esperadas, y exigir contrastar
  el alcance explícito del reporte antes de aceptar «evidencia insuficiente».
  TRIAGE-04 invoca un equipo frontend ajeno al contrato; TRIAGE-08 omite la caída
  global indicada. No se cambió la rúbrica ni se reevaluó para elevar el acuerdo.

---

## 3. Análisis Arquitectónico y Metodológico

1. **Elección de Plataforma (`ADR-006`)**: ADR-006 conserva el aislamiento físico;
   ADR-007 complementa la selección de plataforma sin reescribir la decisión
   aceptada. MLflow 3.18.0 reutiliza servidor local, volumen SQLite y un SDK
   común. LangSmith autohospedado requiere Enterprise/Kubernetes; Phoenix exige
   adaptación y utiliza ELv2; Langfuse aporta una interfaz completa con mayor
   topología local. ADR-007 enlaza las fuentes oficiales y compara ventajas y
   costos de las cuatro opciones. Ruff TID251 impide importar MLflow/evals desde
   dominio, aplicación y adaptadores primarios. Ningún módulo Python productivo
   incorpora instrumentación de evaluación.
2. **Sesgos del *LLM-as-a-Judge***: El juez usa un modelo distinto del agente,
   pero comparte proveedor y familia, por lo que la separación no elimina sesgos.
   generate_rationale_first condiciona el veredicto a una explicación previa;
   no premiar longitud y exigir evidencia atiende el sesgo de verbosidad. La
   rúbrica recibe reporte y contexto realmente recuperado, sin etiquetas de
   referencia como hechos. Acuerdo alto con casi todos los casos yes puede
   ocultar un juez trivial; la matriz y kappa aportan información adicional.
3. **Orden Causal (`ADR-006` → Constitución → Spec Kit `006`)**: H006 y ADR-007
   amplían la gobernanza existente de ADR-006; ambas constituciones pasan a 3.1.0
   antes de la especificación. La revisión de ambigüedades fija alias de estrategia
   solo en evaluación, alcance exploratorio de Ingress, evidencia del contexto y
   calibración ligada a una corrida. El análisis previo verifica 19 requisitos y
   criterios, 18 tareas, 23 campos trazables y checklist 16/16, sin bloqueos.
   La recuperación posterior sobre trazas amplía el modelo a 27 campos; la
   revisión final confirma su trazabilidad completa en las tareas.
   Las pruebas detectaron sobrescrito del formulario antes de validar otra
   corrida; la validación se adelantó a toda escritura y la regresión quedó cubierta.
   La auditoría final conserva los hashes de los 29 módulos Python productivos,
   fixture baseline, ADR-006 y tres archivos de dependencias/runtime. PostgreSQL
   conserva ocho incidentes y ocho embeddings canónicos, sin consultas evaluadas.
   Los archivos nuevos o modificados no contienen credenciales ni transcripciones.

---

## 4. Evidencia de Verificación

### 4.1 Análisis Estático (`uv run ruff check src/ evals/ tests/`) y Suite *Offline* (`uv run pytest -v`)

```text
$ uv run ruff check src/ evals/ tests/
All checks passed!

$ uv run pytest -v
============================= test session starts =============================
platform win32 -- Python 3.14.7, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\jcele\OneDrive\UNAL\ISIA - 2026\starter-project_v2\starter-project\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\jcele\OneDrive\UNAL\ISIA - 2026\starter-project_v2\starter-project
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0, langsmith-0.16.2
collecting ... collected 277 items

tests/test_spec_001_triage.py::test_given_payments_outage_when_classified_then_interfaces_match PASSED [  0%]
tests/test_spec_001_triage.py::test_given_canonical_reports_when_migrated_then_baseline_is_preserved PASSED [  0%]
tests/test_spec_001_triage.py::test_given_unknown_report_when_classified_then_provisional_success PASSED [  1%]
tests/test_spec_001_triage.py::test_given_equivalent_text_when_normalized_then_same_result PASSED [  1%]
tests/test_spec_001_triage.py::test_given_overlapping_signals_when_classified_then_security_wins PASSED [  1%]
tests/test_spec_001_triage.py::test_given_pool_usage_when_threshold_checked_then_strictly_above_90[90-P2] PASSED [  2%]
tests/test_spec_001_triage.py::test_given_pool_usage_when_threshold_checked_then_strictly_above_90[91-P1] PASSED [  2%]
tests/test_spec_001_triage.py::test_given_length_boundary_when_classified_then_exact_limit_allowed[incident_id-128] PASSED [  2%]
tests/test_spec_001_triage.py::test_given_length_boundary_when_classified_then_exact_limit_allowed[raw_text-10000] PASSED [  3%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[-incident_id] PASSED [  3%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[-raw_text] PASSED [  3%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[ \t\n-incident_id] PASSED [  4%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[ \t\n-raw_text] PASSED [  4%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[None-incident_id] PASSED [  5%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[None-raw_text] PASSED [  5%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[123-incident_id] PASSED [  5%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[123-raw_text] PASSED [  6%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[True-incident_id] PASSED [  6%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[True-raw_text] PASSED [  6%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value5-incident_id] PASSED [  7%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value5-raw_text] PASSED [  7%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value6-incident_id] PASSED [  7%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value6-raw_text] PASSED [  8%]
tests/test_spec_001_triage.py::test_given_missing_field_when_submitted_then_validation_error[incident_id] PASSED [  8%]
tests/test_spec_001_triage.py::test_given_missing_field_when_submitted_then_validation_error[raw_text] PASSED [  9%]
tests/test_spec_001_triage.py::test_given_extra_field_when_submitted_then_rejected PASSED [  9%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[] PASSED [  9%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[{] PASSED [ 10%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[[]] PASSED [ 10%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error["text"] PASSED [ 10%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[123] PASSED [ 11%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[null] PASSED [ 11%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[true] PASSED [ 11%]
tests/test_spec_001_triage.py::test_given_multiline_stdin_when_classified_then_same_result PASSED [ 12%]
tests/test_spec_001_triage.py::test_given_no_infrastructure_when_repeated_then_no_persistence PASSED [ 12%]
tests/test_spec_001_triage.py::test_given_service_failure_when_invoked_then_safe_errors PASSED [ 12%]
tests/test_spec_001_triage.py::test_given_explicit_origins_when_preflight_then_only_configured_allowed PASSED [ 13%]
tests/test_spec_001_triage.py::test_given_human_output_when_classified_then_all_fields_visible PASSED [ 13%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[incident_id-None] PASSED [ 14%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[raw_text-3] PASSED [ 14%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[raw_text-     ] PASSED [ 14%]
tests/test_spec_001_triage.py::test_given_legacy_imports_when_used_then_same_domain_types_and_sla PASSED [ 15%]
tests/test_spec_001_triage.py::test_given_hexagonal_core_when_imports_inspected_then_no_external_dependencies PASSED [ 15%]
tests/test_spec_001_triage.py::test_given_nested_domain_when_audited_then_real_definitions_found PASSED [ 15%]
tests/test_spec_001_triage.py::test_given_unicode_id_when_cli_output_redirected_then_json_preserves_it PASSED [ 16%]
tests/test_spec_002_summary.py::test_given_all_states_when_summary_then_only_active_sorted PASSED [ 16%]
tests/test_spec_002_summary.py::test_given_friday_p2_when_monday_query_then_120_business_minutes PASSED [ 16%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[payments-gateway-expected0] PASSED [ 17%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[  reporting-api  -expected1] PASSED [ 17%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[unknown-expected2] PASSED [ 18%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[REPORTING-API-expected3] PASSED [ 18%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[' OR 1=1 ---expected4] PASSED [ 18%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T09:00:00] PASSED [ 19%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T09:00:00-05:00] PASSED [ 19%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T14:00:00Z] PASSED [ 19%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[component- \t---component] PASSED [ 20%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-invalid---reference-time] PASSED [ 20%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-2026-11-09---reference-time] PASSED [ 20%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-2026-11-06T16:00:00---reference-time] PASSED [ 21%]
tests/test_spec_002_summary.py::test_given_early_reference_when_component_excludes_future_records_then_valid PASSED [ 21%]
tests/test_spec_002_summary.py::test_given_no_records_when_summary_then_successful_empty_result PASSED [ 22%]
tests/test_spec_002_summary.py::test_given_human_output_when_summary_then_totals_and_identifiers PASSED [ 22%]
tests/test_spec_002_summary.py::test_given_repository_failure_when_queried_then_safe_error PASSED [ 22%]
tests/test_spec_002_summary.py::test_given_unsupported_database_when_triage_then_still_independent PASSED [ 23%]
tests/test_spec_002_summary.py::test_given_sqlite_adapter_when_listed_then_one_select_and_protocol PASSED [ 23%]
tests/test_spec_002_summary.py::test_given_summary_when_completed_then_records_are_unchanged PASSED [ 23%]
tests/test_spec_002_summary.py::test_given_no_reference_when_queried_then_clock_read_once PASSED [ 24%]
tests/test_spec_002_summary.py::test_given_naive_creation_when_utc_reference_then_colombia_calendar PASSED [ 24%]
tests/test_spec_002_summary.py::test_given_allowed_origin_when_summary_then_cors_get_is_supported PASSED [ 24%]
tests/test_spec_003_lifecycle_sla.py::test_given_empty_origin_when_created_then_persisted_with_classification PASSED [ 25%]
tests/test_spec_003_lifecycle_sla.py::test_given_open_equivalents_when_created_then_sorted_warning_without_resolved PASSED [ 25%]
tests/test_spec_003_lifecycle_sla.py::test_given_only_resolved_equivalent_when_created_then_not_duplicate PASSED [ 25%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-] PASSED [ 26%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title- \t] PASSED [ 26%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-None] PASSED [ 27%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-3] PASSED [ 27%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-] PASSED [ 27%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text- \n] PASSED [ 28%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-None] PASSED [ 28%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-False] PASSED [ 28%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[incident_id-] PASSED [ 29%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[incident_id-value9] PASSED [ 29%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-value10] PASSED [ 29%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[status-INVALID] PASSED [ 30%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[status-None] PASSED [ 30%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[created_at-invalid] PASSED [ 31%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[created_at-2026-11-06] PASSED [ 31%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values0] PASSED [ 31%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values1] PASSED [ 32%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values2] PASSED [ 32%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values3] PASSED [ 32%]
tests/test_spec_003_lifecycle_sla.py::test_given_existing_id_when_created_then_409_without_overwrite PASSED [ 33%]
tests/test_spec_003_lifecycle_sla.py::test_given_missing_identity_and_creation_when_created_then_generated_once PASSED [ 33%]
tests/test_spec_003_lifecycle_sla.py::test_given_friday_p2_when_sla_on_monday_then_120_minutes PASSED [ 33%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_when_audited_then_bounded_by_reference_and_closure[10:00:00-60] PASSED [ 34%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_when_audited_then_bounded_by_reference_and_closure[13:00:00-180] PASSED [ 34%]
tests/test_spec_003_lifecycle_sla.py::test_given_unknown_id_or_invalid_reference_when_audited_then_404_or_422 PASSED [ 35%]
tests/test_spec_003_lifecycle_sla.py::test_given_same_state_when_created_from_both_interfaces_then_equal PASSED [ 35%]
tests/test_spec_003_lifecycle_sla.py::test_given_persisted_report_when_cli_sla_then_same_as_api PASSED [ 35%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments0] PASSED [ 36%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments1] PASSED [ 36%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments2] PASSED [ 36%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments3] PASSED [ 37%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments4] PASSED [ 37%]
tests/test_spec_003_lifecycle_sla.py::test_given_independent_cli_processes_when_create_then_sla_is_persistent PASSED [ 37%]
tests/test_spec_003_lifecycle_sla.py::test_given_legacy_table_when_adapter_opens_then_additive_migration PASSED [ 38%]
tests/test_spec_003_lifecycle_sla.py::test_given_existing_identity_when_saved_directly_then_no_overwrite PASSED [ 38%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_at_future_when_audited_then_no_future_time_leak PASSED [ 38%]
tests/test_spec_003_lifecycle_sla.py::test_given_free_identity_when_audited_then_encoded_slashes_work PASSED [ 39%]
tests/test_spec_003_lifecycle_sla.py::test_given_failed_commit_when_save_returns_error_then_insert_is_rolled_back PASSED [ 39%]
tests/test_spec_003_lifecycle_sla.py::test_given_memory_source_when_registered_then_same_app_keeps_the_incident PASSED [ 40%]
tests/test_spec_004_runtime_health.py::test_given_urls_when_factory_then_correct_adapter_without_network PASSED [ 40%]
tests/test_spec_004_runtime_health.py::test_given_postgres_double_when_save_conflicts_then_preserves_identity PASSED [ 40%]
tests/test_spec_004_runtime_health.py::test_given_postgres_rows_when_read_then_preserves_original_offset PASSED [ 41%]
tests/test_spec_004_runtime_health.py::test_given_database_state_when_health_then_rest_cli_agree[True] PASSED [ 41%]
tests/test_spec_004_runtime_health.py::test_given_database_state_when_health_then_rest_cli_agree[False] PASSED [ 41%]
tests/test_spec_004_runtime_health.py::test_given_sqlite_when_health_then_real_query_detects_closed_connection PASSED [ 42%]
tests/test_spec_004_runtime_health.py::test_given_connection_exception_when_health_then_no_private_details PASSED [ 42%]
tests/test_spec_004_runtime_health.py::test_given_failed_owned_connection_when_next_health_then_recovers PASSED [ 42%]
tests/test_spec_004_runtime_health.py::test_given_invalid_database_config_when_triage_then_still_independent PASSED [ 43%]
tests/test_spec_004_runtime_health.py::test_given_raising_port_when_health_then_unavailable PASSED [ 43%]
tests/test_spec_004_runtime_health.py::test_given_compose_when_validate_then_two_services_and_persistent_storage PASSED [ 44%]
tests/test_spec_005_triage_agent.py::test_given_known_impact_when_agent_classifies_then_valid_result[None-expected0] PASSED [ 44%]
tests/test_spec_005_triage_agent.py::test_given_known_impact_when_agent_classifies_then_valid_result[answer1-expected1] PASSED [ 44%]
tests/test_spec_005_triage_agent.py::test_given_known_impact_when_agent_classifies_then_valid_result[answer2-expected2] PASSED [ 45%]
tests/test_spec_005_triage_agent.py::test_given_history_when_classified_then_retrieves_resolved_and_bounds_references PASSED [ 45%]
tests/test_spec_005_triage_agent.py::test_given_no_history_when_classified_then_model_still_runs[False] PASSED [ 45%]
tests/test_spec_005_triage_agent.py::test_given_no_history_when_classified_then_model_still_runs[True] PASSED [ 46%]
tests/test_spec_005_triage_agent.py::test_given_no_key_when_classified_then_no_model_or_storage PASSED [ 46%]
tests/test_spec_005_triage_agent.py::test_given_model_failure_when_classified_then_preserves_baseline_and_references[error0] PASSED [ 46%]
tests/test_spec_005_triage_agent.py::test_given_model_failure_when_classified_then_preserves_baseline_and_references[error1] PASSED [ 47%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[severity-P9] PASSED [ 47%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[recommended_team-Unknown] PASSED [ 48%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[component-Unknown] PASSED [ 48%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[rationale- ] PASSED [ 48%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[rationale-value4] PASSED [ 49%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[duplicate_group_key-auth-identity:wrong] PASSED [ 49%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[duplicate_group_key-payments-gateway:  ] PASSED [ 49%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[duplicate_group_key-value7] PASSED [ 50%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[unexpected-True] PASSED [ 50%]
tests/test_spec_005_triage_agent.py::test_given_invalid_input_when_service_called_then_no_agent_or_repository[incident_id- ] PASSED [ 50%]
tests/test_spec_005_triage_agent.py::test_given_invalid_input_when_service_called_then_no_agent_or_repository[raw_text-] PASSED [ 51%]
tests/test_spec_005_triage_agent.py::test_given_invalid_input_when_service_called_then_no_agent_or_repository[incident_id-value2] PASSED [ 51%]
tests/test_spec_005_triage_agent.py::test_given_invalid_input_when_service_called_then_no_agent_or_repository[raw_text-value3] PASSED [ 51%]
tests/test_spec_005_triage_agent.py::test_given_invalid_registration_fields_when_created_then_no_agent_or_storage PASSED [ 52%]
tests/test_spec_005_triage_agent.py::test_given_same_agent_when_interfaces_used_then_triage_and_creation_agree PASSED [ 52%]
tests/test_spec_005_triage_agent.py::test_given_unavailable_database_when_default_triage_called_then_no_repository PASSED [ 53%]
tests/test_spec_005_triage_agent.py::test_given_invalid_create_when_interfaces_called_then_no_storage PASSED [ 53%]
tests/test_spec_005_triage_agent.py::test_given_cli_content_and_usage_errors_when_called_then_distinct_exit_codes PASSED [ 53%]
tests/test_spec_005_triage_agent.py::test_given_key_and_sqlite_when_composed_then_agent_works_without_history PASSED [ 54%]
tests/test_spec_005_triage_agent.py::test_given_graph_failure_when_classified_then_returns_baseline PASSED [ 54%]
tests/test_spec_005_triage_agent.py::test_given_invalid_default_triage_when_interfaces_called_then_no_external_access PASSED [ 54%]
tests/test_spec_005_triage_agent.py::test_given_postgres_constructor_failure_when_triage_composed_then_failure_is_deferred PASSED [ 55%]
tests/test_spec_005_triage_agent.py::test_given_legacy_service_when_classified_then_defaults_and_baseline_preserved PASSED [ 55%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_similar_candidates_when_graph_verifies_then_distinguishes_duplicates[True] PASSED [ 55%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_similar_candidates_when_graph_verifies_then_distinguishes_duplicates[False] PASSED [ 56%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_no_candidates_when_graph_runs_then_zero_llm_calls PASSED [ 56%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_failure_when_graph_runs_then_heuristic_fallback[store] PASSED [ 57%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_failure_when_graph_runs_then_heuristic_fallback[llm] PASSED [ 57%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_failure_when_graph_runs_then_heuristic_fallback[missing_key] PASSED [ 57%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_failure_when_graph_runs_then_heuristic_fallback[foreign_id] PASSED [ 58%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_index_failure_when_registering_then_incident_is_preserved PASSED [ 58%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_optional_ports_when_service_registers_then_detection_and_indexing_are_shared PASSED [ 58%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[-5] PASSED [ 59%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[ -5] PASSED [ 59%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[pagos-0] PASSED [ 59%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[pagos--1] PASSED [ 60%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[pagos-True] PASSED [ 60%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_existing_use_cases_when_mcp_called_then_same_business_results PASSED [ 61%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[triage_incident-args0-VALIDATION_ERROR] PASSED [ 61%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[create_incident-args1-VALIDATION_ERROR] PASSED [ 61%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[get_active_incidents_summary-args2-VALIDATION_ERROR] PASSED [ 62%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[get_active_incidents_summary-args3-VALIDATION_ERROR] PASSED [ 62%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[evaluate_incident_sla-args4-INCIDENT_NOT_FOUND] PASSED [ 62%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_existing_identity_when_mcp_create_then_conflict_preserves_original PASSED [ 63%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_private_infrastructure_error_when_mcp_called_then_sanitized_without_stdout PASSED [ 63%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_mcp_server_when_discovered_then_six_tools_have_complete_contracts PASSED [ 63%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_store_when_mcp_searches_then_serializable_matches PASSED [ 64%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_no_semantic_store_when_mcp_searches_then_unavailable PASSED [ 64%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_runtime_configuration_when_factory_builds_then_optional_semantics[sqlite] PASSED [ 64%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_runtime_configuration_when_factory_builds_then_optional_semantics[postgres_no_key] PASSED [ 65%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_runtime_configuration_when_factory_builds_then_optional_semantics[postgres_key] PASSED [ 65%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_runtime_configuration_when_factory_builds_then_optional_semantics[postgres_store_failed] PASSED [ 66%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_stdio_server_when_real_client_calls_then_protocol_and_persistence_work PASSED [ 66%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[None] PASSED [ 66%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[] PASSED [ 67%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[ ] PASSED [ 67%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[sqlite:///incidentops_eval] PASSED [ 67%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[postgresql://test:secret@localhost/incidentops] PASSED [ 68%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[postgresql://test:secret@localhost/incidentops_eval?dbname=incidentops] PASSED [ 68%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[postgresql://test:secret@localhost/incidentops_eval?host=elsewhere] PASSED [ 68%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[postgresql:///incidentops_eval] PASSED [ 69%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[postgresql://test:secret@localhost/incidentops_eval#redirect] PASSED [ 69%]
tests/test_week4_dedup_evals.py::test_given_unsafe_destination_when_resolving_then_reject_without_connecting[postgresql://localhost:bad/incidentops_eval] PASSED [ 70%]
tests/test_week4_dedup_evals.py::test_given_explicit_eval_destination_when_resolving_then_accept PASSED [ 70%]
tests/test_week4_dedup_evals.py::test_given_operational_alias_when_validating_then_reject[postgresql://test:fake@127.0.0.1:5434/incidentops_eval] PASSED [ 70%]
tests/test_week4_dedup_evals.py::test_given_operational_alias_when_validating_then_reject[postgresql://other:password@localhost:5434/incidentops_eval] PASSED [ 71%]
tests/test_week4_dedup_evals.py::test_given_database_identity_when_resetting_then_truncate_only_verified_tables[incidentops_eval-True-True] PASSED [ 71%]
tests/test_week4_dedup_evals.py::test_given_database_identity_when_resetting_then_truncate_only_verified_tables[incidentops_eval-False-False] PASSED [ 71%]
tests/test_week4_dedup_evals.py::test_given_database_identity_when_resetting_then_truncate_only_verified_tables[incidentops-True-False] PASSED [ 72%]
tests/test_week4_dedup_evals.py::test_given_invalid_destination_when_resetting_then_no_connection PASSED [ 72%]
tests/test_week4_dedup_evals.py::test_given_samples_when_seeding_then_exact_canonical_corpus_is_stored_and_indexed PASSED [ 72%]
tests/test_week4_dedup_evals.py::test_given_missing_canonical_sample_when_loading_then_reject PASSED [ 73%]
tests/test_week4_dedup_evals.py::test_given_repository_only_when_seeding_then_semantic_store_is_optional PASSED [ 73%]
tests/test_week4_dedup_evals.py::test_given_missing_credentials_when_preparing_then_no_reset PASSED [ 74%]
tests/test_week4_dedup_evals.py::test_given_failed_indexing_when_preparing_then_owned_repository_closes PASSED [ 74%]
tests/test_week4_dedup_evals.py::test_given_golden_dataset_when_loading_then_balanced_and_exact_input_contract PASSED [ 74%]
tests/test_week4_dedup_evals.py::test_given_invalid_golden_dataset_when_loading_then_reject[identity] PASSED [ 75%]
tests/test_week4_dedup_evals.py::test_given_invalid_golden_dataset_when_loading_then_reject[extra_input] PASSED [ 75%]
tests/test_week4_dedup_evals.py::test_given_invalid_golden_dataset_when_loading_then_reject[unbalanced] PASSED [ 75%]
tests/test_week4_dedup_evals.py::test_given_invalid_golden_dataset_when_loading_then_reject[bad_expected] PASSED [ 76%]
tests/test_week4_dedup_evals.py::test_given_decision_when_scoring_then_boolean_and_id_set_must_match[output0-expected0-yes] PASSED [ 76%]
tests/test_week4_dedup_evals.py::test_given_decision_when_scoring_then_boolean_and_id_set_must_match[output1-expected1-yes] PASSED [ 76%]
tests/test_week4_dedup_evals.py::test_given_decision_when_scoring_then_boolean_and_id_set_must_match[output2-expected2-no] PASSED [ 77%]
tests/test_week4_dedup_evals.py::test_given_decision_when_scoring_then_boolean_and_id_set_must_match[output3-expected3-no] PASSED [ 77%]
tests/test_week4_dedup_evals.py::test_given_decision_when_scoring_then_boolean_and_id_set_must_match[output4-expected4-no] PASSED [ 77%]
tests/test_week4_dedup_evals.py::test_given_decision_when_scoring_then_boolean_and_id_set_must_match[output5-expected5-no] PASSED [ 78%]
tests/test_week4_dedup_evals.py::test_given_strategy_when_scoring_then_detect_fallback_and_unnecessary_verification[semantic_short_circuit-semantic_short_circuit-yes] PASSED [ 78%]
tests/test_week4_dedup_evals.py::test_given_strategy_when_scoring_then_detect_fallback_and_unnecessary_verification[langgraph_semantic_agent-langgraph_semantic_agent-yes] PASSED [ 79%]
tests/test_week4_dedup_evals.py::test_given_strategy_when_scoring_then_detect_fallback_and_unnecessary_verification[heuristic_fallback-langgraph_semantic_agent-no] PASSED [ 79%]
tests/test_week4_dedup_evals.py::test_given_strategy_when_scoring_then_detect_fallback_and_unnecessary_verification[semantic_short_circuit-langgraph_semantic_agent-no] PASSED [ 79%]
tests/test_week4_dedup_evals.py::test_given_strategy_when_scoring_then_detect_fallback_and_unnecessary_verification[langgraph_semantic_agent-semantic_short_circuit-no] PASSED [ 80%]
tests/test_week4_dedup_evals.py::test_given_binary_values_when_aggregating_then_missing_values_do_not_pass PASSED [ 80%]
tests/test_week4_dedup_evals.py::test_given_judge_model_when_building_then_native_provider_and_reserved_variables_only PASSED [ 80%]
tests/test_week4_dedup_evals.py::test_given_detector_when_predicting_then_four_kwargs_alias_and_no_query_writes PASSED [ 81%]
tests/test_week4_dedup_evals.py::test_given_sdk_trace_when_normalizing_then_keep_expectations_and_feedback PASSED [ 81%]
tests/test_week4_dedup_evals.py::test_given_historical_runs_when_selecting_then_latest_per_distinct_name PASSED [ 81%]
tests/test_week4_dedup_evals.py::test_given_results_when_rendering_then_means_cases_expectations_and_judge_rationale PASSED [ 82%]
tests/test_week4_dedup_evals.py::test_given_evaluation_failure_when_comparing_then_close_owned_resources PASSED [ 82%]
tests/test_week4_dedup_evals.py::test_given_run_when_loading_details_then_explicit_location_and_trace_list PASSED [ 83%]
tests/test_week4_dedup_evals.py::test_given_scorer_coverage_when_running_cli_then_incomplete_evaluation_has_error_exit[0-0] PASSED [ 83%]
tests/test_week4_dedup_evals.py::test_given_scorer_coverage_when_running_cli_then_incomplete_evaluation_has_error_exit[8-1] PASSED [ 83%]
tests/test_week4_triage_evals.py::test_given_golden_cases_when_loaded_then_exact_labels_coverage_and_exploratory_scope PASSED [ 84%]
tests/test_week4_triage_evals.py::test_given_bad_reference_when_loaded_then_reject[count] PASSED [ 84%]
tests/test_week4_triage_evals.py::test_given_bad_reference_when_loaded_then_reject[identity] PASSED [ 84%]
tests/test_week4_triage_evals.py::test_given_bad_reference_when_loaded_then_reject[severity] PASSED [ 85%]
tests/test_week4_triage_evals.py::test_given_bad_reference_when_loaded_then_reject[team] PASSED [ 85%]
tests/test_week4_triage_evals.py::test_given_bad_reference_when_loaded_then_reject[strategy] PASSED [ 85%]
tests/test_week4_triage_evals.py::test_given_bad_reference_when_loaded_then_reject[scope] PASSED [ 86%]
tests/test_week4_triage_evals.py::test_given_bad_reference_when_loaded_then_reject[extra_input] PASSED [ 86%]
tests/test_week4_triage_evals.py::test_given_bad_reference_when_loaded_then_reject[empty] PASSED [ 87%]
tests/test_week4_triage_evals.py::test_given_severity_when_scored_then_exact_match[P0-P0-yes] PASSED [ 87%]
tests/test_week4_triage_evals.py::test_given_severity_when_scored_then_exact_match[P2-P0-no] PASSED [ 87%]
tests/test_week4_triage_evals.py::test_given_severity_when_scored_then_exact_match[None-P0-no] PASSED [ 88%]
tests/test_week4_triage_evals.py::test_given_team_when_scored_then_independent_match[Security-IAM-yes] PASSED [ 88%]
tests/test_week4_triage_evals.py::test_given_team_when_scored_then_independent_match[Backend-Core-no] PASSED [ 88%]
tests/test_week4_triage_evals.py::test_given_team_when_scored_then_independent_match[None-no] PASSED [ 89%]
tests/test_week4_triage_evals.py::test_given_literals_and_strategy_when_scored_then_flag_invalid_or_degraded[P0-Backend-Core-langgraph_agent-yes] PASSED [ 89%]
tests/test_week4_triage_evals.py::test_given_literals_and_strategy_when_scored_then_flag_invalid_or_degraded[P1-Platform-SRE-langgraph_agent-yes] PASSED [ 89%]
tests/test_week4_triage_evals.py::test_given_literals_and_strategy_when_scored_then_flag_invalid_or_degraded[P4-Backend-Core-langgraph_agent-no] PASSED [ 90%]
tests/test_week4_triage_evals.py::test_given_literals_and_strategy_when_scored_then_flag_invalid_or_degraded[P0-Other-langgraph_agent-no] PASSED [ 90%]
tests/test_week4_triage_evals.py::test_given_literals_and_strategy_when_scored_then_flag_invalid_or_degraded[P0-Backend-Core-heuristic_baseline-no] PASSED [ 90%]
tests/test_week4_triage_evals.py::test_given_literals_and_strategy_when_scored_then_flag_invalid_or_degraded[P0-Backend-Core-heuristic_fallback-no] PASSED [ 91%]
tests/test_week4_triage_evals.py::test_given_judge_when_built_then_native_model_rationale_first_and_no_label_leakage PASSED [ 91%]
tests/test_week4_triage_evals.py::test_given_baseline_when_predicting_then_two_kwargs_and_evaluative_alias_only PASSED [ 92%]
tests/test_week4_triage_evals.py::test_given_search_results_when_predicting_then_context_is_real_filtered_and_case_isolated PASSED [ 92%]
tests/test_week4_triage_evals.py::test_given_feedback_when_counting_coverage_then_only_unique_valid_expected_cases[missing] PASSED [ 92%]
tests/test_week4_triage_evals.py::test_given_feedback_when_counting_coverage_then_only_unique_valid_expected_cases[duplicate] PASSED [ 93%]
tests/test_week4_triage_evals.py::test_given_feedback_when_counting_coverage_then_only_unique_valid_expected_cases[error] PASSED [ 93%]
tests/test_week4_triage_evals.py::test_given_feedback_when_counting_coverage_then_only_unique_valid_expected_cases[unknown_case] PASSED [ 93%]
tests/test_week4_triage_evals.py::test_given_human_and_judge_when_calibrated_then_hand_calculated_matrix_and_kappa PASSED [ 94%]
tests/test_week4_triage_evals.py::test_given_incomplete_or_unrelated_labels_when_calibrated_then_reject[run] PASSED [ 94%]
tests/test_week4_triage_evals.py::test_given_incomplete_or_unrelated_labels_when_calibrated_then_reject[missing] PASSED [ 94%]
tests/test_week4_triage_evals.py::test_given_incomplete_or_unrelated_labels_when_calibrated_then_reject[duplicate] PASSED [ 95%]
tests/test_week4_triage_evals.py::test_given_incomplete_or_unrelated_labels_when_calibrated_then_reject[value] PASSED [ 95%]
tests/test_week4_triage_evals.py::test_given_incomplete_or_unrelated_labels_when_calibrated_then_reject[judge] PASSED [ 96%]
tests/test_week4_triage_evals.py::test_given_all_yes_when_calibrated_then_kappa_is_not_defined PASSED [ 96%]
tests/test_week4_triage_evals.py::test_given_review_when_rendered_then_blind_to_judge_labels PASSED [ 96%]
tests/test_week4_triage_evals.py::test_given_failure_when_running_then_owned_environment_closes PASSED [ 97%]
tests/test_week4_triage_evals.py::test_given_two_classifiers_when_comparing_then_same_corpus_and_complete_offline_metrics PASSED [ 97%]
tests/test_week4_triage_evals.py::test_given_existing_human_review_when_another_run_requested_then_preserve_files PASSED [ 97%]
tests/test_week4_triage_evals.py::test_given_saved_predictions_when_judged_then_same_traces_without_reclassification PASSED [ 98%]
tests/test_week4_triage_evals.py::test_given_unsuitable_saved_run_when_judging_then_reject_before_writing[reference] PASSED [ 98%]
tests/test_week4_triage_evals.py::test_given_unsuitable_saved_run_when_judging_then_reject_before_writing[status] PASSED [ 98%]
tests/test_week4_triage_evals.py::test_given_unsuitable_saved_run_when_judging_then_reject_before_writing[missing] PASSED [ 99%]
tests/test_week4_triage_evals.py::test_given_unsuitable_saved_run_when_judging_then_reject_before_writing[judged] PASSED [ 99%]
tests/test_week4_triage_evals.py::test_given_unsuitable_saved_run_when_judging_then_reject_before_writing[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\langsmith\_internal\_beta_decorator.py:92: 17 warnings
  C:\Users\jcele\OneDrive\UNAL\ISIA - 2026\starter-project_v2\starter-project\.venv\Lib\site-packages\langsmith\_internal\_beta_decorator.py:92: DeprecationWarning: 'asyncio.iscoroutinefunction' is deprecated and slated for removal in Python 3.16; use inspect.iscoroutinefunction() instead
    if asyncio.iscoroutinefunction(func):

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
====================== 277 passed, 17 warnings in 14.85s ======================
```

### 4.2 Salidas de Consola de las Corridas en MLflow (`run_dedup_eval` y `run_triage_eval`)

Inspección de las corridas completas existentes de deduplicación; sin nuevas
llamadas al juez ni alteración de sus métricas originales:

```text
# incidentops-dedup-evals

| Corrida | dedup_rationale_groundedness/mean | duplicate_decision_exact/mean | short_circuit_strategy/mean |
| --- | --- | --- | --- |
| dedup_heuristic_baseline | 0.250 | 0.750 | 0.000 |
| dedup_langgraph_agent | 0.875 | 1.000 | 0.750 |
```

Triaje: salida real del runner sin juez, verificada mediante inspector y trazas
persistidas en MLflow. La omisión del juez es explícita:

```text
$ uv run --env-file .env python -m evals.run_triage_eval --skip-judge
# incidentops-triage-evals

| Corrida | domain_contract_and_strategy/mean | severity_exact_match/mean | team_exact_match/mean |
| --- | --- | --- | --- |
| triage_langgraph_agent | 0.600 | 0.800 | 1.000 |
| triage_rules_baseline | 0.000 | 0.700 | 0.900 |
```

Prueba de contrato de recuperación en el experimento separado
`incidentops-eval-validation`, corrida `b49edd5d23e44c999be28610fbffaa47`:
la API pública añadió un evaluador determinista a la misma traza sin cambiar
inputs/outputs y con cero llamadas de IA. No es una valoración del juez ni
completa las métricas de calidad pendientes. La traza verificada es
`tr-046e4bfb93a9fd9a64d1ec7ea6b66174`.

Procedimiento para añadir el juez sin reclasificar ni cambiar los IDs de revisión.
Estas dos corridas ya tienen esa etapa completa (sección 4.4); el comando rechaza
añadir valoraciones duplicadas:

```powershell
uv run --env-file .env python -m evals.run_triage_eval --judge-existing 5d73a3fc4cf5421d8ebad233944bc1ee
uv run --env-file .env python -m evals.run_triage_eval --judge-existing 43da41d75f2242d89680879147dbf230
```

### 4.3 Reverificación de coherencia e integridad — 2026-12-12

H005 referencia la evolución de autenticación, límites HTTP y cuarentena de
feature008. La documentación distingue el Quality Gate remoto aprobado de
feature007 y la ejecución remota pendiente de feature008. Las fechas históricas
de reinicio del proveedor no se presentan como disponibilidad actual.

```text
uv run pytest -v --cov=src/domain --cov=src/application --cov-fail-under=80
373 passed, 65 warnings in 16.50s
TOTAL core: 330 statements, 1 miss, 102 branches, 1 partial, 99.54%
uv run ruff check src/ evals/ tests/   -> All checks passed!
uv run ruff check --select S src/     -> All checks passed!
docker compose --profile eval config -q -> exit 0
Juez gemini-3.8-flash: 1 petición, 0 reintentos, 504 DEADLINE_EXCEEDED, 18.867s
```

Ambas corridas conservan diez casos, estado FINISHED y cero feedbacks del juez.
Los hashes de inputs/outputs son:

- Baseline `5d73a3fc4cf5421d8ebad233944bc1ee`:
  `1f59a4e42a73cd1e3585ea13936daa30a87ecce290a500ba80611e0d4aa39396`.
- Agente `43da41d75f2242d89680879147dbf230`:
  `eddb7f1e13ee88a6c46012fe9bbff918543c5fd208cd6b7ed6338bc2411a642d`.

El formulario humano conserva su SHA-256 registrado en la sección 2. Núcleo,
fixture y ADRs aceptados anteriores permanecen intactos. Los adaptadores del
agente y sus guardrails coinciden con las huellas de la corrida de seguridad
verificada. PostgreSQL de evaluación mantiene ocho incidentes y ocho embeddings.
El diagnóstico nativo no escribió evaluaciones ni generó una nueva corrida de
clasificación; T015/T016 permanecían pendientes en esta etapa, anterior al cierre
de la sección 4.4. Evidencia local:
`.test-artifacts/evals/alignment-review/`.

### 4.4 Cierre del juez alternativo y calibración — 2026-12-12

`gemini-3.5-flash-lite` respondió mediante `InstructionsJudge` de MLflow con la
rúbrica vigente y timeout de 60 segundos. La comprobación válida sobre TRIAGE-08
tardó 1.513 segundos y no escribió feedback en la corrida. La comprobación inicial
no produjo evidencia serializada válida por un error del helper local; ambas
comprobaciones quedan separadas de las veinte valoraciones definitivas.

`judge_existing_run` añadió después el juez una sola vez a cada una de las dos
corridas originales. Se verificaron veinte assessments persistidos, exactamente
uno por traza, con fuente `gemini:/gemini-3.5-flash-lite`. Ambas etapas están
FINISHED, con `judge_stage=complete`, cobertura10/10, cero errores y media0.900.
No se mezclan las pruebas previas de otros modelos ni se usan respaldos como juez.

```text
judge_existing_run("43da41d75f2242d89680879147dbf230")
  triage_rationale_quality/mean=0.900; coverage=1.000; error_count=0
judge_existing_run("5d73a3fc4cf5421d8ebad233944bc1ee")
  triage_rationale_quality/mean=0.900; coverage=1.000; error_count=0
uv run --env-file .env python -m evals.calibrate_triage --run-id 43da41d75f2242d89680879147dbf230 --labels .test-artifacts/evals/triage-calibration/human_labels.json --output .test-artifacts/evals/alternative-judge/calibration
  matrix={TP:8,TN:0,FP:1,FN:1}; agreement=0.8; kappa=-0.11111111111111056
uv run pytest tests/test_week4_triage_evals.py -v
  45 passed, 17 warnings in 14.69s
```

Trazas de ejemplo, comprobadas después de persistir los veredictos:

- Baseline: `tr-4acde747b83fc05427dc39354c5e4f01`.
- Agente: `tr-d5119fc7141d5449a1aa48fa420b5367`.

Se conservan las dos huellas de predicciones de la sección 4.3 y el SHA-256 del
formulario humano. La rúbrica sigue siendo
`5d6bb23312722b4f06ec7012b035dd5b65ba546afa1bc30cc10da58feb1d3a14`.
El dataset conserva casos y expectativas; se restauró LF para recuperar la huella
original `9d6b820c03c623342425fc58b32a6640b037cf0962d9e0923e8d53ccb0d3ad95`,
afectada únicamente por conversión CRLF de Windows. `.gitattributes` fija ese
formato, sin debilitar la validación de identidad ni regenerar fixtures.

Configuración local y de ejemplo: `GEMINI_JUDGE_MODEL=gemini-3.5-flash-lite`;
clasificador, políticas y SLA permanecen intactos. El modelo compartido entre
clasificación y juez y la referencia humana asistida limitan independencia.
Kappa negativo con acuerdo esperado82% indica que esta muestra no acredita buena
calibración. Se documentan TRIAGE-04/08 sin cambiar la rúbrica para mejorar cifras.
T015/T016 completadas. La base dedicada mantiene ocho incidentes y ocho embeddings;
las credenciales no aparecen en las veinte trazas verificadas.

Evidencia reproducible local: `.test-artifacts/evals/alternative-judge/`, con
resultados de cada alternativa, calibración, consola y comprobación de integridad.
La suite global más reciente conserva 373 pruebas aprobadas y cobertura99.54%;
esta etapa reejecutó las45 pruebas de evaluación relevantes, sin cambiar `src/`.

### 4.5 Verificación remota del repositorio — 2026-12-12

El [Quality Gate 49062532193](https://github.com/jcelemin7/incidentops-semana1/actions/runs/49062532193)
aprobó el commit 652464b del PR #2: instalación locked, Ruff, Ruff S, 373 pruebas y
Compose correctos. Cobertura 99.59% en Python 3.12, frente a 99.54% local en
Python 3.14; difiere el cómputo de sentencias de models.py, sin cambios de reglas.
Las menciones a CI pendiente en la sección 4.3 son el estado histórico anterior.
La integración continua no invoca modelos externos y no sustituye la evaluación
real y calibración de la sección 4.4.
