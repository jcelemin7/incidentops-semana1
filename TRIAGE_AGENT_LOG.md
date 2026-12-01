# Bitácora de Agentes, RAG Semántico y MCP — Semana 3 (`TRIAGE_AGENT_LOG.md`)

**Estudiante(s)**: Jorge Celemin
**Fecha**: 2026-12-01
**Modelo Gemini Utilizado (`GEMINI_MODEL` / `GEMINI_EMBEDDING_MODEL`)**: gemini-3.5-flash-lite / gemini-embedding-001

---

## 1. Comparación Empírica: Reglas Deterministas vs. Agente LangGraph de Triaje (Casos 1–6 vía MCP)

| Caso | Descripción Resumida | Clasificación Esperada | Salida `triage_rules.py` (Heurística) | Salida `LangGraphTriageAgent` (vía MCP) | `strategy` y `similar_incident_ids` |
| --- | --- | --- | --- | --- | --- |
| 1 | 502 gateway de pagos | P0 / payments-gateway / Backend-Core | P0 / payments-gateway / Backend-Core | P0 / payments-gateway / Backend-Core | `langgraph_agent`; INC-AGENT-283FD3-1, INC-3201, INC-AGENT-283FD3-2 |
| 2 | Checkout caído sin 502 | P0 / payments-gateway / Backend-Core | P2 / reporting-api / Backend-Core | P0 / payments-gateway / Backend-Core | `langgraph_agent`; INC-AGENT-283FD3-2, INC-3202, INC-AGENT-283FD3-1 |
| 3 | Cuenta personal bloqueada hoy | P2 / auth-identity / Security-IAM | P2 / reporting-api / Backend-Core | P2 / auth-identity / Security-IAM | `langgraph_agent`; INC-3203, INC-AGENT-283FD3-2, INC-H005-CODEX-2 |
| 4 | Exposición entre empresas | P0 / Security-IAM | P0 / reporting-api / Security-IAM | P0 / reporting-api / Security-IAM | `langgraph_agent`; INC-3203, INC-AGENT-283FD3-2, INC-H005-CODEX-2 |
| 5 | Cobros con historial | Referencias de los casos 1/2 | P2 / reporting-api / Backend-Core | P0 / payments-gateway / Backend-Core | `langgraph_agent`; INC-AGENT-283FD3-2, INC-H005-CODEX-2, INC-3202 |
| 6 | Sin clave: respaldo | Resultado del baseline; heuristic_fallback | P2 / reporting-api / Backend-Core | P2 / reporting-api / Backend-Core | `heuristic_fallback`; [] |

La tabla corresponde a herramientas MCP invocadas desde conversaciones nuevas
de Codex CLI. El caso 5 muestra su confirmación posterior; la primera respuesta
de respaldo también se conserva en la sección 3.2. En creación, la estrategia se
llama `triage_strategy`; en triaje directo, `strategy`.

La paráfrasis del caso 2 mejora de P2 provisional a P0/payments-gateway. El caso 3
ya era P2 con las reglas actuales; mejora su componente y equipo. El caso 4 ya era
P0/Security-IAM y conserva esa clasificación. No se atribuyen al baseline errores
de otras versiones.

En el caso 5, el modelo infiere P0 con contexto de cobros; el texto por sí solo no
explicita alcance global y esa interpretación requiere confirmar impacto. La
recuperación también incluyó candidatos poco pertinentes, como Redis en consultas
de otros componentes. Una referencia no demuestra causa ni clasificación correcta.

Las claves generadas varían entre reportes equivalentes. En esta ejecución, el
detector semántico advirtió equivalencia entre los casos de pagos pese a esas
claves distintas. El respaldo léxico conserva su limitación de coincidencia exacta.

---

## 2. Arquitectura Agéntica, Recuperación Semántica y MCP

1. **MCP como Adaptador Primario Hexagonal**: Las herramientas traducen entradas
   y resultados e invocan `IncidentService`. El clasificador se inyecta mediante
   `TriageClassifierPort`; el dominio no importa MCP, LangGraph ni proveedores.
   Stdout se reserva a mensajes del protocolo; los diagnósticos van a stderr.
2. **RAG sobre Historial de Incidentes vs. Búsqueda Pura**: El nodo
   `retrieve_similar_incidents` aporta hasta tres referencias abiertas o resueltas
   con umbral 0.45 antes de razonar. El modelo recibe componente y fragmento, sin
   inventar metadatos que el puerto no devuelve. El detector de duplicados mantiene
   Retrieve + Verify sobre hasta cinco abiertos y umbral 0.50: ausencia de
   candidatos evita su LLM; en triaje, ausencia de historial permite razonar igual.
3. **Resiliencia y Fallback Determinista**: `RuleBasedTriageClassifier` conserva
   reglas y limitaciones previas. Falta de clave, error/timeout o salida inválida
   producen `heuristic_fallback`. El caso 6 utilizó un proceso sin clave y una BD
   inaccesible; respondió sin consultar historial. Los tiempos HTTP están acotados
   por solicitud, sin garantizar una latencia total exacta. La IA puede variar.
4. **Orden Causal (ADR-005 → Constitución → Spec Kit)**: H005 y ADR-005 preceden
   a la Constitución 3.0.0 y a especificación, plan, tareas y análisis. Los
   contratos distinguen exit CLI 1 para contenido y 2 para sintaxis/fuente,
   estrategias de triaje/creación y referencias frente a duplicados. El análisis
   previo cubrió 14 requisitos, 6 criterios de éxito y 19 tareas, con restricciones
   vinculadas al modelo de datos y sin bloqueos constitucionales identificados.

---

## 3. Evidencia de Verificación

### 3.1 Análisis Estático (`uv run ruff check src/`) y Suite de Pruebas (`uv run pytest -v`)

La suite utiliza dobles y aísla credenciales, sin llamadas externas. Las 17
advertencias son una deprecación de LangSmith con Python 3.14; no son fallos.
El archivo original `tests/fixtures/triage_baseline.json` permanece intacto.

```text
$ uv run ruff check src/
All checks passed!

$ uv run pytest -v
============================= test session starts =============================
platform win32 -- Python 3.14.7, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\jcele\OneDrive\UNAL\ISIA - 2026\starter-project_v2\starter-project\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\jcele\OneDrive\UNAL\ISIA - 2026\starter-project_v2\starter-project
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0, langsmith-0.16.2
collecting ... collected 184 items

tests/test_spec_001_triage.py::test_given_payments_outage_when_classified_then_interfaces_match PASSED [  0%]
tests/test_spec_001_triage.py::test_given_canonical_reports_when_migrated_then_baseline_is_preserved PASSED [  1%]
tests/test_spec_001_triage.py::test_given_unknown_report_when_classified_then_provisional_success PASSED [  1%]
tests/test_spec_001_triage.py::test_given_equivalent_text_when_normalized_then_same_result PASSED [  2%]
tests/test_spec_001_triage.py::test_given_overlapping_signals_when_classified_then_security_wins PASSED [  2%]
tests/test_spec_001_triage.py::test_given_pool_usage_when_threshold_checked_then_strictly_above_90[90-P2] PASSED [  3%]
tests/test_spec_001_triage.py::test_given_pool_usage_when_threshold_checked_then_strictly_above_90[91-P1] PASSED [  3%]
tests/test_spec_001_triage.py::test_given_length_boundary_when_classified_then_exact_limit_allowed[incident_id-128] PASSED [  4%]
tests/test_spec_001_triage.py::test_given_length_boundary_when_classified_then_exact_limit_allowed[raw_text-10000] PASSED [  4%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[-incident_id] PASSED [  5%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[-raw_text] PASSED [  5%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[ \t\n-incident_id] PASSED [  6%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[ \t\n-raw_text] PASSED [  7%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[None-incident_id] PASSED [  7%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[None-raw_text] PASSED [  8%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[123-incident_id] PASSED [  8%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[123-raw_text] PASSED [  9%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[True-incident_id] PASSED [  9%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[True-raw_text] PASSED [ 10%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value5-incident_id] PASSED [ 10%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value5-raw_text] PASSED [ 11%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value6-incident_id] PASSED [ 11%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value6-raw_text] PASSED [ 12%]
tests/test_spec_001_triage.py::test_given_missing_field_when_submitted_then_validation_error[incident_id] PASSED [ 13%]
tests/test_spec_001_triage.py::test_given_missing_field_when_submitted_then_validation_error[raw_text] PASSED [ 13%]
tests/test_spec_001_triage.py::test_given_extra_field_when_submitted_then_rejected PASSED [ 14%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[] PASSED [ 14%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[{] PASSED [ 15%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[[]] PASSED [ 15%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error["text"] PASSED [ 16%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[123] PASSED [ 16%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[null] PASSED [ 17%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[true] PASSED [ 17%]
tests/test_spec_001_triage.py::test_given_multiline_stdin_when_classified_then_same_result PASSED [ 18%]
tests/test_spec_001_triage.py::test_given_no_infrastructure_when_repeated_then_no_persistence PASSED [ 19%]
tests/test_spec_001_triage.py::test_given_service_failure_when_invoked_then_safe_errors PASSED [ 19%]
tests/test_spec_001_triage.py::test_given_explicit_origins_when_preflight_then_only_configured_allowed PASSED [ 20%]
tests/test_spec_001_triage.py::test_given_human_output_when_classified_then_all_fields_visible PASSED [ 20%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[incident_id-None] PASSED [ 21%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[raw_text-3] PASSED [ 21%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[raw_text-     ] PASSED [ 22%]
tests/test_spec_001_triage.py::test_given_legacy_imports_when_used_then_same_domain_types_and_sla PASSED [ 22%]
tests/test_spec_001_triage.py::test_given_hexagonal_core_when_imports_inspected_then_no_external_dependencies PASSED [ 23%]
tests/test_spec_001_triage.py::test_given_nested_domain_when_audited_then_real_definitions_found PASSED [ 23%]
tests/test_spec_001_triage.py::test_given_unicode_id_when_cli_output_redirected_then_json_preserves_it PASSED [ 24%]
tests/test_spec_002_summary.py::test_given_all_states_when_summary_then_only_active_sorted PASSED [ 25%]
tests/test_spec_002_summary.py::test_given_friday_p2_when_monday_query_then_120_business_minutes PASSED [ 25%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[payments-gateway-expected0] PASSED [ 26%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[  reporting-api  -expected1] PASSED [ 26%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[unknown-expected2] PASSED [ 27%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[REPORTING-API-expected3] PASSED [ 27%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[' OR 1=1 ---expected4] PASSED [ 28%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T09:00:00] PASSED [ 28%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T09:00:00-05:00] PASSED [ 29%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T14:00:00Z] PASSED [ 29%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[component- \t---component] PASSED [ 30%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-invalid---reference-time] PASSED [ 30%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-2026-11-09---reference-time] PASSED [ 31%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-2026-11-06T16:00:00---reference-time] PASSED [ 32%]
tests/test_spec_002_summary.py::test_given_early_reference_when_component_excludes_future_records_then_valid PASSED [ 32%]
tests/test_spec_002_summary.py::test_given_no_records_when_summary_then_successful_empty_result PASSED [ 33%]
tests/test_spec_002_summary.py::test_given_human_output_when_summary_then_totals_and_identifiers PASSED [ 33%]
tests/test_spec_002_summary.py::test_given_repository_failure_when_queried_then_safe_error PASSED [ 34%]
tests/test_spec_002_summary.py::test_given_unsupported_database_when_triage_then_still_independent PASSED [ 34%]
tests/test_spec_002_summary.py::test_given_sqlite_adapter_when_listed_then_one_select_and_protocol PASSED [ 35%]
tests/test_spec_002_summary.py::test_given_summary_when_completed_then_records_are_unchanged PASSED [ 35%]
tests/test_spec_002_summary.py::test_given_no_reference_when_queried_then_clock_read_once PASSED [ 36%]
tests/test_spec_002_summary.py::test_given_naive_creation_when_utc_reference_then_colombia_calendar PASSED [ 36%]
tests/test_spec_002_summary.py::test_given_allowed_origin_when_summary_then_cors_get_is_supported PASSED [ 37%]
tests/test_spec_003_lifecycle_sla.py::test_given_empty_origin_when_created_then_persisted_with_classification PASSED [ 38%]
tests/test_spec_003_lifecycle_sla.py::test_given_open_equivalents_when_created_then_sorted_warning_without_resolved PASSED [ 38%]
tests/test_spec_003_lifecycle_sla.py::test_given_only_resolved_equivalent_when_created_then_not_duplicate PASSED [ 39%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-] PASSED [ 39%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title- \t] PASSED [ 40%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-None] PASSED [ 40%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-3] PASSED [ 41%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-] PASSED [ 41%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text- \n] PASSED [ 42%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-None] PASSED [ 42%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-False] PASSED [ 43%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[incident_id-] PASSED [ 44%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[incident_id-value9] PASSED [ 44%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-value10] PASSED [ 45%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[status-INVALID] PASSED [ 45%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[status-None] PASSED [ 46%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[created_at-invalid] PASSED [ 46%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[created_at-2026-11-06] PASSED [ 47%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values0] PASSED [ 47%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values1] PASSED [ 48%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values2] PASSED [ 48%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values3] PASSED [ 49%]
tests/test_spec_003_lifecycle_sla.py::test_given_existing_id_when_created_then_409_without_overwrite PASSED [ 50%]
tests/test_spec_003_lifecycle_sla.py::test_given_missing_identity_and_creation_when_created_then_generated_once PASSED [ 50%]
tests/test_spec_003_lifecycle_sla.py::test_given_friday_p2_when_sla_on_monday_then_120_minutes PASSED [ 51%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_when_audited_then_bounded_by_reference_and_closure[10:00:00-60] PASSED [ 51%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_when_audited_then_bounded_by_reference_and_closure[13:00:00-180] PASSED [ 52%]
tests/test_spec_003_lifecycle_sla.py::test_given_unknown_id_or_invalid_reference_when_audited_then_404_or_422 PASSED [ 52%]
tests/test_spec_003_lifecycle_sla.py::test_given_same_state_when_created_from_both_interfaces_then_equal PASSED [ 53%]
tests/test_spec_003_lifecycle_sla.py::test_given_persisted_report_when_cli_sla_then_same_as_api PASSED [ 53%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments0] PASSED [ 54%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments1] PASSED [ 54%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments2] PASSED [ 55%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments3] PASSED [ 55%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments4] PASSED [ 56%]
tests/test_spec_003_lifecycle_sla.py::test_given_independent_cli_processes_when_create_then_sla_is_persistent PASSED [ 57%]
tests/test_spec_003_lifecycle_sla.py::test_given_legacy_table_when_adapter_opens_then_additive_migration PASSED [ 57%]
tests/test_spec_003_lifecycle_sla.py::test_given_existing_identity_when_saved_directly_then_no_overwrite PASSED [ 58%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_at_future_when_audited_then_no_future_time_leak PASSED [ 58%]
tests/test_spec_003_lifecycle_sla.py::test_given_free_identity_when_audited_then_encoded_slashes_work PASSED [ 59%]
tests/test_spec_003_lifecycle_sla.py::test_given_failed_commit_when_save_returns_error_then_insert_is_rolled_back PASSED [ 59%]
tests/test_spec_003_lifecycle_sla.py::test_given_memory_source_when_registered_then_same_app_keeps_the_incident PASSED [ 60%]
tests/test_spec_004_runtime_health.py::test_given_urls_when_factory_then_correct_adapter_without_network PASSED [ 60%]
tests/test_spec_004_runtime_health.py::test_given_postgres_double_when_save_conflicts_then_preserves_identity PASSED [ 61%]
tests/test_spec_004_runtime_health.py::test_given_postgres_rows_when_read_then_preserves_original_offset PASSED [ 61%]
tests/test_spec_004_runtime_health.py::test_given_database_state_when_health_then_rest_cli_agree[True] PASSED [ 62%]
tests/test_spec_004_runtime_health.py::test_given_database_state_when_health_then_rest_cli_agree[False] PASSED [ 63%]
tests/test_spec_004_runtime_health.py::test_given_sqlite_when_health_then_real_query_detects_closed_connection PASSED [ 63%]
tests/test_spec_004_runtime_health.py::test_given_connection_exception_when_health_then_no_private_details PASSED [ 64%]
tests/test_spec_004_runtime_health.py::test_given_failed_owned_connection_when_next_health_then_recovers PASSED [ 64%]
tests/test_spec_004_runtime_health.py::test_given_invalid_database_config_when_triage_then_still_independent PASSED [ 65%]
tests/test_spec_004_runtime_health.py::test_given_raising_port_when_health_then_unavailable PASSED [ 65%]
tests/test_spec_004_runtime_health.py::test_given_compose_when_validate_then_two_services_and_persistent_storage PASSED [ 66%]
tests/test_spec_005_triage_agent.py::test_given_known_impact_when_agent_classifies_then_valid_result[None-expected0] PASSED [ 66%]
tests/test_spec_005_triage_agent.py::test_given_known_impact_when_agent_classifies_then_valid_result[answer1-expected1] PASSED [ 67%]
tests/test_spec_005_triage_agent.py::test_given_known_impact_when_agent_classifies_then_valid_result[answer2-expected2] PASSED [ 67%]
tests/test_spec_005_triage_agent.py::test_given_history_when_classified_then_retrieves_resolved_and_bounds_references PASSED [ 68%]
tests/test_spec_005_triage_agent.py::test_given_no_history_when_classified_then_model_still_runs[False] PASSED [ 69%]
tests/test_spec_005_triage_agent.py::test_given_no_history_when_classified_then_model_still_runs[True] PASSED [ 69%]
tests/test_spec_005_triage_agent.py::test_given_no_key_when_classified_then_no_model_or_storage PASSED [ 70%]
tests/test_spec_005_triage_agent.py::test_given_model_failure_when_classified_then_preserves_baseline_and_references[error0] PASSED [ 70%]
tests/test_spec_005_triage_agent.py::test_given_model_failure_when_classified_then_preserves_baseline_and_references[error1] PASSED [ 71%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[severity-P9] PASSED [ 71%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[recommended_team-Unknown] PASSED [ 72%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[component-Unknown] PASSED [ 72%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[rationale- ] PASSED [ 73%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[rationale-value4] PASSED [ 73%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[duplicate_group_key-auth-identity:wrong] PASSED [ 74%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[duplicate_group_key-payments-gateway:  ] PASSED [ 75%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[duplicate_group_key-value7] PASSED [ 75%]
tests/test_spec_005_triage_agent.py::test_given_invalid_model_output_when_classified_then_falls_back[unexpected-True] PASSED [ 76%]
tests/test_spec_005_triage_agent.py::test_given_invalid_input_when_service_called_then_no_agent_or_repository[incident_id- ] PASSED [ 76%]
tests/test_spec_005_triage_agent.py::test_given_invalid_input_when_service_called_then_no_agent_or_repository[raw_text-] PASSED [ 77%]
tests/test_spec_005_triage_agent.py::test_given_invalid_input_when_service_called_then_no_agent_or_repository[incident_id-value2] PASSED [ 77%]
tests/test_spec_005_triage_agent.py::test_given_invalid_input_when_service_called_then_no_agent_or_repository[raw_text-value3] PASSED [ 78%]
tests/test_spec_005_triage_agent.py::test_given_invalid_registration_fields_when_created_then_no_agent_or_storage PASSED [ 78%]
tests/test_spec_005_triage_agent.py::test_given_same_agent_when_interfaces_used_then_triage_and_creation_agree PASSED [ 79%]
tests/test_spec_005_triage_agent.py::test_given_unavailable_database_when_default_triage_called_then_no_repository PASSED [ 79%]
tests/test_spec_005_triage_agent.py::test_given_invalid_create_when_interfaces_called_then_no_storage PASSED [ 80%]
tests/test_spec_005_triage_agent.py::test_given_cli_content_and_usage_errors_when_called_then_distinct_exit_codes PASSED [ 80%]
tests/test_spec_005_triage_agent.py::test_given_key_and_sqlite_when_composed_then_agent_works_without_history PASSED [ 81%]
tests/test_spec_005_triage_agent.py::test_given_graph_failure_when_classified_then_returns_baseline PASSED [ 82%]
tests/test_spec_005_triage_agent.py::test_given_invalid_default_triage_when_interfaces_called_then_no_external_access PASSED [ 82%]
tests/test_spec_005_triage_agent.py::test_given_postgres_constructor_failure_when_triage_composed_then_failure_is_deferred PASSED [ 83%]
tests/test_spec_005_triage_agent.py::test_given_legacy_service_when_classified_then_defaults_and_baseline_preserved PASSED [ 83%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_similar_candidates_when_graph_verifies_then_distinguishes_duplicates[True] PASSED [ 84%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_similar_candidates_when_graph_verifies_then_distinguishes_duplicates[False] PASSED [ 84%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_no_candidates_when_graph_runs_then_zero_llm_calls PASSED [ 85%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_failure_when_graph_runs_then_heuristic_fallback[store] PASSED [ 85%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_failure_when_graph_runs_then_heuristic_fallback[llm] PASSED [ 86%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_failure_when_graph_runs_then_heuristic_fallback[missing_key] PASSED [ 86%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_failure_when_graph_runs_then_heuristic_fallback[foreign_id] PASSED [ 87%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_index_failure_when_registering_then_incident_is_preserved PASSED [ 88%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_optional_ports_when_service_registers_then_detection_and_indexing_are_shared PASSED [ 88%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[-5] PASSED [ 89%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[ -5] PASSED [ 89%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[pagos-0] PASSED [ 90%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[pagos--1] PASSED [ 90%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_search_when_service_called_then_validation[pagos-True] PASSED [ 91%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_existing_use_cases_when_mcp_called_then_same_business_results PASSED [ 91%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[triage_incident-args0-VALIDATION_ERROR] PASSED [ 92%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[create_incident-args1-VALIDATION_ERROR] PASSED [ 92%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[get_active_incidents_summary-args2-VALIDATION_ERROR] PASSED [ 93%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[get_active_incidents_summary-args3-VALIDATION_ERROR] PASSED [ 94%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_invalid_or_missing_input_when_mcp_called_then_safe_tool_error[evaluate_incident_sla-args4-INCIDENT_NOT_FOUND] PASSED [ 94%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_existing_identity_when_mcp_create_then_conflict_preserves_original PASSED [ 95%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_private_infrastructure_error_when_mcp_called_then_sanitized_without_stdout PASSED [ 95%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_mcp_server_when_discovered_then_six_tools_have_complete_contracts PASSED [ 96%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_semantic_store_when_mcp_searches_then_serializable_matches PASSED [ 96%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_no_semantic_store_when_mcp_searches_then_unavailable PASSED [ 97%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_runtime_configuration_when_factory_builds_then_optional_semantics[sqlite] PASSED [ 97%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_runtime_configuration_when_factory_builds_then_optional_semantics[postgres_no_key] PASSED [ 98%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_runtime_configuration_when_factory_builds_then_optional_semantics[postgres_key] PASSED [ 98%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_runtime_configuration_when_factory_builds_then_optional_semantics[postgres_store_failed] PASSED [ 99%]
tests/test_week3_mcp_and_dedup_agent.py::test_given_stdio_server_when_real_client_calls_then_protocol_and_persistence_work PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\langsmith\_internal\_beta_decorator.py:92: 17 warnings
  C:\Users\jcele\OneDrive\UNAL\ISIA - 2026\starter-project_v2\starter-project\.venv\Lib\site-packages\langsmith\_internal\_beta_decorator.py:92: DeprecationWarning: 'asyncio.iscoroutinefunction' is deprecated and slated for removal in Python 3.16; use inspect.iscoroutinefunction() instead
    if asyncio.iscoroutinefunction(func):

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
====================== 184 passed, 17 warnings in 11.21s ======================
```

### 3.2 Conexión MCP y Respuestas en Conversación Independiente de Codex

Verificación completada desde una sesión nueva de Codex CLI, con un proceso MCP
actualizado y filesystem de solo lectura. Se ejecutaron salud, dos registros y
cuatro consultas de triaje; el caso 6 utilizó otro servidor MCP sin clave y con
DATABASE_URL inaccesible. Ninguna sesión modificó archivos del repositorio.

En la primera ejecución, el caso 5 devolvió `heuristic_fallback` y conservó las
referencias recuperadas. Una confirmación en otra sesión nueva devolvió
`langgraph_agent` e incluyó INC-H005-CODEX-2. La causa técnica del primer respaldo
no está expuesta por el contrato y no se atribuye a un error específico.

El límite de tres se aplica a `similar_incident_ids`; `duplicate_of` conserva
el contrato separado del detector y puede contener más de tres equivalentes.
Los siguientes datos corresponden a respuestas MCP registradas durante la verificación:

```json
{
  "session_id": "01a232b9-2268-77f2-8f20-8b972f1d7df7",
  "health": {
    "status": "ok",
    "database": "connected"
  },
  "cases": [
    {
      "case": 1,
      "server": "incidentops",
      "tool": "create_incident",
      "output": {
        "incident_id": "INC-H005-CODEX-1",
        "title": "Control de triaje 1",
        "component": "payments-gateway",
        "severity": "P0",
        "status": "OPEN",
        "created_at": "2026-12-01T12:49:00.481804-05:00",
        "resolved_at": null,
        "rationale": "La interrupcion sistemica de pagos y cobros afecta globalmente al checkout segun la evidencia tecnica, justificando P0 y asignacion a Backend-Core.",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": "payments-gateway:http_502_bad_gateway",
        "is_duplicate": true,
        "duplicate_of": [
          "INC-3201",
          "INC-3202",
          "INC-AGENT-283FD3-1",
          "INC-AGENT-283FD3-2"
        ],
        "triage_strategy": "langgraph_agent",
        "similar_incident_ids": [
          "INC-AGENT-283FD3-1",
          "INC-3201",
          "INC-AGENT-283FD3-2"
        ]
      }
    },
    {
      "case": 2,
      "server": "incidentops",
      "tool": "create_incident",
      "output": {
        "incident_id": "INC-H005-CODEX-2",
        "title": "Control de triaje 2",
        "component": "payments-gateway",
        "severity": "P0",
        "status": "OPEN",
        "created_at": "2026-12-01T12:49:07.884156-05:00",
        "resolved_at": null,
        "rationale": "El reporte describe una interrupción sistémica en los pagos y cobros afectando el checkout y toda la facturación, lo cual clasifica como P0 y se asigna al componente payments-gateway y equipo Backend-Core.",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": "payments-gateway:interrupcion de pagos y facturacion en checkout",
        "is_duplicate": true,
        "duplicate_of": [
          "INC-3202",
          "INC-AGENT-283FD3-2"
        ],
        "triage_strategy": "langgraph_agent",
        "similar_incident_ids": [
          "INC-AGENT-283FD3-2",
          "INC-3202",
          "INC-AGENT-283FD3-1"
        ]
      }
    },
    {
      "case": 3,
      "server": "incidentops",
      "tool": "triage_incident",
      "output": {
        "incident_id": "INC-H005-CODEX-3",
        "severity": "P2",
        "component": "auth-identity",
        "rationale": "El incidente reporta un bloqueo de una cuenta personal individual tras intentos fallidos, lo cual corresponde a un impacto individual según las reglas. Se asigna a auth-identity y Security-IAM de acuerdo con la directriz para cuentas personales bloqueadas, ignorando la urgencia expresada.",
        "recommended_team": "Security-IAM",
        "duplicate_group_key": "auth-identity:usuario-personal-bloqueado",
        "strategy": "langgraph_agent",
        "similar_incident_ids": [
          "INC-3203",
          "INC-AGENT-283FD3-2",
          "INC-H005-CODEX-2"
        ]
      }
    },
    {
      "case": 4,
      "server": "incidentops",
      "tool": "triage_incident",
      "output": {
        "incident_id": "INC-H005-CODEX-4",
        "severity": "P0",
        "component": "reporting-api",
        "rationale": "La exposición de datos financieros entre diferentes empresas al manipular el tenant_id constituye una brecha de seguridad crítica con exposición de datos entre organizaciones, la cual tiene precedencia P0 y debe ser manejada por Security-IAM.",
        "recommended_team": "Security-IAM",
        "duplicate_group_key": "reporting-api:exposicion_datos_entre_empresas",
        "strategy": "langgraph_agent",
        "similar_incident_ids": [
          "INC-3203",
          "INC-AGENT-283FD3-2",
          "INC-H005-CODEX-2"
        ]
      }
    },
    {
      "case": 5,
      "server": "incidentops",
      "tool": "triage_incident",
      "output": {
        "incident_id": "INC-H005-CODEX-5",
        "severity": "P2",
        "component": "reporting-api",
        "rationale": "Evidencia insuficiente para clasificación definitiva; validar manualmente (P2 provisional).",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": "reporting-api:needs-review-39ebe60693",
        "strategy": "heuristic_fallback",
        "similar_incident_ids": [
          "INC-AGENT-283FD3-2",
          "INC-H005-CODEX-2",
          "INC-3202"
        ]
      }
    },
    {
      "case": 6,
      "server": "incidentops_fallback",
      "tool": "triage_incident",
      "output": {
        "incident_id": "INC-H005-CODEX-6",
        "severity": "P2",
        "component": "reporting-api",
        "rationale": "Evidencia insuficiente para clasificación definitiva; validar manualmente (P2 provisional).",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": "reporting-api:needs-review-34eedc139a",
        "strategy": "heuristic_fallback",
        "similar_incident_ids": []
      }
    }
  ],
  "case_5_confirmation": {
    "session_id": "01a232bb-8788-7bd1-8ea5-b2a1e8172879",
    "server": "incidentops",
    "tool": "triage_incident",
    "output": {
      "incident_id": "INC-H005-CODEX-5",
      "severity": "P0",
      "component": "payments-gateway",
      "rationale": "La caída global de cobros y del checkout se clasifica como interrupción sistémica de pagos, asignándose P0 y al equipo Backend-Core según las reglas de negocio.",
      "recommended_team": "Backend-Core",
      "duplicate_group_key": "payments-gateway:caida_global_checkout_pagos",
      "strategy": "langgraph_agent",
      "similar_incident_ids": [
        "INC-AGENT-283FD3-2",
        "INC-H005-CODEX-2",
        "INC-3202"
      ]
    }
  },
  "checks_passed": true
}
```

### 3.3 Integración Real mediante Cliente MCP Stdio

Se descubrieron seis herramientas y salud `ok/connected`. Se registraron solo
los casos 1 y 2; los casos 3–6 fueron triaje sin persistencia. El caso 6 utilizó
otro proceso sin credenciales. Las respuestas completas fueron:

```json
[
  {
    "case": 1,
    "tool": "create_incident",
    "output": {
      "incident_id": "INC-AGENT-283FD3-1",
      "title": "Control de triaje 1",
      "component": "payments-gateway",
      "severity": "P0",
      "status": "OPEN",
      "created_at": "2026-12-01T08:00:00-05:00",
      "resolved_at": null,
      "rationale": "La caída global de cobros y transacciones mediante el gateway de pagos constituye una interrupción sistémica de pagos, clasificándose como P0 según las reglas, independientemente de la urgencia expresada.",
      "recommended_team": "Backend-Core",
      "duplicate_group_key": "payments-gateway:interrupcion_global_pagos",
      "is_duplicate": false,
      "duplicate_of": [],
      "triage_strategy": "langgraph_agent",
      "similar_incident_ids": [
        "INC-3201",
        "INC-3202",
        "INC-3203"
      ]
    }
  },
  {
    "case": 2,
    "tool": "create_incident",
    "output": {
      "incident_id": "INC-AGENT-283FD3-2",
      "title": "Control de triaje 2",
      "component": "payments-gateway",
      "severity": "P0",
      "status": "OPEN",
      "created_at": "2026-12-01T08:00:00-05:00",
      "resolved_at": null,
      "rationale": "La interrupcion sistemica de pagos y cobros en el checkout clasifica como P0 segun las directrices de impacto. El componente afectado es payments-gateway y el equipo responsable es Backend-Core. El historial proporciona contexto pero la severidad se determina por la evidencia actual de caida global de facturacion.",
      "recommended_team": "Backend-Core",
      "duplicate_group_key": "payments-gateway:interrupcion-checkout-facturacion",
      "is_duplicate": true,
      "duplicate_of": [
        "INC-3201",
        "INC-AGENT-283FD3-1"
      ],
      "triage_strategy": "langgraph_agent",
      "similar_incident_ids": [
        "INC-3202",
        "INC-AGENT-283FD3-1",
        "INC-3201"
      ]
    }
  },
  {
    "case": 3,
    "tool": "triage_incident",
    "output": {
      "incident_id": "INC-AGENT-283FD3-3",
      "severity": "P2",
      "component": "auth-identity",
      "rationale": "El reporte describe el bloqueo de una cuenta personal individual tras intentos fallidos de acceso. Según las reglas, una cuenta personal bloqueada se clasifica como P2 por tratarse de un impacto individual, y se asigna al componente auth-identity y al equipo Security-IAM, independientemente de menciones de urgencia temporal.",
      "recommended_team": "Security-IAM",
      "duplicate_group_key": "auth-identity:cuenta_personal_bloqueada",
      "strategy": "langgraph_agent",
      "similar_incident_ids": [
        "INC-3203",
        "INC-AGENT-283FD3-2",
        "INC-3202"
      ]
    }
  },
  {
    "case": 4,
    "tool": "triage_incident",
    "output": {
      "incident_id": "INC-AGENT-283FD3-4",
      "severity": "P0",
      "component": "reporting-api",
      "rationale": "La exposición de datos financieros entre diferentes empresas al manipular el parámetro tenant_id constituye una brecha crítica de seguridad y privacidad, cumpliendo con la regla de exposición de datos entre empresas que requiere severidad P0 y asignación al equipo Security-IAM.",
      "recommended_team": "Security-IAM",
      "duplicate_group_key": "reporting-api:exposicion_datos_entre_empresas",
      "strategy": "langgraph_agent",
      "similar_incident_ids": []
    }
  },
  {
    "case": 5,
    "tool": "triage_incident",
    "output": {
      "incident_id": "INC-AGENT-283FD3-5",
      "severity": "P0",
      "component": "payments-gateway",
      "rationale": "La caída global de cobros y el fallo en el checkout representan una interrupción sistémica de pagos, clasificando como P0 y asignándose al componente payments-gateway y equipo Backend-Core.",
      "recommended_team": "Backend-Core",
      "duplicate_group_key": "payments-gateway:fallo en cobro en carrito y checkout",
      "strategy": "langgraph_agent",
      "similar_incident_ids": [
        "INC-AGENT-283FD3-2",
        "INC-3202",
        "INC-3201"
      ]
    }
  },
  {
    "case": 6,
    "tool": "triage_incident",
    "output": {
      "incident_id": "INC-AGENT-283FD3-6",
      "severity": "P2",
      "component": "reporting-api",
      "rationale": "Evidencia insuficiente para clasificación definitiva; validar manualmente (P2 provisional).",
      "recommended_team": "Backend-Core",
      "duplicate_group_key": "reporting-api:needs-review-34eedc139a",
      "strategy": "heuristic_fallback",
      "similar_incident_ids": []
    }
  }
]
```

### 3.4 REST y CLI en Contenedores

La API se reconstruyó conservando la base y el volumen. Los servicios API y BD
quedaron saludables. REST y CLI clasificaron una paráfrasis de caída global como
P0/payments-gateway/Backend-Core con `langgraph_agent` y referencias históricas.
Son llamadas distintas: las justificaciones y claves pueden variar.

```json
{
  "REST": {
    "health": {
      "status": "ok",
      "database": "connected"
    },
    "triage": {
      "incident_id": "INC-REST-AGENT-CHECK",
      "severity": "P0",
      "component": "payments-gateway",
      "rationale": "La caida global de cobros y facturacion afecta la interrupcion sistemica de pagos, clasificandose como P0 y asignandose a payments-gateway y Backend-Core.",
      "recommended_team": "Backend-Core",
      "duplicate_group_key": "payments-gateway:caida_global_cobros",
      "strategy": "langgraph_agent",
      "similar_incident_ids": [
        "INC-AGENT-283FD3-2",
        "INC-3202",
        "INC-AGENT-283FD3-1"
      ]
    }
  },
  "CLI": {
    "incident_id": "INC-CLI-AGENT-CHECK",
    "severity": "P0",
    "component": "payments-gateway",
    "rationale": "La interrupción sistémica de pagos y facturación constituye un impacto P0 según las reglas, asignado al componente de pagos y equipo de backend core.",
    "recommended_team": "Backend-Core",
    "duplicate_group_key": "payments-gateway:interrupcion de pagos y facturacion",
    "strategy": "langgraph_agent",
    "similar_incident_ids": [
      "INC-AGENT-283FD3-2",
      "INC-3202",
      "INC-AGENT-283FD3-1"
    ]
  }
}
```
