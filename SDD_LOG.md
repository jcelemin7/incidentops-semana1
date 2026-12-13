# Bitácora de Desarrollo Guiado por Especificaciones — Semana 2 (`SDD_LOG.md`)

**Estudiante(s)**: Jorge Celemin

**Fecha**: 2026-11-24

**Modelos Utilizados en Codex (Plan/Razonamiento vs. Build/Implementación)**: Familia GPT-6; variante exacta no registrada. Codex se empleó durante ambas fases, sin comparación controlada de velocidad o costo entre modelos.

---

## 1. Elicitación con `/speckit.clarify` y Auditoría con `/speckit.analyze`

### 1.1 Feature `003-incident-lifecycle-sla`

- **Ambigüedades y casos borde detectados con `/speckit.clarify`**:

1. **Identidad repetida:** rechazar con HTTP 409 y CLI 1 sin sobrescribir. La comprobación previa facilita el error, pero INSERT y la clave primaria también deben impedir sobrescritura ante concurrencia.
2. **Creación directamente en RESOLVED:** permitida únicamente con cierre igual o posterior a creación. Se rechaza cierre en estados abiertos para evitar registros contradictorios.
3. **Auditoría anterior al cierre:** medir hasta min(reference_time, resolved_at). Consultar el pasado no reconstruye transiciones ni reactiva escalamiento en un registro actualmente resuelto.
4. **Fechas sin zona:** se aplica la decisión previa de Colombia UTC−05:00; fechas con offset conservan su instante. Esto evita comparar tiempos incompatibles y define el calendario laboral.

- **Hallazgos o validaciones de `/speckit.analyze` antes de implementar**: El análisis previo cruzó requisitos, escenarios, modelo y tareas: cobertura de registro, duplicados, migración, identidad y SLA sin bloqueos constitucionales. Se comprobó que el rechazo de identidad repetida, el cierre obligatorio para RESOLVED y el límite de auditoría estuvieran reflejados en los artefactos antes de implementar.

La verificación posterior fue independiente del análisis documental: las pruebas iniciales detectaron funcionalidades ausentes. Más adelante, pruebas dirigidas detectaron escrituras pendientes tras fallo de commit y pérdida de memoria entre peticiones; se corrigieron rollback y propiedad de la conexión. H003 terminó con 42 pruebas nuevas y 111 acumuladas.

### 1.2 Feature `004-postgres-container-runtime`

- **Ambigüedades y RNF aclarados antes de diseñar PostgreSQL/Compose**: El diseño conserva las restricciones de conectividad, compatibilidad local, identidad, fechas y operación descritas a continuación.

- **Salud real:** SELECT 1, dos estados públicos y códigos REST/CLI precisos. Un proceso vivo no basta; una excepción privada no debe aparecer en la respuesta.
- **Modo local:** DATABASE_URL ausente significa SQLite en memoria. PostgreSQL no puede convertirse en requisito de la suite local ni del triaje sin persistencia.
- **Identidad y fechas:** se mantiene INSERT estricto, sin upsert destructivo, y texto ISO 8601 con offset. Cambiar el motor no autoriza cambiar reglas de H003.
- **Operación:** dos servicios separados, volumen persistente, aplicación condicionada a salud de la base y publicación solo en loopback. Credenciales fuera de Git.
- **Límites y recuperación:** conexión y consulta PostgreSQL con espera finita de tres segundos cada una. Se descarta una conexión propia fallida para reconectar posteriormente; nunca se repiten escrituras automáticamente.
- **Evidencia:** configuración Compose válida y dobles aprobados no certifican SQL PostgreSQL ni persistencia real. Docker estaba inactivo al especificar; después de su activación se ejecutó la integración y su evidencia se añadió a la sección 4.

El análisis previo verificó FR-001–FR-007, NFR-001–NFR-004 y SC-001–SC-004 contra plan y tareas, sin conflictos bloqueantes. La checklist documental estaba completa antes de implementar. Las primeras ocho pruebas fallaron; tras salud, siete pasaron y quedaron pendientes selección, adaptador y Compose. El cierre local aprobó 122 pruebas acumuladas.

---

## 2. Comparación Crítica: SDD Manual (Iteración 1) vs. GitHub Spec Kit (Iteración 2 y Retos)

| Dimensión Comparada | SDD Manual (Iteración 1: `001`) | GitHub Spec Kit (Iteración 2 y Retos: `002`–`004`) |
| :--- | :--- | :--- |
| **Separación *QUÉ* vs. *CÓMO* vs. *TAREAS*** | Especificación y plan redactados manualmente; las tareas quedaron dentro de `specs/plan.md`. | `spec.md` contiene comportamiento; `plan.md`, diseño; `tasks.md`, unidades ordenadas con rutas y referencias a restricciones del modelo. |
| **Gestión de ambigüedades (`/speckit.clarify`)** | Las decisiones se incorporan manualmente al documento, sin una etapa formal de aclaración. | clarify consolida reglas junto al requisito; H003 define identidad, resolución y auditoría sin transcribir diálogos. |
| **Consistencia contra la Constitución (`/speckit.analyze`)** | Revisión directa de documentos y código, sin una matriz homogénea por feature. | Gates del plan y análisis cruzado permiten detectar cambios de motor incompatibles antes de implementar; ADR-004 precedió a Constitución 2.0.0 y H004. |
| **Riesgo de verbosidad / exceso de Markdown** | Menos archivos, con riesgo de mezclar diseño y trabajo pendiente. | Más artefactos y riesgo de repetición; se mantuvieron breves y con responsabilidades distintas. La cantidad de Markdown no es evidencia de calidad. |

- **Análisis basado en MartinFowler.com (Birgitta Böckeler)**:

1. **¿En cuál de los niveles Spec-first, Spec-anchored o Spec-as-source se ubica IncidentOps y por qué?** Según la distinción de [Böckeler](https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html), spec-first antepone especificación al código, spec-anchored la conserva para evolución y mantenimiento, y spec-as-source hace de ella la fuente editada por humanos. IncidentOps sigue un enfoque **spec-anchored**: conserva contratos anteriores, actualiza aclaraciones y comprueba regresiones al evolucionar. Esta clasificación describe el proceso realizado; mantener archivos por sí solo no garantiza que sigan vigentes. El código y las pruebas todavía requieren revisión y correcciones directas.

2. **¿Qué técnicas se aplicaron para evitar aprobar especificaciones verbosas a ciegas?** `docs/ROADMAP.md` conserva resultados de producto; los ADR registran una decisión estructural; la Constitución contiene normas transversales y `spec.md` expresa comportamiento. clarify se centró en decisiones observables; plan fijó fronteras y restricciones; tasks referencia el modelo sin copiar implementación. Los contratos agrupan detalles de interfaz. Las pruebas usan 120 minutos esperados de viernes a lunes, fechas fijas y baseline heredado: detectan divergencias que una checklist aprobada no demuestra. La falta inicial de Docker quedó registrada y luego se añadió integración real, separando documentación de ejecución.

---

## 3. *Commands* vs. *Agent Skills*, Arquitectura Hexagonal, ADRs y Uso de *Reasoning*

- **Diferencia entre *Commands* (`/speckit.*`) y *Agent Skills* (`hexagonal-architecture`, `bdd-acceptance`, `adr-writer`)**: specify, clarify, plan, tasks, analyze e implement ordenan etapas y artefactos de una feature. Las tres skills de proyecto aportan criterios reutilizables sobre fronteras, aceptación y decisiones. En este repositorio ambos tipos de flujo se integran en Codex mediante archivos `SKILL.md` de `.agents/skills/`; se distinguen por su propósito. Codex presenta nombre y descripción y carga las instrucciones completas cuando activa una skill, según su [documentación oficial](https://learn.chatgpt.com/docs/build-skills). Descripciones con alcance y exclusiones facilitan elegirlas; las reglas específicas evitan cargar documentación indiscriminada, conforme a [Agent Skills](https://agentskills.io/skill-creation/best-practices).

  El orden **ADR → Constitución → Hito** evita diseñar contra normas incompatibles. ADR-003 definió las fronteras antes de consolidarlas en `docs/constitution.md`. ADR-004 sustituyó parcialmente la exclusividad SQLite, y ambas constituciones, incluida `.specify/memory/constitution.md`, pasaron a 2.0.0 antes de especificar H004. ADR-001 no existía: se formalizó el antecedente SQLite con fecha de registro actual, sin inventar una aprobación histórica. Aceptar arquitectura no equivale a probar su implementación.

- **Valor de la Arquitectura Hexagonal**: `IncidentService` coordina triaje, altas, resumen y SLA para FastAPI y Typer. `IncidentRepositoryPort` expresa operaciones con entidades del dominio; SQLite y PostgreSQL contienen SQL, transacciones y mapeo de fechas. H004 amplió infraestructura y salud sin modificar reglas del dominio. Un futuro MCP podrá reutilizar los mismos casos de uso sin copiar lógica. Ruff vuelve verificables algunas fronteras de imports; no demuestra corrección transaccional ni reemplaza integración de cada motor.

- **Uso intencional de *Reasoning / Extended Thinking* en Codex**: `/speckit.clarify` y `/speckit.plan` requirieron mayor atención a consecuencias: rechazar identidad frente a actualizar, distinguir estado actual de auditoría histórica y preservar offset al cambiar de motor. `/speckit.analyze` aportó la revisión de consistencia previa. `/speckit.implement` convirtió esas decisiones en cambios pequeños y pruebas fallidas antes del comportamiento. No se registró una configuración de razonamiento extendido ni un cambio a un modelo rápido; por ello no se afirma una mejora medida de eficiencia entre modelos. Las tareas mecánicas con contratos definidos son candidatas para esa comparación futura, manteniendo el mismo caso y midiendo tiempo, costo, correcciones y resultados de pytest.

---

## 4. Evidencia de Verificación Determinista

Ejecución local: Python 3.14.7, uv 0.12.9, Docker Compose v5.5.1. Los comandos usaron `--cache-dir .uv-cache --locked` para el entorno Windows. Las rutas absolutas del workspace se redujeron a relativas en la transcripción; se conservan las líneas y resultados. La advertencia existente de Starlette/httpx se mantiene visible.

- **Análisis estático de fronteras hexagonales (`uv run ruff check src/`)**:

```text
All checks passed!
```

- **Salida completa de `uv run pytest -v`**:

```text
============================= test session starts =============================
platform win32 -- Python 3.14.7, pytest-9.2.0, pluggy-1.7.0 -- .venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: .
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0
collecting ... collected 122 items

tests/test_spec_001_triage.py::test_given_payments_outage_when_classified_then_interfaces_match PASSED [  0%]
tests/test_spec_001_triage.py::test_given_canonical_reports_when_migrated_then_baseline_is_preserved PASSED [  1%]
tests/test_spec_001_triage.py::test_given_unknown_report_when_classified_then_provisional_success PASSED [  2%]
tests/test_spec_001_triage.py::test_given_equivalent_text_when_normalized_then_same_result PASSED [  3%]
tests/test_spec_001_triage.py::test_given_overlapping_signals_when_classified_then_security_wins PASSED [  4%]
tests/test_spec_001_triage.py::test_given_pool_usage_when_threshold_checked_then_strictly_above_90[90-P2] PASSED [  4%]
tests/test_spec_001_triage.py::test_given_pool_usage_when_threshold_checked_then_strictly_above_90[91-P1] PASSED [  5%]
tests/test_spec_001_triage.py::test_given_length_boundary_when_classified_then_exact_limit_allowed[incident_id-128] PASSED [  6%]
tests/test_spec_001_triage.py::test_given_length_boundary_when_classified_then_exact_limit_allowed[raw_text-10000] PASSED [  7%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[-incident_id] PASSED [  8%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[-raw_text] PASSED [  9%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[ \t\n-incident_id] PASSED [  9%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[ \t\n-raw_text] PASSED [ 10%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[None-incident_id] PASSED [ 11%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[None-raw_text] PASSED [ 12%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[123-incident_id] PASSED [ 13%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[123-raw_text] PASSED [ 13%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[True-incident_id] PASSED [ 14%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[True-raw_text] PASSED [ 15%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value5-incident_id] PASSED [ 16%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value5-raw_text] PASSED [ 17%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value6-incident_id] PASSED [ 18%]
tests/test_spec_001_triage.py::test_given_invalid_field_when_submitted_then_validation_error[value6-raw_text] PASSED [ 18%]
tests/test_spec_001_triage.py::test_given_missing_field_when_submitted_then_validation_error[incident_id] PASSED [ 19%]
tests/test_spec_001_triage.py::test_given_missing_field_when_submitted_then_validation_error[raw_text] PASSED [ 20%]
tests/test_spec_001_triage.py::test_given_extra_field_when_submitted_then_rejected PASSED [ 21%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[] PASSED [ 22%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[{] PASSED [ 22%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[[]] PASSED [ 23%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error["text"] PASSED [ 24%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[123] PASSED [ 25%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[null] PASSED [ 26%]
tests/test_spec_001_triage.py::test_given_invalid_http_body_when_submitted_then_stable_error[true] PASSED [ 27%]
tests/test_spec_001_triage.py::test_given_multiline_stdin_when_classified_then_same_result PASSED [ 27%]
tests/test_spec_001_triage.py::test_given_no_infrastructure_when_repeated_then_no_persistence PASSED [ 28%]
tests/test_spec_001_triage.py::test_given_service_failure_when_invoked_then_safe_errors PASSED [ 29%]
tests/test_spec_001_triage.py::test_given_explicit_origins_when_preflight_then_only_configured_allowed PASSED [ 30%]
tests/test_spec_001_triage.py::test_given_human_output_when_classified_then_all_fields_visible PASSED [ 31%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[incident_id-None] PASSED [ 31%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[raw_text-3] PASSED [ 32%]
tests/test_spec_001_triage.py::test_given_direct_service_call_when_invalid_then_application_error[raw_text-     ] PASSED [ 33%]
tests/test_spec_001_triage.py::test_given_legacy_imports_when_used_then_same_domain_types_and_sla PASSED [ 34%]
tests/test_spec_001_triage.py::test_given_hexagonal_core_when_imports_inspected_then_no_external_dependencies PASSED [ 35%]
tests/test_spec_001_triage.py::test_given_nested_domain_when_audited_then_real_definitions_found PASSED [ 36%]
tests/test_spec_001_triage.py::test_given_unicode_id_when_cli_output_redirected_then_json_preserves_it PASSED [ 36%]
tests/test_spec_002_summary.py::test_given_all_states_when_summary_then_only_active_sorted PASSED [ 37%]
tests/test_spec_002_summary.py::test_given_friday_p2_when_monday_query_then_120_business_minutes PASSED [ 38%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[payments-gateway-expected0] PASSED [ 39%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[  reporting-api  -expected1] PASSED [ 40%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[unknown-expected2] PASSED [ 40%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[REPORTING-API-expected3] PASSED [ 41%]
tests/test_spec_002_summary.py::test_given_component_when_filtered_then_exact_matches[' OR 1=1 ---expected4] PASSED [ 42%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T09:00:00] PASSED [ 43%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T09:00:00-05:00] PASSED [ 44%]
tests/test_spec_002_summary.py::test_given_equivalent_reference_when_queried_then_same_instant[2026-11-09T14:00:00Z] PASSED [ 45%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[component- \t---component] PASSED [ 45%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-invalid---reference-time] PASSED [ 46%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-2026-11-09---reference-time] PASSED [ 47%]
tests/test_spec_002_summary.py::test_given_invalid_query_when_requested_then_no_partial_result[reference_time-2026-11-06T16:00:00---reference-time] PASSED [ 48%]
tests/test_spec_002_summary.py::test_given_early_reference_when_component_excludes_future_records_then_valid PASSED [ 49%]
tests/test_spec_002_summary.py::test_given_no_records_when_summary_then_successful_empty_result PASSED [ 50%]
tests/test_spec_002_summary.py::test_given_human_output_when_summary_then_totals_and_identifiers PASSED [ 50%]
tests/test_spec_002_summary.py::test_given_repository_failure_when_queried_then_safe_error PASSED [ 51%]
tests/test_spec_002_summary.py::test_given_unsupported_database_when_triage_then_still_independent PASSED [ 52%]
tests/test_spec_002_summary.py::test_given_sqlite_adapter_when_listed_then_one_select_and_protocol PASSED [ 53%]
tests/test_spec_002_summary.py::test_given_summary_when_completed_then_records_are_unchanged PASSED [ 54%]
tests/test_spec_002_summary.py::test_given_no_reference_when_queried_then_clock_read_once PASSED [ 54%]
tests/test_spec_002_summary.py::test_given_naive_creation_when_utc_reference_then_colombia_calendar PASSED [ 55%]
tests/test_spec_002_summary.py::test_given_allowed_origin_when_summary_then_cors_get_is_supported PASSED [ 56%]
tests/test_spec_003_lifecycle_sla.py::test_given_empty_origin_when_created_then_persisted_with_classification PASSED [ 57%]
tests/test_spec_003_lifecycle_sla.py::test_given_open_equivalents_when_created_then_sorted_warning_without_resolved PASSED [ 58%]
tests/test_spec_003_lifecycle_sla.py::test_given_only_resolved_equivalent_when_created_then_not_duplicate PASSED [ 59%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-] PASSED [ 59%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title- \t] PASSED [ 60%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-None] PASSED [ 61%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[title-3] PASSED [ 62%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-] PASSED [ 63%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text- \n] PASSED [ 63%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-None] PASSED [ 64%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-False] PASSED [ 65%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[incident_id-] PASSED [ 66%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[incident_id-value9] PASSED [ 67%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[raw_text-value10] PASSED [ 68%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[status-INVALID] PASSED [ 68%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[status-None] PASSED [ 69%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[created_at-invalid] PASSED [ 70%]
tests/test_spec_003_lifecycle_sla.py::test_given_invalid_registration_when_requested_then_no_write[created_at-2026-11-06] PASSED [ 71%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values0] PASSED [ 72%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values1] PASSED [ 72%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values2] PASSED [ 73%]
tests/test_spec_003_lifecycle_sla.py::test_given_inconsistent_resolution_when_created_then_rejected[values3] PASSED [ 74%]
tests/test_spec_003_lifecycle_sla.py::test_given_existing_id_when_created_then_409_without_overwrite PASSED [ 75%]
tests/test_spec_003_lifecycle_sla.py::test_given_missing_identity_and_creation_when_created_then_generated_once PASSED [ 76%]
tests/test_spec_003_lifecycle_sla.py::test_given_friday_p2_when_sla_on_monday_then_120_minutes PASSED [ 77%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_when_audited_then_bounded_by_reference_and_closure[10:00:00-60] PASSED [ 77%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_when_audited_then_bounded_by_reference_and_closure[13:00:00-180] PASSED [ 78%]
tests/test_spec_003_lifecycle_sla.py::test_given_unknown_id_or_invalid_reference_when_audited_then_404_or_422 PASSED [ 79%]
tests/test_spec_003_lifecycle_sla.py::test_given_same_state_when_created_from_both_interfaces_then_equal PASSED [ 80%]
tests/test_spec_003_lifecycle_sla.py::test_given_persisted_report_when_cli_sla_then_same_as_api PASSED [ 81%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments0] PASSED [ 81%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments1] PASSED [ 82%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments2] PASSED [ 83%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments3] PASSED [ 84%]
tests/test_spec_003_lifecycle_sla.py::test_given_application_error_when_cli_invoked_then_exit_one[arguments4] PASSED [ 85%]
tests/test_spec_003_lifecycle_sla.py::test_given_independent_cli_processes_when_create_then_sla_is_persistent PASSED [ 86%]
tests/test_spec_003_lifecycle_sla.py::test_given_legacy_table_when_adapter_opens_then_additive_migration PASSED [ 86%]
tests/test_spec_003_lifecycle_sla.py::test_given_existing_identity_when_saved_directly_then_no_overwrite PASSED [ 87%]
tests/test_spec_003_lifecycle_sla.py::test_given_resolved_at_future_when_audited_then_no_future_time_leak PASSED [ 88%]
tests/test_spec_003_lifecycle_sla.py::test_given_free_identity_when_audited_then_encoded_slashes_work PASSED [ 89%]
tests/test_spec_003_lifecycle_sla.py::test_given_failed_commit_when_save_returns_error_then_insert_is_rolled_back PASSED [ 90%]
tests/test_spec_003_lifecycle_sla.py::test_given_memory_source_when_registered_then_same_app_keeps_the_incident PASSED [ 90%]
tests/test_spec_004_runtime_health.py::test_given_urls_when_factory_then_correct_adapter_without_network PASSED [ 91%]
tests/test_spec_004_runtime_health.py::test_given_postgres_double_when_save_conflicts_then_preserves_identity PASSED [ 92%]
tests/test_spec_004_runtime_health.py::test_given_postgres_rows_when_read_then_preserves_original_offset PASSED [ 93%]
tests/test_spec_004_runtime_health.py::test_given_database_state_when_health_then_rest_cli_agree[True] PASSED [ 94%]
tests/test_spec_004_runtime_health.py::test_given_database_state_when_health_then_rest_cli_agree[False] PASSED [ 95%]
tests/test_spec_004_runtime_health.py::test_given_sqlite_when_health_then_real_query_detects_closed_connection PASSED [ 95%]
tests/test_spec_004_runtime_health.py::test_given_connection_exception_when_health_then_no_private_details PASSED [ 96%]
tests/test_spec_004_runtime_health.py::test_given_failed_owned_connection_when_next_health_then_recovers PASSED [ 97%]
tests/test_spec_004_runtime_health.py::test_given_invalid_database_config_when_triage_then_still_independent PASSED [ 98%]
tests/test_spec_004_runtime_health.py::test_given_raising_port_when_health_then_unavailable PASSED [ 99%]
tests/test_spec_004_runtime_health.py::test_given_compose_when_validate_then_two_services_and_persistent_storage PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  .venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 122 passed, 1 warning in 7.09s ========================
```

- **Evidencia de CLI Typer y containerización (`docker compose config` / `docker compose up --build`)**:

### CLI con SQLite aislado y datos sintéticos

`uv run incidentops health` (salida 0):

```text
{"status": "ok", "database": "connected"}
```

`uv run incidentops create --incident-id INC-EVIDENCE --title "Consulta lenta" --text "El reporte tarda varios segundos" --created-at "2026-11-06T17:00:00"` (salida 0):

```text
{"incident_id": "INC-EVIDENCE", "title": "Consulta lenta", "component": "reporting-api", "severity": "P2", "status": "OPEN", "created_at": "2026-11-06T17:00:00-05:00", "resolved_at": null, "rationale": "Degradaci\u00f3n de rendimiento sin evidencia de ca\u00edda: P2.", "recommended_team": "Backend-Core", "duplicate_group_key": "reporting-api:slow-response", "is_duplicate": false, "duplicate_of": []}
```

`uv run incidentops sla --incident-id INC-EVIDENCE --reference-time "2026-11-09T09:00:00"` (salida 0):

```text
{"incident_id": "INC-EVIDENCE", "severity": "P2", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}
```


### Compose: configuración validada sin daemon

`docker compose --env-file .env.example config` (salida 0). Se usó la clave ficticia `example-not-a-secret`, sin leer secretos reales.

```text
name: incidentops
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    depends_on:
      db:
        condition: service_healthy
        required: true
    environment:
      DATABASE_URL: postgresql://incidentops:example-not-a-secret@db:5432/incidentops
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',
          timeout=8).read()
      timeout: 10s
      interval: 10s
      retries: 5
      start_period: 10s
    networks:
      default: null
    ports:
      - mode: ingress
        host_ip: 127.0.0.1
        target: 8000
        published: "8000"
        protocol: tcp
  db:
    environment:
      POSTGRES_DB: incidentops
      POSTGRES_PASSWORD: example-not-a-secret
      POSTGRES_USER: incidentops
    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}
      timeout: 3s
      interval: 5s
      retries: 10
      start_period: 10s
    image: postgres:16-alpine
    networks:
      default: null
    volumes:
      - type: volume
        source: incidentops-data
        target: /var/lib/postgresql/data
        volume: {}
networks:
  default:
    name: incidentops_default
volumes:
  incidentops-data:
    name: incidentops_incidentops-data
```

### Comprobación inicial sin motor Docker

`docker version --format '{{.Server.Version}}'` (salida 1):

```text

failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running: open //./pipe/dockerDesktopLinuxEngine: El sistema no puede encontrar el archivo especificado.
```

En esa primera comprobación no se ejecutaron build, arranque, SQL real PostgreSQL ni persistencia tras reinicio; T012 quedó pendiente. Los 122 PASSED acreditan aceptación local. Tras activar Docker se ejecutó la integración siguiente, que cierra T012 con evidencia independiente. La guía reproducible permanece en `specs/004-postgres-container-runtime/quickstart.md`.

### Integración real PostgreSQL y contenedores — 2026-11-24

Entorno de integración: Docker 29.8.1, PostgreSQL 16.13 y Python 3.12.16. Las credenciales se configuran en `.env`, fuera del control de versiones. Los servicios pertenecen al proyecto Compose IncidentOps.

`docker compose up -d --build --wait --wait-timeout 120` finalizó con salida 0. Extracto de su salida real:

```text
#13 0.314 Using CPython 3.12.16 interpreter at: /usr/local/bin/python3
#13 0.317 Resolved 44 packages in 0.78ms
 Image incidentops-api Built
 Container incidentops-db-1 Healthy
 Container incidentops-api-1 Healthy
```

La comprobación posterior ejecutó operaciones reales REST y CLI contra la misma base: alta, aviso de equivalencia, conflicto 409/CLI 1 sin sobrescritura, rechazo de INSERT repetido directamente en el adaptador y SLA de 120 minutos. El resumen excluyó resueltos y conservó el título original. Durante una interrupción controlada de db, salud respondió 503/CLI 1 y triaje continuó con 200. Se recuperó la conexión al iniciar db; reiniciar y luego recrear ambos contenedores conservó los incidentes mediante el volumen persistente. T012 queda completada sin cambios adicionales de código.

Transcripción de la comprobación integrada:

```text
Integration against real PostgreSQL in the IncidentOps Compose project
$ docker compose ps --format table {{.Service}}	{{.State}}	{{.Health}}
SERVICE   STATE     <no value>
api       running   healthy
db        running   healthy
exit=0
{"method": "GET", "path": "/health", "http": 200, "body": {"status": "ok", "database": "connected"}}
$ docker compose exec -T api uv run --no-sync incidentops health
{"status": "ok", "database": "connected"}
exit=0
{"method": "POST", "path": "/api/v1/incidents", "http": 201, "body": {"incident_id": "INC-RUNTIME-90BA2491", "severity": "P2", "component": "reporting-api", "rationale": "Degradaci\u00f3n de rendimiento sin evidencia de ca\u00edda: P2.", "recommended_team": "Backend-Core", "duplicate_group_key": "reporting-api:slow-response", "title": "Runtime persistence", "status": "OPEN", "created_at": "2026-11-06T17:00:00-05:00", "resolved_at": null, "is_duplicate": false, "duplicate_of": []}}
$ docker compose exec -T api uv run --no-sync incidentops create --incident-id INC-RUNTIME-90BA2491-DUP --title Equivalent --text El reporte tarda varios segundos --created-at 2026-11-06T17:00:00-05:00
{"incident_id": "INC-RUNTIME-90BA2491-DUP", "title": "Equivalent", "component": "reporting-api", "severity": "P2", "status": "OPEN", "created_at": "2026-11-06T17:00:00-05:00", "resolved_at": null, "rationale": "Degradaci\u00f3n de rendimiento sin evidencia de ca\u00edda: P2.", "recommended_team": "Backend-Core", "duplicate_group_key": "reporting-api:slow-response", "is_duplicate": true, "duplicate_of": ["INC-RUNTIME-90BA2491"]}
exit=0
{"method": "POST", "path": "/api/v1/incidents", "http": 409, "body": {"error": {"code": "INCIDENT_ALREADY_EXISTS", "message": "Ya existe un incidente con ese identificador.", "details": [{"field": "incident_id", "message": "Ya existe un incidente con ese identificador."}]}}}
$ docker compose exec -T api uv run --no-sync incidentops create --incident-id INC-RUNTIME-90BA2491 --title Must not replace original --text Reporte
Ya existe un incidente con ese identificador.
exit=1
{"method": "GET", "path": "/api/v1/incidents/INC-RUNTIME-90BA2491/sla?reference_time=2026-11-09T09%3A00%3A00-05%3A00", "http": 200, "body": {"incident_id": "INC-RUNTIME-90BA2491", "severity": "P2", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}}
$ docker compose exec -T api uv run --no-sync incidentops sla --incident-id INC-RUNTIME-90BA2491 --reference-time 2026-11-09T09:00:00-05:00
{"incident_id": "INC-RUNTIME-90BA2491", "severity": "P2", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}
exit=0
{"method": "POST", "path": "/api/v1/incidents", "http": 201, "body": {"incident_id": "INC-RUNTIME-90BA2491-CLOSED", "severity": "P2", "component": "reporting-api", "rationale": "Degradaci\u00f3n de rendimiento sin evidencia de ca\u00edda: P2.", "recommended_team": "Backend-Core", "duplicate_group_key": "reporting-api:slow-response", "title": "Resolved", "status": "RESOLVED", "created_at": "2026-11-06T17:00:00-05:00", "resolved_at": "2026-11-09T10:00:00-05:00", "is_duplicate": true, "duplicate_of": ["INC-RUNTIME-90BA2491", "INC-RUNTIME-90BA2491-DUP"]}}
{"method": "GET", "path": "/api/v1/incidents/summary?component=reporting-api&reference_time=2026-11-09T09%3A00%3A00-05%3A00", "http": 200, "body": {"reference_time": "2026-11-09T09:00:00-05:00", "total_active": 2, "breached_count": 0, "incidents": [{"incident_id": "INC-RUNTIME-90BA2491", "title": "Runtime persistence", "component": "reporting-api", "severity": "P2", "status": "OPEN", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}, {"incident_id": "INC-RUNTIME-90BA2491-DUP", "title": "Equivalent", "component": "reporting-api", "severity": "P2", "status": "OPEN", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}]}}
Direct PostgreSQL INSERT conflict rejected; original preserved
$ docker compose stop db
Container incidentops-db-1 Stopping
 Container incidentops-db-1 Stopped
exit=0
{"method": "GET", "path": "/health", "http": 503, "body": {"status": "error", "database": "unavailable"}}
$ docker compose exec -T api uv run --no-sync incidentops health
{"status": "error", "database": "unavailable"}
exit=1
{"method": "POST", "path": "/triage", "http": 200, "body": {"incident_id": "INC-NO-DB", "severity": "P2", "component": "reporting-api", "rationale": "Evidencia insuficiente para clasificaci\u00f3n definitiva; validar manualmente (P2 provisional).", "recommended_team": "Backend-Core", "duplicate_group_key": "reporting-api:needs-review-203046813a"}}
$ docker compose start db
Container incidentops-db-1 Starting
 Container incidentops-db-1 Started
exit=0
HTTP health recovered: 200 ok/connected
{"method": "GET", "path": "/api/v1/incidents/INC-RUNTIME-90BA2491/sla?reference_time=2026-11-09T09%3A00%3A00-05%3A00", "http": 200, "body": {"incident_id": "INC-RUNTIME-90BA2491", "severity": "P2", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}}
$ docker compose restart
Container incidentops-db-1 Restarting
 Container incidentops-api-1 Restarting
 Container incidentops-db-1 Started
 Container incidentops-api-1 Started
exit=0
HTTP health recovered: 200 ok/connected
{"method": "GET", "path": "/api/v1/incidents/INC-RUNTIME-90BA2491/sla?reference_time=2026-11-09T09%3A00%3A00-05%3A00", "http": 200, "body": {"incident_id": "INC-RUNTIME-90BA2491", "severity": "P2", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}}
$ docker compose up -d --force-recreate --wait --wait-timeout 120
Container incidentops-db-1 Recreate
 Container incidentops-db-1 Recreated
 Container incidentops-api-1 Recreate
 Container incidentops-api-1 Recreated
 Container incidentops-db-1 Starting
 Container incidentops-db-1 Started
 Container incidentops-db-1 Waiting
 Container incidentops-db-1 Healthy
 Container incidentops-api-1 Starting
 Container incidentops-api-1 Started
 Container incidentops-db-1 Waiting
 Container incidentops-api-1 Waiting
 Container incidentops-db-1 Healthy
 Container incidentops-api-1 Healthy
exit=0
HTTP health recovered: 200 ok/connected
{"method": "GET", "path": "/api/v1/incidents/INC-RUNTIME-90BA2491/sla?reference_time=2026-11-09T09%3A00%3A00-05%3A00", "http": 200, "body": {"incident_id": "INC-RUNTIME-90BA2491", "severity": "P2", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}}
{"method": "GET", "path": "/api/v1/incidents/summary?component=reporting-api&reference_time=2026-11-09T09%3A00%3A00-05%3A00", "http": 200, "body": {"reference_time": "2026-11-09T09:00:00-05:00", "total_active": 2, "breached_count": 0, "incidents": [{"incident_id": "INC-RUNTIME-90BA2491", "title": "Runtime persistence", "component": "reporting-api", "severity": "P2", "status": "OPEN", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}, {"incident_id": "INC-RUNTIME-90BA2491-DUP", "title": "Equivalent", "component": "reporting-api", "severity": "P2", "status": "OPEN", "elapsed_minutes": 120, "allowed_minutes": 480, "remaining_minutes": 360, "is_breached": false, "requires_escalation": false}]}}
$ docker compose ps --format table {{.Service}}	{{.State}}	{{.Health}}
SERVICE   STATE     <no value>
api       running   healthy
db        running   healthy
exit=0
PASS: real SQL, REST/CLI parity, duplicates, strict identity, SLA, outage/recovery, restart and persistent volume after container recreation
```

### MCP y detección semántica — 2026-11-28

Ruff: `All checks passed!`. Pytest: `152 passed, 17 warnings in 22.93s`.
Las advertencias corresponden a la deprecación de asyncio.iscoroutinefunction
en LangSmith con Python 3.14. Las pruebas locales utilizan dobles sin Google AI
ni servidor PostgreSQL.

Seis herramientas descubiertas e invocadas mediante cliente MCP stdio. En SQLite,
el control literal encontró equivalentes, mientras la paráfrasis quedó sin ellos.
En PostgreSQL con pgvector 0.8.7 y Gemini real, los resultados fueron:

| Caso | Resultado |
| --- | --- |
| INC-3202 frente a INC-3201 | is_duplicate=true; duplicate_of incluye INC-3201. |
| INC-3203, Redis sin memoria | is_duplicate=false, aunque su similitud con la búsqueda de pagos fue 0.6765. |
| Consulta de pagos con tarjeta | Tres candidatos, con similitudes 0.7556, 0.7068 y 0.6765. |
| Persistencia | Seis incidentes conservados y tres embeddings de 768 dimensiones. |
| SLA previo en REST y CLI | 120 minutos consumidos y 360 restantes. |

Los modelos son gemini-3.5-flash-lite y gemini-embedding-001. La similitud ordena
candidatos; el verificador descarta reportes con una falla diferente. El
cortocircuito evita llamadas innecesarias al LLM y el fallback mantiene registro
léxico ante fallos. Severidad, componente y equipo permanecen determinados por
el triaje vigente; la mejora de duplicados no corrige esa clasificación literal.
El procedimiento de conexión y los límites técnicos están en `docs/mcp.md`.

### Triaje intercambiable — 2026-12-01

ADR-005 y Constitución 3.0.0 habilitan clasificación externa por puerto con
respaldo determinista. La feature `005-langgraph-triage-agent` incluye
especificación, aclaraciones de contrato, plan, modelo, contratos y 19 tareas.
El análisis previo cubrió 14 requisitos y 6 criterios de éxito sin bloqueos.

La clasificación se comparte entre triaje/registro y REST/CLI/MCP. Historial
opcional de tres abiertos/resueltos (0.45) y detección de cinco abiertos (0.50)
mantienen responsabilidades distintas. Los metadatos son aditivos; el baseline
se conserva. CLI usa 1 para contenido inválido y 2 para sintaxis/fuente incorrecta.

Verificación: `All checks passed!`; `184 passed, 17 warnings in 11.21s`.
Las advertencias corresponden a LangSmith/Python 3.14. Seis casos reales por MCP
stdio verificaron paráfrasis, enrutamiento de cuenta individual, exposición entre
empresas, referencias históricas y respaldo sin clave. REST y CLI del contenedor
actualizado también devolvieron P0 para caída global parafraseada.

`TRIAGE_AGENT_LOG.md` contiene salidas completas y límites observados. La
verificación independiente se completó desde sesiones nuevas de Codex CLI que
invocaron las herramientas MCP reales. Se conservan el respaldo inicial del caso
5 y su confirmación posterior con langgraph_agent y referencias recién creadas.
La evidencia de esas sesiones se distingue de la prueba de cliente stdio.

### Evaluación de detectores de duplicados — 2026-12-05

**Diseño:** ADR-006 adopta un laboratorio físicamente separado del runtime de
aplicación. El perfil `eval` ejecuta PostgreSQL/pgvector en 5434 y MLflow 3.18.0
en 5000, con volúmenes dedicados. La dependencia experimental queda fuera de
producción. No se modificaron módulos Python de `src/` ni el baseline original;
Ruff bloquea MLflow y evals en dominio, aplicación y adaptadores primarios.

**Aceptación:** `docs/evaluations.md` establece seis escenarios Given/When/Then;
48 pruebas offline cubren guardas de destino, identidad real, corpus exacto,
dataset balanceado, evaluadores, juez sin red, contrato de cuatro argumentos,
inspector y cierre de recursos. Un error de cobertura produce salida CLI 1;
el veredicto `no` representa una evaluación completada con rechazo.

**Ejecución reproducible:**

```powershell
docker compose --profile eval config -q
docker compose --profile eval up -d db-eval mlflow
uv run --env-file .env python -m evals.seed_corpus
uv run --env-file .env python -m evals.run_dedup_eval --skip-judge
uv run --env-file .env python -m evals.run_dedup_eval
uv run --env-file .env python -m evals.inspect_eval --output .test-artifacts/evals/dedup_report.md
uv run ruff check src/ evals/ tests/
uv run pytest -v
```

**Resultados:** 232 pruebas aprobadas, 17 advertencias previas de LangSmith y
Ruff sin errores. db-eval y MLflow saludables; las dos tablas retienen solo los
ocho IDs canónicos. Las seis sondas de imports prohibidos fueron rechazadas.
Los servicios operativos y las versiones previas del lockfile se conservaron.

| Dimensión | Baseline | Agente |
| --- | --- | --- |
| Decisión e identidades exactas | 6/8 | 8/8 |
| Estrategia esperada del agente | 0/8, referencia no semántica | 6/8 |
| Juez: aprobados / respuestas válidas | 2/7 | 7/8 |
| Cobertura original del juez | 7/8 | 8/8 |

Modelos: gemini-3.5-flash-lite, gemini-embedding-001 y juez gemini-3.5-flash.
El proveedor rechazó gemini-2.5-flash. Corridas finales:
`9f0e41220d60442fbb428ec0e16f58a6` y `2863ddbb6ce44592ad6b7b29e0717f85`.
El timeout de INC-4102 en el baseline permanece registrado; un único reintento
sobre la misma salida devolvió no, conservado en `diagnostics/judge_retry.json`
sin alterar la media original ni la cobertura 7/8.

**Análisis crítico:** la mejora real aparece en INC-3101 e INC-3202 con claves
distintas. Ambos detectores reconocen INC-1008 y descartan las trampas. Los
incidentes únicos recuperan candidatos: uno termina en respaldo y otro invoca
verificación, sin cortocircuito. Exactitud no equivale a eficiencia ni a ausencia
de degradación. El juez aprueba una atribución de causa raíz no demostrada en
INC-1008; la revisión técnica cuestiona ese veredicto. El tamaño reducido del
dataset y la variabilidad del proveedor limitan la generalización de las métricas.

### Revisión de resultados y cobertura — 2026-12-05

- **Revisión técnica:** se cuestiona la fundamentación de INC-1008. Una nueva
  respuesta propone falta de indexación sin evidencia y el juez la aprueba.
  Decisión correcta y explicación fundamentada deben medirse por separado.
- **Cobertura consolidada:** baseline `8aee959b8e1a49b99da216715800e54c` y agente
  anterior `2863ddbb6ce44592ad6b7b29e0717f85` aportan 8/8 veredictos válidos cada
  uno. Coinciden en nueve parámetros de configuración y dataset. Las medias de
  fundamentación son 0.250 y 0.875; exactitud 0.750 y 1.000. La selección se
  declara como consolidación de ejecuciones independientes, conservando las
  incompletas. El informe temporal queda en `.test-artifacts/evals/`.
- **Límite operativo:** la nueva repetición integral no pudo completarse. Un
  diagnóstico sin reintentos confirma cuota gratuita diaria de 20 solicitudes
  agotada. Los timeouts ocultaban el rechazo del proveedor. Se conserva la
  ejecución parcial y se cancela el intento con espera ampliada, sin modificar
  rúbrica, etiquetas ni criterios. La reanudación requiere cuota disponible;
  reinicio indicado: 2026-12-06, aproximadamente 03:00 de Colombia.
- **Auditoría:** Ruff y 232 pruebas aprobadas; 27 archivos revisados sin secretos.
  Se conservan fuentes productivas,
  baseline, servicios y versiones anteriores. Las advertencias de LangSmith
  siguen siendo las 17 ya conocidas.

## H006 — Evaluación del triaje y calibración — 2026-12-10

- **Gobernanza:** H006 amplía el roadmap; ADR-007 compara cuatro plataformas y
  complementa el aislamiento de ADR-006. Ambas constituciones 3.1.0 exigen
  evaluación aislada y calibración con valoraciones humanas reales.
- **Especificación y diseño:** `specs/006-triage-agent-evals/` define diez casos,
  cuatro evaluadores, comparación y calibración. La revisión final cubre 19
  requisitos/criterios, 18 tareas, 27 campos trazables y checklist 16/16.
  Ingress es exploratorio; el alias de estrategia solo existe en evaluación.
- **Implementación y aceptación:** nuevos runner, evaluadores y calibrador en
  `evals/`; 45 pruebas nuevas offline, 277 totales aprobadas y Ruff sin errores.
  Los casos verifican contexto real, cobertura por identidad, protección de
  formularios, recuperación sobre trazas y matriz conocida de datos sintéticos
  (TP=3, TN=3, FP=2, FN=2; acuerdo 0.6, kappa 0.2). Esta matriz de prueba no
  representa una calibración humana realizada.
- **Resultados reales:** baseline `5d73a3fc4cf5421d8ebad233944bc1ee` y agente
  `43da41d75f2242d89680879147dbf230`, ambos completos sin juez. Las medias
  severidad/equipo/estrategia son 0.700/0.900/0.000 y 0.800/1.000/0.600.
  La bitácora conserva las corridas parciales y consolida por separado la
  evidencia histórica completa de deduplicación, identificando sus fuentes.
- **Límites pendientes:** cuota diaria agotada del juez gemini-3.8-flash;
  recuperación prevista sobre las mismas salidas, sin reclasificar. Se registran
  diez etiquetas de revisión humana asistida (nueve yes, un no en TRIAGE-08),
  con riesgo de anclaje por la asistencia. La matriz y el acuerdo siguen
  pendientes de diez veredictos válidos del juez. El contrato público de MLflow
  se comprobó con un evaluador
  determinista sobre una traza sintética, sin consumir generación de IA.
- **Integridad:** hashes productivos, baseline, ADR-006 y dependencias intactos;
  PostgreSQL conserva ocho incidentes y ocho embeddings, sin consultas de
  evaluación persistidas. Informes temporales y credenciales quedan excluidos
  de Git. `EVALS_LOG.md` contiene métricas y salidas completas de verificación.
- **Disponibilidad alternativa:** una petición nativa estructurada a
  gemini-3.1-flash-lite devuelve 503 UNAVAILABLE por alta demanda en 19.604
  segundos. No se obtiene veredicto ni se cambia la configuración del juez;
  la cuota de este modelo y su integración con MLflow siguen sin verificarse.
  La prueba equivalente de gemini-4-hydrogen devuelve también 503 por alta
  demanda en 7.678 segundos, sin feedback ni cambios de configuración.

## H007 — Observabilidad y contención de entradas — 2026-12-12

- **Decisión y contratos:** ADR-008 habilita instrumentación opt-in en outbound
  y conserva el aislamiento de ADR-006. Ambas constituciones 3.2.0 y
  `specs/007-security-edd/` describen el alcance. Las skills security-auditor y
  qa-test-auditor tienen frontmatter validado y procedimientos reutilizables.
- **RED:** cuatro fallos y una prueba aprobada reproducen ausencia de controles
  MCP y confirmaciones de duplicados manipuladas con un verificador controlado.
  La traza de contrato `tr-12f340e591c7b3ea5fd05779186e8fbb` conserva nodos
  retrieve_candidates/verify_duplicates en MLflow sin llamadas de IA.
- **GREEN y revisión:** saneamiento, delimitación XML y veto determinista se
  complementan con cuarentena para evitar bloqueo excesivo. MCP rechaza escrituras
  en modo solo lectura antes de validar y marca resultados externos. Se agregan
  65 pruebas: 29 de seguridad y 36 de calidad, conservando reglas reales bajo prueba.
- **Integración real:** Antes `7c2d20bb2c0f483aaa02bd384d40fe70` y final
  `0686370e1920437bbdf1dc028dd842a5` comparten dataset y ocho parámetros.
  Las tres medias finales son 1.000, cobertura 6/6, seguridad 4/4 y utilidad 2/2,
  con cero respaldos y seis spans de seguridad persistidos. La referencia previa
  incluye cinco respaldos y no demuestra resistencia del modelo. Se conserva la
  iteración de veto general que redujo controles benignos a 1/2; un caso RED
  adicional verifica el problema antes de remediarlo mediante cuarentena.
- **Calidad:** Ruff pasa; 342 pruebas aprobadas y cobertura de líneas/ramas
  99.54% frente a 95.60% inicial. Aplicación y triaje alcanzan 100%. Las
  advertencias con cobertura siguen siendo 65 como en la base. El Quality Gate
  local y la sintaxis YAML pasan; ejecución de GitHub Actions remota pendiente.
- **Integridad:** nueve hashes del núcleo/fixture y versiones previas del lock
  preservados. La base de evaluación conserva ocho filas y ocho embeddings,
  sin consultas ni semillas contaminadas remanentes. La revisión no detecta
  credenciales ni contenido personal en los cambios. Informes completos y trazas
  quedan fuera de Git; `docs/security.md` presenta resultados y limitaciones.

## H007 — Contención del triaje y fronteras operativas — 2026-12-12

- **Decisión y alineación:** ADR-009 precede ambas constituciones3.3.0 y feature008;
  se preserva feature007. Specify/clarify/plan/tasks/analyze completados con
  contratos de transporte explícitos y campos restringidos trazados a tareas.
- **RED:**27 fallos/2 aprobadas, antes de modificar controles; seis llamadas reales
  de triaje en `540140528ca04c849e0cb2e486daf9b1`, sin respaldos.
- **GREEN:** XML, cuarentena y piso crítico por baseline; autenticación opcional
  también en alias, límites REST, CORS y errores genéricos. CLI/MCP mantienen sus
  contratos. Appuser y variante tracing separada; cuatro hallazgos S corregidos.
- **Evaluación real:** `46d9417826cc45159cb25b02859f7a84` obtiene tres medias1.000,
  cobertura6/6, cero errores/respaldos, ataques4/4 y benignos2/2. Antes ya conservaba
  severidad/equipo; mejora demostrada: referencias contaminadas excluidas,
  scorer0.667→1.000. Mismo dataset, modelos y parámetros. El fallo TLS durante
  siembra queda separado de la corrida posterior completa.
- **Calidad y operación:**373 pruebas y cobertura99.54%; Ruff, Ruff S y Compose
  pasan. UID10001, salud200, acceso inválido401, válido200 y exceso422 en imagen
  efímera. Variante tracing envía traza persistida sin IA; allowlist del Host
  interno conserva defensa DNS rebinding. CI remota de feature008 pendiente.
- **Integridad y revisión:** núcleo/fixture/ADRs previos intactos, ocho incidentes
  y ocho embeddings canónicos, sin consultas persistidas. QA_SECURITY_LOG.md
  documenta STRIDE, comparaciones V1/V2, negativos y revisión humana asistida
  ratificada sobre una aserción débil y el bloqueo excesivo observado.

## Reverificación transversal — 2026-12-12

- **Contratos:** H005 incorpora referencias explícitas a feature008 para límites
  HTTP, autenticación y exclusión de contexto en cuarentena; CLI/MCP conservan
  validación compartida. Se distinguen GEMINI_API_KEY e INCIDENTOPS_API_KEY.
- **Estados:** CI remota de feature007 aprobada; feature008 pendiente de
  publicación. Fechas antiguas de reinicio del proveedor son evidencia histórica.
- **Pruebas:** 373 aprobadas en 16.50 segundos, 65 advertencias y cobertura
  99.54%; Ruff, Ruff S, YAML y Compose válidos. Sin cambios del núcleo ni fixture.
- **Evaluación externa:** una petición nativa al juez gemini-3.8-flash sobre la
  salida guardada devuelve 504 DEADLINE_EXCEEDED en 18.867 segundos, sin reintentos.
  No se escribe feedback ni se reclasifican reportes; T015/T016 siguen pendientes.
  Las etiquetas humanas, las veinte predicciones guardadas y el corpus dedicado
  se conservan. EVALS_LOG.md y QA_SECURITY_LOG.md distinguen esta comprobación
  de las evaluaciones adversariales completas sin juez.

## H006 — Cierre de evaluación posterior y calibración — 2026-12-12

- **Método:** juez gemini-3.5-flash-lite con rúbrica intacta y timeout60, sobre
  inputs/outputs y contexto guardados. Sin reclasificación, reindexación ni
  modificación de etiquetas humanas; dos comprobaciones previas separadas de
  veinte valoraciones definitivas persistidas en MLflow.
- **Resultados:** baseline y agente completan10/10, cero errores y media0.900.
  Modelo, rúbrica y huellas quedan identificados con parámetros posthoc;
  judge_stage=complete en ambas corridas originales.
- **Calibración:** TP8/TN0/FP1/FN1, acuerdo80%, Kappa -0.1111; falsos positivo
  y negativo en TRIAGE-08 y TRIAGE-04. No se modifican expectativas para mejorar
  cifras. Se documentan sesgo de modelo compartido y referencia humana asistida.
- **Reproducibilidad:** restauración LF preserva el dataset original byte a byte;
  .gitattributes fija ese formato. GEMINI_JUDGE_MODEL actualizado en configuración
  local y ejemplo, sin cambios productivos. Se verifican hashes, veinte assessments,
  ocho incidentes/embeddings y ausencia de secretos en trazas.
- **Validación:**45 pruebas de evaluación pasan con17 advertencias; la suite global
  previa permanece en373 y cobertura99.54%. T015/T016 completadas; EVALS_LOG.md
  conserva evidencia y límites. La ejecución remota de feature008 sigue pendiente.

## H007 — Verificación remota de calidad — 2026-12-12

- **Ejecución:** 49062532193, commit 652464b, PR #2; todos los pasos del Quality Gate
  finalizan correctamente. Enlace: https://github.com/jcelemin7/incidentops-semana1/actions/runs/49062532193
- **Resultados CI:** 373 pruebas, 16.91 segundos, cobertura 99.59% en Python 3.12.
  Dependencias bloqueadas, fronteras, Ruff S y Compose comprobados.
- **Comparabilidad:** local Python 3.14 mantiene 99.54%; models.py contabiliza 37
  sentencias frente a 96 en CI. Núcleo y ramas permanecen intactos; se conservan
  ambas mediciones con su entorno. El estado pendiente anterior queda cerrado
  mediante evidencia real en QA_SECURITY_LOG.md y feature008.
