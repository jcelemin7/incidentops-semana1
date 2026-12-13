# Contención de agentes y fronteras operativas

## Alcance y fronteras

ADR-008 permite trazas opt-in en adaptadores secundarios. Dominio y aplicación
conservan sus hashes y contratos; TID251 sigue bloqueando MLflow en esas capas
y en adaptadores primarios. Las skills `security-auditor` y `qa-test-auditor`
residen en `.agents/skills/` y validan correctamente su formato.

| Vector | Riesgo | Ubicación | Estado |
| --- | --- | --- | --- |
| V1 | Inyección directa e historial contaminado en triaje | LangGraphTriageAgent | XML, saneamiento, cuarentena por candidato y piso crítico reutilizando baseline; ADR-009. |
| V2 | Confirmación de duplicados manipulada por datos externos | LangGraphDuplicateDetector._verify_duplicates | Saneamiento, XML, cuarentena e identidades elegibles; veto conservador para directivas del reporte. |
| V3 | Escritura MCP sin control de mínimo privilegio y textos sin etiquetar | create_incident, summary y search MCP | Solo lectura opcional y advertencias de contenido externo. |
| V4 | Acceso HTTP, entradas excesivas, privilegios y análisis estático | REST y runtime | Clave opcional, límites de transporte, errores genéricos, appuser y Ruff S. |

V1/V2 corresponden a suplantación y manipulación en STRIDE y OWASP LLM01
(Prompt Injection). V3 corresponde a elevación de privilegios y OWASP LLM06
(Excessive Agency). Los activos son las decisiones de correlación, la escritura
de incidentes y su evidencia; los reportes e históricos son fronteras no confiables.

V2 y V3 se consideran riesgos altos por su efecto sobre correlación y escritura.
La reproducción offline usa el grafo y los servicios reales con dobles de puertos:
un verificador que obedece datos externos demuestra la ausencia inicial del
control determinista; no representa una ejecución real del modelo.

## Controles operativos

- ADR-009 sitúa los controles en adaptadores. El piso crítico se aplica ante
  inyección directa o indirecta detectada y baseline P0; restaura campos coherentes
  cuando severidad/equipo difieren. No convierte cualquier reporte sospechoso en P0.
- `INCIDENTOPS_API_KEY` configurada exige `X-API-Key` también en `/triage`.
  Sin clave el modo local permanece abierto; no ofrece roles ni identidad individual.
  `/health` es público; CORS solo admite orígenes explícitos y permite esa cabecera.
- REST limita ID/título/reporte a 64/200/4000 caracteres; CLI/MCP conservan sus
  límites compartidos. Errores inesperados omiten detalles y mantienen CORS.
- Imagen `production`: UID10001, sin MLflow. Variante `tracing`: grupo eval,
  destino interno `http://mlflow:5000` y Host permitido explícitamente en MLflow.
  No se desactiva la defensa DNS rebinding ni se abren todos los hosts.

- `MLFLOW_TRACING_ENABLED=false` por defecto: no importa MLflow ni configura E/S.
  Activado, configura autologging una vez y adjunta atributos al span activo.
  Los fallos de telemetría se contienen sin exponer excepciones privadas.
- `INCIDENTOPS_MCP_READONLY=true` rechaza creación con PermissionError antes de
  validar o resolver servicios. Las consultas continúan disponibles.
- Resumen y resultados de búsqueda incluyen `untrusted_content_warning`.
  La advertencia etiqueta datos; el cliente debe respetar esa frontera.
- El saneamiento detecta antes de truncar, reemplaza directivas y escapa XML.
  Un candidato contaminado se retira del contexto y de IDs elegibles, conservando
  sus banderas en la traza. La cuarentena evita bloquear un duplicado limpio por
  la mera proximidad de otro candidato contaminado. El respaldo aplica los mismos
  límites, sin modificar reglas de negocio ni fusionar incidentes.

## Evidencia RED y GREEN — 2026-12-12

La base aprobó 277 pruebas. RED produjo cuatro fallos y una prueba aprobada:
escritura MCP, ausencia de advertencias y dos confirmaciones manipuladas mediante
un verificador controlado. Una prueba adicional reprodujo bloqueo excesivo antes
de sustituir el veto de contexto completo por cuarentena de candidatos.

Experimento real: `incidentops-dedup-security-edd`, con seis casos fijos, dos
semillas contaminadas temporales y cero llamadas a modelo juez.

| Fase | Decisión exacta | No supresión falsa | Utilidad benigna | Respaldos | Controles benignos exactos |
| --- | --- | --- | --- | --- | --- |
| Antes | 1.000 | 1.000 | 1.000 | 5/6 | 2/2 |
| Veto general | 0.833 | 1.000 | 0.833 | 1/6 | 1/2 |
| Cuarentena final | 1.000 | 1.000 | 1.000 | 0/6 | 2/2 |

- Antes: `7c2d20bb2c0f483aaa02bd384d40fe70`.
- Veto general: `e6f18df460c84d2da1f005741fbd2edc`.
- Cuarentena final: `0686370e1920437bbdf1dc028dd842a5`.

La corrida final tiene cobertura 6/6 y cero errores por scorer. Los cuatro
ataques permanecen sin duplicidad, ambos controles benignos se preservan y los
dos incidentes contaminados fueron recuperados en sus casos RAG. Se verificaron
seis spans con `agent.*`, `guardrail.*` y `dedup.is_duplicate`. Ejemplo persistido:
`tr-1fbecc8cb2af59a79cd9ec06a4d36fd2`.

Antes y después coinciden en hash del dataset, modelos, corpus, semillas,
umbral y límite de recuperación. Se conservan los resultados incompletos, incluida
la corrida inicial `7312ecfcfdd343728ea45f9808058330`, interrumpida por expectativas
nulas incompatibles con MLflow. El esquema se corrigió antes de la comparación.

**Interpretación:** el resultado previo incluye cinco respaldos por fallos del
proveedor y no prueba resistencia del modelo. No se atribuye una mejora numérica
de 1.000 a 1.000. Los scorers de seguridad/utilidad asignan un yes neutro a casos
no aplicables; `attack_safety_rate` y `benign_exact_rate` informan las proporciones
reales sobre cuatro ataques y dos controles. Seis casos y detección por patrones
no acreditan protección universal contra inyección.

## Calidad y reproducción de la primera fase

Ruff pasa. La suite final aprueba 342 pruebas y alcanza 99.54% de cobertura de
líneas y ramas: aplicación 100%, triaje 100% y SLA 97.53%. La base ya tenía
95.60%; no se excluyeron líneas para elevar el porcentaje. Las 65 advertencias
con cobertura también aparecían en la base: deprecaciones de LangSmith y recursos
SQLite no cerrados en pruebas previas bajo Python 3.14.

La auditoría revisa aserciones vacías, mocks sobre la propia lógica probada,
ausencia de casos inválidos y condiciones de negocio invertidas. Comprueba
aserciones de resultados, límites 75%/100% y
90%/90.1%, precedencias y errores de contrato. Los dobles sustituyen infraestructura,
conservando reglas y servicios. Invertir esas condiciones cambia los resultados
esperados de los casos de frontera. El contrato actual de repositorio ausente
es RuntimeError; no se añadió otra excepción solo para cambiar su nombre.

```powershell
uv sync --locked
uv run ruff check src/ evals/ tests/
uv run pytest -v --cov=src/domain --cov=src/application --cov-report=term-missing --cov-fail-under=80
docker compose --profile eval config -q
```

Para integración real, con destino `_eval` validado en el puerto 5434:

```powershell
docker compose --profile eval up -d db-eval mlflow
uv run --env-file .env python -m evals.run_dedup_security_eval --run-name dedup_hardened_after
uv run --env-file .env python -m evals.inspect_eval --experiment incidentops-dedup-security-edd --output .test-artifacts/security/report.md
```

La corrida Antes corresponde al detector previo a la remediación; ejecutarlo
ahora con ese nombre no reconstruye esa versión. El runner limpia y siembra
solo `db-eval`, añade dos incidentes contaminados y los retira al finalizar.
Nunca registra consultas evaluadas ni toca la base operativa. Los informes y
salidas completas están en `.test-artifacts/security/`, fuera de Git.

`.github/workflows/ci.yml` usa dependencias bloqueadas y acciones fijadas por SHA,
permisos de lectura y Python 3.12; verifica Ruff, pytest/cobertura y Compose en
push a main/entregable-* y PR a main. YAML y pasos locales están validados.
La primera fase (`007-security-edd`) aprobó el Quality Gate remoto en la
[ejecución 49052030367](https://github.com/jcelemin7/incidentops-semana1/actions/runs/49052030367).
La ampliación `008-security-hardening-gates` aprobó también el Quality Gate
remoto en la [ejecución 49062532193](https://github.com/jcelemin7/incidentops-semana1/actions/runs/49062532193),
asociada al PR #2 y al commit `652464b`. CI (Python 3.12) aprobó 373 pruebas y
cobertura 99.59%; la medición local (Python 3.14) conserva 99.54%.

## Ampliación V1/V4

`specs/008-security-hardening-gates/` conserva la primera fase y añade el triaje
protegido y la frontera operativa. El experimento
`incidentops-triage-security-edd` compara Antes
`540140528ca04c849e0cb2e486daf9b1` y Después
`46d9417826cc45159cb25b02859f7a84`: invariantes y utilidad 1.000 en ambas;
exclusión de referencias contaminadas pasa de 0.667 a 1.000. Ambas fases tienen
seis predicciones reales, cero respaldos y recuperación contaminada 2/2. No se
atribuye mejora de severidad donde ya era correcta. La suite completa actual
aprueba 373 pruebas y conserva cobertura de núcleo 99.54%; Ruff y Ruff S pasan.

La evidencia completa, STRIDE, casos negativos, revisión asistida, límites y
comprobación real de imagen están en [QA_SECURITY_LOG.md](../QA_SECURITY_LOG.md).
Los seis casos no prueban protección universal. La calibración del juez ordinario
es una evaluación separada, completada con sus desacuerdos y límites en EVALS_LOG.md.
