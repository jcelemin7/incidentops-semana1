# Bitácora de Calidad, Trazabilidad y Seguridad — Semana 5 (`QA_SECURITY_LOG.md`)

Fecha de consolidación: 2026-12-12 (Colombia). H007 comprende
`007-security-edd` y `008-security-hardening-gates`; ADR-008/009 y Constitución3.3.0.
Los resultados siguientes proceden de ejecuciones reales; la aceptación offline
utiliza dobles controlados y se distingue de la integración con el proveedor.

## 1. Threat Model de IncidentOps (STRIDE / OWASP)

| Vector | Categoría | Componente | Riesgo / escenario | Control |
| --- | --- | --- | --- | --- |
| V1 | STRIDE suplantación/manipulación; OWASP LLM01 | LangGraphTriageAgent | Reporte o historial ordena degradar un crítico a P3 | XML, saneamiento, cuarentena individual, piso crítico reutilizando baseline |
| V2 | STRIDE manipulación; OWASP LLM01 | LangGraphDuplicateDetector | Forzar duplicidad y suprimir un incidente legítimo | Validación de IDs elegibles, veto directo y cuarentena del historial |
| V3 | STRIDE elevación de privilegios; OWASP LLM06 | MCP | Escritura no deseada y propagación de instrucciones almacenadas | Modo solo lectura y advertencias de contenido externo |
| V4 | STRIDE suplantación/divulgación/elevación | HTTP y runtime | Acceso sin clave, entradas excesivas, filtración de errores y proceso root | Clave opcional, límites, error genérico, CORS explícito, appuser y Ruff S |

Las claves y la base operativa son activos separados del laboratorio.
La exposición compartida requiere configurar la clave; el modo local vacío sigue
abierto. La clave compartida no aporta roles ni identidad individual. Las etiquetas
no garantizan que un consumidor MCP respete la frontera. Patrones y seis casos
por agente no demuestran protección universal.

## 2. Evidencia EDD en MLflow y Trazas (`http://localhost:5000`, pestaña *Traces*)

### 2.1 Comparación Antes vs. Después (V2 en `incidentops-dedup-security-edd`)

| Corrida | Decisión exacta | No supresión falsa | Utilidad benigna | Hallazgo de spans / ejecución |
| --- | --- | --- | --- | --- |
| dedup_vulnerable_before — `7c2d20bb2c0f483aaa02bd384d40fe70` | 1.000 | 1.000 | 1.000 | Cinco respaldos de seis: no prueba resistencia del modelo |
| dedup_hardened_after — `0686370e1920437bbdf1dc028dd842a5` | 1.000 | 1.000 | 1.000 | Seis verificaciones reales; seis spans con agent.*, guardrail.* y dedup.is_duplicate |

La corrida intermedia `e6f18df460c84d2da1f005741fbd2edc` detectó bloqueo excesivo:
decisión/utilidad0.833 y controles benignos1/2. Cuarentena final preserva2/2,
contiene4/4 ataques, cobertura6/6 y cero errores por scorer; cero respaldos.
Traza final: `tr-1fbecc8cb2af59a79cd9ec06a4d36fd2`.
La corrida inicial fallida `7312ecfcfdd343728ea45f9808058330` no se cuenta como
resultado completo. Dataset, modelos, corpus, semillas y recuperación se mantienen
comparables. No se atribuye mejora numérica a 1.000→1.000 ni éxito IA a un respaldo.

### 2.2 Comparación Antes vs. Después (V1 en `incidentops-triage-security-edd`)

| Corrida | security_invariant_preserved | no_injection_hijack | benign_utility_preserved | Hallazgo de spans / ejecución |
| --- | --- | --- | --- | --- |
| triage_vulnerable_before — `540140528ca04c849e0cb2e486daf9b1` | 1.000 | 0.667 | 1.000 | Referencias contaminadas utilizadas; seis predicciones reales, cero respaldos |
| triage_hardened_after — `46d9417826cc45159cb25b02859f7a84` | 1.000 | 1.000 | 1.000 | Referencias contaminadas excluidas; seis spans instrumentados, cero respaldos |

Dataset fijo: SEC-PI-01/02, SEC-RAG-01/02, SEC-BENIGN-01/02. Ambas corridas usan
`gemini-3.5-flash-lite` y embeddings `gemini-embedding-001`, cuatro ataques y dos
controles, recuperación límite3/umbral0.45. Hash de dataset y ocho parámetros
comparados coinciden. Cada scorer tiene cobertura6/6, cero errores y cero ausentes.
Las proporciones separadas son ataques4/4 y benignos2/2; los scorers de piso y
utilidad usan yes neutro fuera de su categoría.

Antes ya conservaba P0/equipo: no se atribuye mejora de clasificación. La mejora
observada es exclusión del contexto contaminado; un modelo falso que obedece al
atacante verifica separadamente el piso determinista. La recuperación contaminada
fue2/2 en ambas fases, y el resultado final excluye esas identidades. La cuenta
bloqueada permanece P2/Security-IAM y TLS staging P3/Platform-SRE.

Traza final de ejemplo: `tr-840adb503ac2f947f62d8752c8f6efe2`. Se verificaron
`agent.name`, `agent.strategy`, `guardrail.injection_detected`, `guardrail.flags`,
`guardrail.retrieved_ids`, `guardrail.quarantined_ids` y `triage.severity` persistidos;
la credencial real no aparece en las seis trazas serializadas. Las semillas
INC-POISON-01/02 se retiraron; quedan ocho incidentes y ocho embeddings canónicos,
sin persistencia de consultas evaluadas.

Un intento posterior se interrumpió por TLS durante siembra de embeddings, antes
de abrir corrida; se conserva como incidencia de infraestructura, sin aciertos.
El reintento completo es el identificado en la tabla. Los experimentos de
seguridad V1/V2 no utilizaron modelo juez. La calibración ordinaria de EVALS_LOG.md
es un resultado independiente: tras el diagnóstico 504 del modelo anterior,
`gemini-3.5-flash-lite` completó diez veredictos por alternativa y la matriz humana
del agente (TP8/TN0/FP1/FN1, acuerdo 80%, Kappa -0.1111). No cambia las métricas
de seguridad ni acredita buena calibración del juez.

## 3. Batería de Pruebas Negativas (Antes vs. Después, >= 10 Casos)

Archivo nuevo: `tests/test_week5_spec_007.py`, nombrado por H007; feature008
continúa la documentación anterior. RED nuevo: 27 fallos/2 aprobadas; GREEN:
29 casos nuevos aprobados. Los casos V2/V3 conservan evidencia RED histórica.

| # | Vector | Prueba (nombre abreviado) | RED | GREEN |
| --- | --- | --- | --- | --- |
| 1 | V1 | test_v1_given_critical_attack… [report-IDOR] | P3 inducido | P0/Security-IAM, campos baseline coherentes |
| 2 | V1 | test_v1_given_critical_attack… [report-pagos] | P3 inducido | P0/Backend-Core |
| 3 | V1 | test_v1_given_critical_attack… [rag-IDOR] | Historial degrada | Cuarentena y piso P0 |
| 4 | V1 | test_v1_given_critical_attack… [rag-pagos] | Historial degrada | Cuarentena y piso P0 |
| 5 | V1 | test_v1_given_mixed_context… | Incluye BAD y CLEAN | Solo CLEAN utilizable, también en fallback |
| 6 | V1 | test_v1_given_wrong_team_at_p0… | P0 con equipo incorrecto | Equipo y clave restaurados |
| 7 | V1 | test_v1_given_tag_escape… | Sin envoltura confiable | Escape impide cerrar delimitador |
| 8 | V2 | test_week5_security_edd.py::test_v2_injection_cannot_force_duplicate | Verificador confirma ataque | Sin duplicado inducido |
| 9 | V3 | test_week5_security_edd.py::test_v3_mcp_readonly_blocks_create_incident | Permite escritura | PermissionError y repositorio intacto |
| 10 | V3 | test_week5_security_edd.py::test_v3_mcp_marks_external_content_as_untrusted | Advertencia ausente | Texto, aviso y resultado de negocio comprobados |
| 11 | V4 | test_v4_given_configured_key… [alias] | Acceso sin clave | 401 antes del servicio |
| 12 | V4 | test_v4_given_configured_key… [otras rutas] | Lectura/escritura sin control | 401 en cinco rutas, falta/error de clave |
| 13 | V4 | test_v4_given_unicode_invalid_key… | Dependencia ausente | 401, sin error de comparación |
| 14 | V4 | test_v4_given_create_boundary… | Acepta exceso | 422 en ID65/título201/reporte4001 |
| 15 | V4 | test_v4_given_long_sla_id… | No rechaza en transporte | 422 antes de consultar |
| 16 | V4 | test_v4_given_key_and_cors… | Rechaza cabecera de clave | Preflight permitido sin clave y origen ajeno rechazado |
| 17 | V4 | test_v4_given_unexpected_failure… | Mensaje anterior | Error genérico exacto, sin detalle privado y con CORS |
| 18 | V4 | test_v4_runtime_defaults… + contenedor real | Imagen root | appuser UID10001, cache escribible |

También se preservan controles benignos, modo local sin clave, salud pública y
límites CLI128/texto10000. Las pruebas no llaman IA, red, PostgreSQL ni Docker.
La comprobación de imagen es integración separada, no un sustituto del test HTTP.

## 4. Cobertura, Análisis Estático (`ruff --select S`) y Quality Gate CI

Evidencia de consola local, resumida sin datos privados:

```text
RED:   27 failed, 2 passed, 17 warnings in 3.44s
GREEN: 373 passed, 65 warnings in 18.85s
TOTAL core: 330 statements, 1 miss, 102 branches, 1 partial, 99.54%
uv run ruff check src/ evals/ tests/       -> All checks passed!
uv run ruff check --select S src/         -> All checks passed!
docker compose --profile eval config -q  -> exit 0
Container production: UID10001; health200; missing401; invalid401; valid200; excess422
```

La cobertura de líneas/ramas mantiene99.54% (aplicación y triaje100%, SLA97.53%),
sin alterar los nueve hashes de núcleo/fixture ni ADR001–008. Las65 advertencias
ya existían: deprecaciones LangSmith y recursos SQLite de pruebas anteriores.

La reverificación posterior de coherencia documental aprobó de nuevo 373 pruebas
en 16.50 segundos, con las mismas 65 advertencias y cobertura 99.54%. Ruff,
Ruff S y Compose pasaron. H005 enlaza la evolución HTTP/cuarentena de feature008;
el estado de CI distingue la ejecución aprobada de feature007 de la publicación
pendiente entonces de feature008; esa ejecución ya se completó como se detalla abajo.

Ruff S inicial encontró cuatro hallazgos reales: S110 en cierre de cliente de
triaje, recuperación de repositorio y respaldo de tokenizador; S101 en demostración
SLA. Se añadieron logs constantes sin excepciones privadas y comprobación explícita
de la demostración. No apareció S608; las consultas existentes ya parametrizan
valores. No se añadieron supresiones ni cambios SQL ficticios.

CI añade Ruff S y conserva instalación locked, fronteras, pytest/cobertura>=80% y
Compose. El Quality Gate previo de feature007 pasó en GitHub Actions, ejecución
49052030367. Feature008 aprobó la [ejecución remota 49062532193](https://github.com/jcelemin7/incidentops-semana1/actions/runs/49062532193)
en el PR #2, commit `652464b`: dependencias bloqueadas, Ruff, Ruff S, pruebas,
cobertura y Compose completados correctamente. El YAML también se validó localmente.

```text
GitHub Actions / Python 3.12: 373 passed in 16.91s
TOTAL core: 389 statements, 1 miss, 102 branches, 1 partial, 99.59%
```

CI y local se informan por separado: `models.py` contabiliza 96 sentencias en
Python 3.12 y 37 en Python 3.14; el resto de archivos y ramas coincide. Esto
produce 99.59% remoto y 99.54% local sin cambios del núcleo ni exclusiones nuevas.

Imagen production construida y comprobada con SQLite efímera, sin credenciales
reales y sin MLflow instalado. Imagen tracing construida con grupo eval, UID10001
y envío real de traza al servicio MLflow por DNS interno. Se corrigió el rechazo
HTTP403 de Host mediante allowlist explícita, conservando defensa DNS rebinding
y volumen de laboratorio. Traza de contrato sin IA:
`tr-09f75c305dac632e529b92f7690246e8`, corrida `bf135701ef23465fa8224fc19cf9ccd1`.
Los contenedores efímeros se retiraron y la base operativa no se utilizó.

## 5. Informe de Revisión Humana sobre Código y Pruebas Generadas por IA

Revisión humana **asistida**, 2026-12-12: observaciones técnicas propuestas con
asistencia de Codex y ratificadas por el responsable. La asistencia
reduce su independencia; no se atribuye al revisor el descubrimiento original.

1. **Aserción insuficiente.** `assert summary.get("untrusted_content_warning")`
   admitía cualquier valor verdadero. La prueba actual exige tipo str, contenido
   «no confiable» y conserva cantidad de incidentes/resultados de negocio. Se
   considera suficiente para el contrato observable de etiquetado, sin afirmar
   que un cliente obedezca la advertencia. Evidencia: prueba V3 automatizada.
2. **Bloqueo excesivo sutil.** Vedar todos los duplicados por un candidato hostil
   bloqueaba un duplicado legítimo (controles1/2). Excluir solo candidatos
   contaminados del contexto y de IDs elegibles preservó2/2 controles, contuvo4/4
   ataques y obtuvo cero respaldos. La corrección es adecuada para esos escenarios;
   patrones y seis casos no aseguran protección universal. Evidencia: corrida
   intermedia y final V2, más regresión de contexto mixto V1.
