# Evaluación de duplicados

El laboratorio compara `HeuristicDuplicateDetector` y
`LangGraphDuplicateDetector` sobre el mismo corpus, sin registrar las consultas
como nuevos incidentes. La topología está definida en [ADR-006](adr/006-evaluacion-aislada-con-mlflow.md).

## Diseño y contratos

- Perfil `eval`: PostgreSQL con pgvector y MLflow, con volúmenes independientes.
  Puerto de evaluación configurable, 5434 por defecto; la aplicación conserva 5433.
- MLflow pertenece al grupo de evaluación, incluido en desarrollo y excluido del
  contenedor de producción.
- Corpus fijo de ocho IDs: INC-1001, INC-1002, INC-1003, INC-1004, INC-1005,
  INC-1007, INC-1009 e INC-1010. INC-1006/INC-1008 son consultas, no semillas.
- La clave de pagos conserva `payments-gateway:http-502-payments`. Los metadatos
  canónicos proceden de las políticas existentes y no se generan mediante IA.
- La estrategia real `semantic_llm_verified` se conserva en `raw_strategy` y se
  representa como `langgraph_semantic_agent` en el contrato del evaluador.
  `semantic_short_circuit` y `heuristic_fallback` conservan su nombre.
- Los evaluadores y el juez conservan veredictos `yes/no`; la media se calcula
  explícitamente como proporción de `yes`. Los errores no cuentan como aciertos.
- La métrica de estrategia mide comportamiento del agente. El baseline no realiza
  recuperación semántica y no se interpreta su resultado como una caída de IA.
- La inicialización exige un destino PostgreSQL `_eval`, distinto del origen
  operativo, y comprueba `current_database()` antes de limpiar el corpus.
- El runner no usa `IncidentService.create_incident`: así evita clasificar con el
  agente de triaje o modificar el corpus al comparar detectores.

## Aceptación

1. **Given** un destino vacío, operativo o no PostgreSQL, **When** se prepara el laboratorio, **Then** se rechaza antes de abrir una conexión destructiva.
2. **Given** los diez reportes de muestra, **When** se prepara el corpus, **Then** solo se guardan e indexan los ocho IDs canónicos.
3. **Given** una decisión y lista de equivalentes, **When** se evalúa exactitud, **Then** ambas deben coincidir con las expectativas, sin importar el orden de IDs.
4. **Given** un fallo semántico, **When** el detector usa respaldo, **Then** la métrica de estrategia lo identifica y no lo presenta como ejecución agéntica.
5. **Given** dos corridas, **When** se inspecciona el experimento, **Then** se muestran medias, resultados, expectativas y veredictos por caso.
6. **Given** dobles de repositorio, almacén, juez y cliente MLflow, **When** se ejecuta pytest, **Then** no se requiere red, Docker ni un servidor MLflow.

## Secuencia de validación

Primero se comprueban las guardas, el corpus, el dataset, los evaluadores y el
inspector offline. Después se inicia únicamente el perfil experimental y se
comparan dos corridas sin juez. Finalmente se ejecuta el juez y se revisan sus
desacuerdos. Las métricas se registran aunque revelen fallos; no se ajusta el
golden dataset para ocultarlos. Los reportes temporales permanecen fuera de Git.

## Ejecución local

Instala dependencias con `uv sync --locked` y configura las variables de
`.env.example` en el archivo local `.env`. `EVAL_DATABASE_URL` debe seleccionar
`incidentops_eval` en el puerto 5434; `DATABASE_URL` conserva el destino operativo.
No incluyas claves ni URLs con credenciales en reportes o parámetros de MLflow.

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

Cada comparación reinicia exclusivamente el corpus experimental y ejecuta las
corridas `dedup_heuristic_baseline` y `dedup_langgraph_agent`. No ejecutes dos
comparaciones simultáneamente sobre la misma base. Se registra el hash del
dataset, los modelos, IDs sembrados, umbral y tamaño de recuperación. El juez
usa `GEMINI_JUDGE_MODEL`, separado del modelo del agente para reducir sesgos;
pertenecer al mismo proveedor no elimina la necesidad de revisión humana.

La interfaz está en <http://127.0.0.1:5000>. El inspector selecciona la corrida
más reciente de cada nombre; `--run-name dedup_langgraph_agent` filtra una sola
alternativa. Los informes incluyen medias, cobertura, errores, proporción de
aprobados sobre los ocho casos y cada justificación. Una media sobre respuestas
válidas no acredita cobertura completa: revisa también `coverage` y `error_count`.

Para detener solo el laboratorio, usa `docker compose --profile eval stop db-eval mlflow`.
Los volúmenes conservan resultados e índices; no se necesita detener la aplicación.

## Resultados verificados — 2026-12-05

### Comparación inicial

MLflow 3.18.0; agente `gemini-3.5-flash-lite`; embeddings
`gemini-embedding-001`; juez `gemini-3.5-flash`. El proveedor rechazó la
generación con `gemini-2.5-flash` aunque lo enumeraba en su catálogo. La variable
de entorno selecciona el reemplazo; la fábrica admite otros modelos explícitos.

| Métrica | Referencia heurística | Agente LangGraph |
| --- | --- | --- |
| Exactitud de decisión e IDs | 6/8 = 0.750 | 8/8 = 1.000 |
| Estrategia esperada del agente | 0/8 = 0.000 | 6/8 = 0.750 |
| Fundamentación aprobada por el juez, respuestas válidas | 2/7 = 0.286 | 7/8 = 0.875 |
| Cobertura original del juez | 7/8 | 8/8 |

Corridas: baseline `9f0e41220d60442fbb428ec0e16f58a6`; agente
`2863ddbb6ce44592ad6b7b29e0717f85`.

| Consulta | Referencia heurística | Agente | Observación |
| --- | --- | --- | --- |
| INC-1006 | Duplicado de INC-1001 | Igual | Coincidencia literal. |
| INC-3101 | No duplicado | Duplicado de INC-1001 | El agente supera la clave provisional distinta. |
| INC-1008 | Duplicado de INC-1003 | Igual | El baseline ya reconoce su clave; no constituye una mejora de exactitud. |
| INC-3202 | No duplicado | Duplicado de INC-1001 | Mejora ante paráfrasis con clave distinta. |
| INC-3203 | No duplicado | Igual | Redis OOM no equivale a caída de pagos. |
| INC-4101 | No duplicado | Igual | Disco de respaldos lleno no equivale a saturación del pool. |
| INC-4102 | No duplicado | Igual, por respaldo | Recuperó cinco candidatos y terminó en `heuristic_fallback`. |
| INC-4103 | No duplicado | Igual, con verificación | Recuperó cinco candidatos; no activó cortocircuito. |

La exactitud final oculta degradaciones y llamadas innecesarias: ninguno de los
dos casos únicos evitó el verificador mediante `semantic_short_circuit`. La
similitud con umbral 0.50 recuperó candidatos poco pertinentes. No se cambió el
umbral ni el dataset para convertir ese resultado en un acierto.

El juez rechazó la explicación genérica del baseline cuando afirmaba una
coincidencia pese a devolver listas vacías. En INC-4102 agotó 60 segundos; un
único reintento sobre la misma salida devolvió `no`, registrado como artefacto
`diagnostics/judge_retry.json` de la corrida original. El timeout y la cobertura
7/8 originales se conservan; ese reintento no se incorpora a la media original.
El runner devuelve código 1 cuando existen evaluaciones incompletas y 0 cuando
todos los evaluadores configurados completan sus veredictos, aunque estos sean `no`.

La revisión técnica cuestiona el `yes` del juez para INC-1008: el agente afirma
una misma causa raíz de consultas de base de datos, pero los reportes solo
describen lentitud con más de 10.000 registros. La etiqueta de duplicidad puede
ser correcta y la explicación afirmar más de lo demostrado. El juez comparte
proveedor y familia con el agente y no sustituye la revisión crítica. Ocho casos
son una línea de referencia pequeña, no una garantía de calidad general.

Validación local: **232 pruebas aprobadas**, incluidas 48 del laboratorio, y
Ruff sin errores en `src/ evals/ tests/`. Persisten 17 advertencias previas de
LangSmith con Python 3.14. Se probaron seis bloqueos de imports de MLflow/evals;
los archivos Python de producción, el baseline original, las versiones previas
de dependencias y las definiciones Compose de `api`/`db` permanecen intactos.
Tras las corridas, ambas tablas experimentales contienen exactamente los ocho
IDs canónicos: las consultas no fueron registradas ni indexadas.

### Comparación consolidada con cobertura completa

La corrida nueva del baseline `8aee959b8e1a49b99da216715800e54c` completó
ocho valoraciones del juez sin errores. Se contrasta con la corrida completa
anterior del agente `2863ddbb6ce44592ad6b7b29e0717f85`. Ambas coinciden en
hash del dataset, corpus, modelos, dimensiones, recuperación y concurrencia.
Se seleccionan por cobertura completa; las corridas fallidas se conservan.
Son ejecuciones independientes, no una nueva ejecución integral del runner.

| Métrica | Referencia heurística | Agente LangGraph |
| --- | --- | --- |
| Exactitud de decisión e IDs | 6/8 = 0.750 | 8/8 = 1.000 |
| Estrategia esperada del agente | 0/8 = 0.000 | 6/8 = 0.750 |
| Fundamentación aprobada por el juez | 2/8 = 0.250 | 7/8 = 0.875 |
| Cobertura del juez | 8/8, sin errores | 8/8, sin errores |

El informe local `.test-artifacts/evals/dedup_report_complete.md` identifica
esas dos corridas y contiene sus 16 veredictos reales. El inspector estándar
continúa mostrando las últimas corridas, incluidas las incompletas.

La revisión adicional del agente `28f85f9aa6304db69a275e6b7cc22e38`
mantiene 8/8 decisiones correctas, pero solo 5/8 valoraciones del juez válidas.
Su media 1.000 de fundamentación corresponde únicamente a esas cinco
respuestas: no representa aprobación completa. El juez volvió a aprobar
INC-1008 cuando la explicación sugirió falta de indexación sin evidencia.

### Cuota del proveedor y repetición pendiente

Un diagnóstico de una sola petición, sin reintentos, confirmó agotamiento de
`generate_content_free_tier_requests`: 20 solicitudes diarias para el modelo
reportado por el proveedor como `gemini-3.6-flash`, aunque la configuración
solicita `gemini-3.5-flash`. Los reintentos internos del SDK pueden ocultar ese
rechazo tras un timeout del evaluador. Ampliar a 120 segundos no restableció la
cuota; se canceló `77c297f5896546c68f746a1dd10d3dc2`, conservando su evidencia,
y se restauró el presupuesto original de 60 segundos sin cambiar la rúbrica.

**Estado histórico:** la repetición integral del runner quedó pendiente tras ese
diagnóstico. La comparación consolidada anterior sí conserva cobertura completa
8/8 para cada alternativa, procedente de dos ejecuciones independientes. El
reinicio informado entonces, **2026-12-06 a las 03:00 de Colombia**, no acredita
disponibilidad actual. Una repetición debe conservar dataset y configuración,
identificar sus propias corridas y comprobar cobertura sin mezclar resultados.

## Evaluación del agente de triaje

H006 y [ADR-007](adr/007-plataforma-evaluacion-agentes-mlflow.md) amplían el
laboratorio con diez casos, tres criterios deterministas y un juez de calidad.
El diseño y el alcance están en [la especificación 006](../specs/006-triage-agent-evals/spec.md).

```powershell
uv run --env-file .env python -m evals.run_triage_eval
uv run --env-file .env python -m evals.inspect_eval --experiment incidentops-triage-evals --output .test-artifacts/evals/triage_report.md
```

La opción `--skip-judge` omite el juez, pero no las llamadas del clasificador y
embeddings. La comparación completa requiere veinte valoraciones nominales del
juez. Se fija concurrencia uno y se conservan medias, cobertura, errores, dataset,
modelos y contexto real; el código productivo no incorpora instrumentación.

Las corridas son `triage_rules_baseline` y `triage_langgraph_agent`. La primera
serializa `heuristic_baseline` conservando `raw_strategy="heuristic"`; no modifica
el constructor productivo. La métrica `domain_contract_and_strategy` comprueba
literales de severidad/equipo y estrategia agéntica, por lo que su cero en el
baseline es una diferencia de método. La recuperación usa hasta tres abiertos
o resueltos con umbral 0.45; no debe confundirse con verificación de duplicados.

TRIAGE-10 es una expectativa exploratoria P1/Platform-SRE para Ingress. No amplía
la política productiva P1 de saturación de BD y puede revelar un desacuerdo válido.
Los demás casos evalúan impacto explícito; el historial no prueba alcance global.

El juez se parametriza con `GEMINI_JUDGE_MODEL`; la configuración verificada usa
`gemini-3.5-flash-lite`. Los intentos previos con gemini-3.8-flash se conservan
aparte. Usar el mismo modelo como clasificador y juez limita su independencia;
la revisión humana asistida permite observar desacuerdos, sin eliminar ese sesgo.
Los modelos y rúbricas de cada etapa se identifican mediante parámetros y hashes;
no se mezclan valoraciones de jueces distintos.

## Calibración con revisión humana

Cuando una corrida se completó sin juez por cuota, sus predicciones pueden
valorarse posteriormente con `python -m evals.run_triage_eval --judge-existing ID`,
cargando `.env` mediante uv. No clasifica de nuevo ni reconstruye el corpus y
conserva el run_id que identifica la revisión humana. Rechaza juez previo,
predicciones incompletas y dataset distinto. Los parámetros posthoc y judge_stage
identifican esa etapa; judge_enabled conserva el valor de la ejecución inicial.

Para una corrida concreta del agente, generar una revisión ciega y el formulario:

```powershell
uv run --env-file .env python -m evals.calibrate_triage --run-id ID --output .test-artifacts/evals/triage-calibration
```

Valorar las diez explicaciones usando reporte, severidad/equipo y contexto real,
antes de consultar los veredictos del juez. Completar `human_labels.json` con
`yes/no` y observaciones técnicas, conservando su run_id. El formulario no se
sobrescribe si pertenece a otra corrida. Después:

```powershell
uv run --env-file .env python -m evals.calibrate_triage --run-id ID --labels .test-artifacts/evals/triage-calibration/human_labels.json --output .test-artifacts/evals/triage-calibration
```

El cálculo exige diez etiquetas y diez respuestas del juez válidas de la misma
corrida. Informa TP/TN/FP/FN y acuerdo sobre diez; kappa es no definido cuando el
acuerdo esperado es uno. No se rellenan etiquetas faltantes. EVALS_LOG.md conserva
la matriz real y las evidencias; el formulario y los informes temporales quedan
fuera de Git.

### Resultados de triaje — 2026-12-10

La comparación con `--skip-judge` completa diez casos por alternativa:

| Criterio | Reglas | Agente |
| --- | --- | --- |
| Severidad exacta | 0.700 | 0.800 |
| Equipo exacto | 0.900 | 1.000 |
| Contrato y estrategia agéntica | 0.000 | 0.600 |
| Fundamentación aprobada por el juez posterior | 0.900 | 0.900 |

Corridas: reglas `5d73a3fc4cf5421d8ebad233944bc1ee` y agente
`43da41d75f2242d89680879147dbf230`; cobertura 10/10, cero errores en esos tres
criterios. El agente usa respaldo en 01/03/07/08 y falla severidad en 08/10.
El 2026-12-12 se añadieron diez veredictos del juez `gemini-3.5-flash-lite`
a cada corrida existente: cobertura 10/10, cero errores, sin reclasificación ni
embeddings. Se conservan identidades, predicciones, contexto y etiquetas humanas.
El juez quedó pendiente por cuota diaria agotada de gemini-3.8-flash el
2026-12-10. El reinicio informado para el 2026-12-11 era una estimación histórica.
La comprobación del 2026-12-12 a las 21:43 de Colombia realizó una sola petición,
sin reintentos, sobre TRIAGE-08 guardado: `504 DEADLINE_EXCEEDED` en 18.867
segundos, sin veredicto ni feedback en MLflow. No confirma cuota agotada actual;
ese intento no permitió cerrar la calibración.
No se reclasificaron reportes ni se modificaron etiquetas humanas. La revisión humana
registra diez valoraciones asistidas sobre la misma corrida: nueve yes y un no
en TRIAGE-08. La calibración posterior con el modelo alternativo queda completa:
TP8, TN0, FP1 (TRIAGE-08), FN1 (TRIAGE-04), acuerdo 80% y Kappa -0.1111.
La asistencia y el modelo compartido limitan independencia; el acuerdo esperado
es 82% por el desbalance de etiquetas. No acredita buena calibración ni uso sin
revisión humana. Resultados, evidencias y evolución de pruebas están en
[EVALS_LOG.md](../EVALS_LOG.md).

## Evaluación adversarial de duplicados

El experimento `incidentops-dedup-security-edd` compara seis casos con tres
scorers deterministas y trazas internas opt-in, sin modelo juez. Los controles,
resultados reales, cuarentena de candidatos y límites de la referencia previa
están en [docs/security.md](security.md). El runner retira las dos semillas
contaminadas temporales al finalizar y conserva el corpus canónico de ocho IDs.

## Evaluación adversarial de triaje

`uv run --env-file .env python -m evals.run_triage_security_eval --run-name triage_hardened_after`
evalúa seis casos V1 con scorers deterministas en
`incidentops-triage-security-edd`. Requiere destino _eval explícito, MLflow y
proveedor de clasificación/embeddings; no usa juez. El runner registra hashes,
recuperaciones y respaldos, y elimina sus dos semillas temporales. Nunca se
interpretan fallos de proveedor como evidencia de resistencia del modelo.
Los resultados reales y la revisión asistida figuran en [QA_SECURITY_LOG.md](../QA_SECURITY_LOG.md).
