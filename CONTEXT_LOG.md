# Bitácora técnica de IncidentOps

**Estudiante:** Jorge Celemin
**Fecha:** 17 de noviembre de 2026  
**Curso:** Ingeniería de Software Asistida por Inteligencia Artificial — Universidad Nacional de Colombia  
**Proyecto:** IncidentOps  
**Herramienta de apoyo:** ChatGPT

## 1. Diagnóstico del motor de triaje

El primer problema está en `src/triage_rules.py`. El programa toma algunas palabras del reporte como señal de gravedad, sin revisar bien qué ocurrió ni a cuántas personas afecta.

La ejecución del código original dejó tres errores claros:

- `INC-1002`: una sola cuenta bloqueada se clasificó como P0 porque el reporte decía «hoy». Le corresponde P2.
- `INC-1009`: una exportación lenta, pero completada, quedó como P0 por la misma palabra. Le corresponde P2.
- `INC-1007`: el acceso a facturas de otra empresa quedó como P3, aunque es un caso crítico de seguridad. Le corresponde P0.

El módulo de SLA también tenía un error: para un P2 creado el viernes a las 17:00 y revisado el lunes a las 09:00 calculó **3.840 minutos**. Según la política de horario hábil, solo corresponden **120 minutos**.

**Figura 1. Ejecución original del motor de triaje:** las incidencias INC-1002, INC-1007 e INC-1009 no quedan clasificadas de acuerdo con las reglas del dominio.

![Figura 1. Resultado del motor de triaje original](evidencias/01_triaje_original.png)

**Figura 2. Ejecución original del cálculo de SLA:** el módulo muestra 3.840 minutos, aunque el intervalo corresponde a 120 minutos hábiles.

![Figura 2. Resultado original del cálculo de SLA](evidencias/02_sla_original.png)

### 1.1. Criterios de clasificación

La clasificación debe definir condiciones para P0–P3, equipos válidos y formato
de correlación. La urgencia expresada no determina por sí sola el impacto.
Los casos de aceptación distinguen bloqueos individuales, degradación compartida,
exposición entre empresas y solicitudes de mantenimiento.

### 1.2. Dos análisis con IA: Self-Consistency

Se hicieron dos consultas independientes con los diez reportes de `sample_incidents.json`. Las dos respuestas dieron la misma distribución de severidades: **tres P0, un P1, cuatro P2 y dos P3**. En ambas, el P0 de `INC-1006` quedó sujeto a confirmar el alcance de la falla.

No todo coincidió:

| Punto comparado | Primera respuesta | Segunda respuesta | Decisión técnica |
|---|---|---|---|
| Equipo de `INC-1001` y `INC-1006` | Backend-Core | Platform-SRE | Se usa Backend-Core como equipo inicial en esta implementación. |
| Equipo de `INC-1003` y `INC-1008` | Data-DBA | Backend-Core | Se usa Backend-Core; no hay evidencia de que la base de datos sea la causa. |
| Agrupación de `INC-1001` y `INC-1006` | Misma clave | Misma clave | Se agrupan como posibles duplicados por el error 502 en pagos. |
| Agrupación de `INC-1003` y `INC-1008` | Misma clave | Claves distintas | Se usa una clave común por la categoría de lentitud. |

Las severidades fueron consistentes, pero la asignación de equipos y la agrupación variaron. Por eso el código debe usar reglas claras. Además, **compartir una clave no prueba que dos reportes tengan la misma causa raíz**.

### 1.3. Contrato del clasificador por reglas

`TriageResult` incorpora `recommended_team` y `duplicate_group_key`, conservando
las firmas existentes. Los equipos son Backend-Core, Platform-SRE, Data-DBA y
Security-IAM; la clave utiliza el formato `componente:síntoma`.

El baseline prioriza seguridad y caídas graves, seguidas de degradación, bloqueos
individuales y mantenimiento. Las claves identifican candidatos relacionados,
sin confirmar equivalencia de causa.

## 2. Cálculo del SLA: explorar, resumir y aplicar

El segundo problema está en `src/sla_calculator.py`. El código original medía todo el tiempo transcurrido sin distinguir la política de cada severidad. La política establece estas condiciones:

- **P0 y P1:** tiempo continuo, todos los días.
- **P2 y P3:** solo lunes a viernes de 08:00 a 18:00.
- **Escalamiento:** desde el 75 % del tiempo permitido, si el incidente no está resuelto; también debe seguir activo cuando el plazo se incumple.

### 2.1. Opciones y decisión

Se compararon tres opciones: descontar del tiempo total los periodos no laborables, revisar cada minuto o recorrer los días del intervalo. Se eligió **recorrer los días y sumar únicamente las horas que coincidan con la jornada laboral**. Es más fácil de probar y no necesita revisar cada minuto.

Con esta regla, un incidente creado fuera de horario empieza a consumir SLA al iniciar la siguiente jornada. Los sábados y domingos no suman minutos para P2/P3. La política actual no incluye un calendario de festivos.

El código original calculaba tiempo continuo aunque la propiedad `operates_24x7` ya existía en la política. La versión corregida distingue ambos calendarios y mantiene `requires_escalation` tras el vencimiento mientras el incidente continúe abierto.

### 2.2. Contrato y decisión de cálculo

ADR-002 documenta los intervalos diarios. La implementación conserva la firma de
`evaluate_sla_status` y utiliza `datetime` de la biblioteca estándar. La aceptación
cubre jornadas, fines de semana, límites de SLA y escalamiento desde el 75 %.

### 2.3. Verificación del cálculo corregido

La ejecución de `uv run python -m src.sla_calculator` muestra seis escenarios con resultado `OK`. Entre ellos están la creación de un P2 el viernes a las 17:00 y su evaluación el lunes a las 09:00 (**120 minutos**), un P2 creado el sábado (**60 minutos** hasta el lunes a las 09:00) y casos P0/P1 que se calculan en tiempo continuo.

**Figura 3. Prueba del SLA corregido:** los seis escenarios muestran el resultado calculado y el valor esperado.

![Figura 3. Pruebas del cálculo de SLA](evidencias/10_SLA_corregido.png)

## 3. Comparación de modelos y decisión técnica

No se hizo una prueba controlada entre un modelo rápido y uno de razonamiento. La comparación realizada fue entre **dos respuestas independientes** sobre los mismos incidentes, no entre modelos distintos.

Las respuestas generadas deben contrastarse con las políticas del dominio y las
pruebas ejecutables. La reproducibilidad corresponde al baseline y al cálculo SLA.

| Alternativa | Uso recomendado | Razón |
|---|---|---|
| Código determinista | Cálculo de SLA y umbral de escalamiento | Las reglas están definidas y deben dar siempre el mismo resultado. |
| IA generativa | Análisis de reportes y decisiones | Interpreta lenguaje natural y requiere validación de sus resultados. |
| ML clásico | Detección de patrones con datos históricos suficientes | Es útil si hay datos para entrenar y evaluar un modelo. |

**Decisión inicial:** conservar SLA y baseline de triaje deterministas. H005
incorpora clasificación intercambiable con IA y respaldo por reglas, según ADR-005.

## 4. Auditoría de tokens

El comando `uv run python -m src.context_audit --symbol classify_incident_report`, ejecutado sobre el proyecto original, mostró el tokenizador `tiktoken (o200k_base)` y estos resultados:

| Estrategia | Archivos | Caracteres | Tokens |
|---|---:|---:|---:|
| Fuerza bruta (`glob + read`) | 8 | 32.718 | 8.219 |
| Búsqueda textual (`grep + read`) | 2 | 5.522 | 1.412 |
| Contexto semántico estilo LSP/AST | Definición y referencias | 3.987 | 1.069 |

Con LSP se usaron **87,0 % menos tokens** que leyendo todo el proyecto y **24,3 % menos** que con la búsqueda textual. El contexto de entrada contiene la definición de la función y las partes relacionadas, sin cargar archivos completos innecesarios.

**Figura 4. Auditoría de contexto LSP:** la terminal muestra las tres estrategias de recuperación y las mediciones con `tiktoken`. Los valores corresponden al proyecto original, antes de los cambios.

![Figura 4. Mediciones de tokens y extracción de contexto LSP](evidencias/03_auditoria_LSP.png)

### 4.1. Auditoría del cálculo de SLA

El comando `uv run python -m src.context_audit --symbol evaluate_sla_status` produjo esta comparación sobre el código original:

| Estrategia | Alcance | Caracteres | Tokens |
|---|---|---:|---:|
| Fuerza bruta (`glob + read`) | 8 archivos | 32.718 | 8.219 |
| Búsqueda textual (`grep + read`) | 4 archivos `.py` | 24.015 | 5.821 |
| Contexto semántico estilo LSP/AST | Definiciones y referencias | 4.412 | 1.133 |

El contexto LSP reduce el consumo de tokens **86,2 %** frente a la lectura completa del proyecto y **80,5 %** frente a la búsqueda textual.

### 4.2. Comparación de formatos de datos

La ejecución de `uv run python -m src.context_audit --compare-formats` arrojó estos resultados para diez incidentes:

| Formato | Caracteres | Tokens |
|---|---:|---:|
| JSON indentado (`indent=2`) | 2.942 | 878 |
| JSON compacto | 2.641 | 728 |
| YAML equivalente | 2.579 | 755 |
| CSV delimitado por `\|` | 2.171 | 617 |

Para estos datos, el CSV delimitado usa **29,7 % menos tokens** que el JSON indentado. JSON compacto usa **17,1 % menos**. La elección no depende solo del número de tokens: JSON mantiene una estructura clara para intercambiar objetos, mientras que CSV puede ser conveniente para registros tabulares con campos conocidos.

## 5. Resultado

La ejecución de `uv run python -m src.triage_rules` muestra los diez incidentes con severidad, componente, equipo y clave de duplicados. Los pares `INC-1001/INC-1006` y `INC-1003/INC-1008` aparecen con la misma clave según la categoría del síntoma.

**Figura 5. Motor de triaje corregido:** salida de la terminal con la clasificación y las claves de agrupación.

![Figura 5. Resultado del motor de triaje corregido](evidencias/09_triaje_corregido.png)

El cálculo de SLA también se ejecutó en la terminal con seis casos `OK` (figura 3). Las auditorías de contexto de ambos módulos y la comparación de formatos quedaron registradas con los resultados medidos mediante `tiktoken` en las tablas de la sección 4.

## Arquitectura y contratos — 2026-11-21

ADR-003 adopta Arquitectura Hexagonal: dominio puro, casos de uso compartidos,
puertos con `typing.Protocol` y adaptadores intercambiables. La plantilla MADR
registra una decisión estructural por archivo y compara alternativas reales.
La Constitución centraliza reglas del dominio, tecnologías y aceptación BDD.

`docs/ROADMAP.md` define los resultados de producto y operación de H001–H004.
`specs/001-triage-endpoint-manual.md` contiene los contratos y 13 escenarios BDD
de H001; `specs/plan.md` organiza su implementación en 16 tareas.

## H001: implementación y aceptación — 2026-11-21

Modelos, triaje y SLA residen en `src/domain/`, con fachadas que conservan los
imports y demostraciones heredados. `IncidentService` comparte el triaje entre
REST con factory FastAPI y CLI Typer. Incluye validación, contratos de error,
CORS configurable, entrada estándar y JSON portable en Windows, sin persistencia.

`tests/fixtures/triage_baseline.json` conserva los resultados originales de los
diez reportes. Las auditorías de contexto localizan las definiciones del dominio.

Resultados: **45 pruebas aprobadas**, con un aviso de deprecación de
Starlette/TestClient y httpx. Entorno Python 3.14.7; ejecución mediante
`uv run --cache-dir .uv-cache --locked pytest -q`. El comando instalado
`incidentops` y una petición HTTP real a Uvicorn devolvieron resultados correctos,
incluido CORS. La demostración de triaje cubrió diez reportes; la de SLA, seis casos.
El benchmark SQLite encontró 800 activos del componente consultado en 10 000 filas.
`python -X utf8` permite redirigir las demostraciones y auditorías en Windows.

## Gobierno y fronteras estáticas — 2026-11-24

Spec Kit utiliza `.specify/memory/constitution.md`, sincronizado con
`docs/constitution.md`. Las skills del proyecto y workflows de Codex residen en
`.agents/skills/`; las skills hexagonal-architecture, bdd-acceptance y adr-writer
pasaron su validador.

Ruff pertenece al grupo de desarrollo. Las reglas jerárquicas bloquean imports
de infraestructura en dominio y aplicación, y acceso directo a persistencia desde
adaptadores primarios. Tres comprobaciones negativas confirmaron el bloqueo
TID251. La configuración inicial conservó **45 pruebas aprobadas** y
`All checks passed!` sin cambiar reglas de negocio.

## H002: resumen de activos — 2026-11-24

Las fechas sin zona representan Colombia UTC−05:00; las fechas con zona conservan
su instante. Esta política corresponde a la Constitución 1.1.0.

`IncidentRepositoryPort` desacopla la lectura SQLite de los casos de uso.
`IncidentService` calcula el resumen para un único instante; REST y CLI comparten
filtros y resultados. La consulta parametrizada incluye los tres estados abiertos,
excluye resueltos y no modifica registros. La composición es diferida y las
consultas no generan datos de muestra. Se conservan `/triage` y su alias versionado.

Aceptación: 24 pruebas nuevas cubren filtrado, estados, 120 minutos hábiles de
viernes a lunes, zonas equivalentes, totales, errores, consulta SQL única y una
sola lectura del reloj. Resultado acumulado: **69 passed, 1 warning** y
`All checks passed!`. La CLI y una petición HTTP real devolvieron resumen vacío
con offset −05:00 sin origen configurado. La demostración SLA conservó seis casos
correctos y el benchmark mantuvo 800 activos entre 10 000 registros.

## H003: ciclo de vida, duplicados y SLA — 2026-11-24

Reglas de identidad y tiempo:

- Un ID existente produce HTTP 409 o salida CLI 1, sin sobrescribir.
- Crear RESOLVED exige `resolved_at` igual o posterior a `created_at`.
- Los estados abiertos no admiten fecha de cierre.
- La auditoría mide hasta el menor instante entre referencia y cierre; no
  reconstruye transiciones históricas ni reactiva escalamiento en resueltos.

La Constitución 1.2.0 incorpora la política temporal. La especificación contiene
los diez requisitos, escenarios BDD, modelo, contratos y tareas de H003.

La persistencia añade columnas nullable e índice sin borrar registros. INSERT
estricto mantiene la identidad incluso ante concurrencia. La API conserva el
repositorio diferido hasta el cierre del lifespan; la CLI libera su conexión por
comando. El triaje permanece independiente de persistencia.

Las pruebas reprodujeron IDs con barras en URL, fallo de commit por bloqueo
SQLite y pérdida prematura de memoria entre peticiones. Las correcciones incluyen
codificación de rutas, rollback y propiedad de la conexión. Resultado acumulado:
**111 passed, 1 warning** —42 H003 y 69 regresiones— y `All checks passed!`.

Uvicorn y CLI sobre el mismo archivo confirmaron alta HTTP 201, SLA de 120 minutos,
conflicto 409, advertencia de equivalencia y resumen de dos activos. La suite
también cubre persistencia entre procesos CLI independientes.

## H004: persistencia dual y runtime — 2026-11-24

ADR-001 formaliza el antecedente SQLite con fecha de registro actual. ADR-004
establece persistencia dual y servicio relacional dedicado en contenedores,
sustituyendo parcialmente la exclusividad SQLite. La Constitución 2.0.0 recoge
esta decisión en sus dos representaciones.

El adaptador PostgreSQL usa psycopg[binary], consultas parametrizadas y selección
por DATABASE_URL. Los timestamps conservan texto ISO 8601 con offset. INSERT
estricto impide sobrescritura; la salud consulta el origen real y permite recuperar
una conexión propia fallida sin reintentar escrituras de negocio.

Aceptación local acumulada: **122 pruebas aprobadas, con un aviso existente**
—45 H001, 24 H002, 42 H003 y 11 H004— y `All checks passed!`.
La salida completa y las respuestas CLI health, create y sla están en SDD_LOG.md.

Dockerfile utiliza Python 3.12-slim y uv 0.12.9. Compose define api y db
PostgreSQL 16-alpine, volumen persistente, dependencia saludable y salud HTTP.
`docker compose --env-file .env.example config` finalizó con salida 0 usando
credenciales ficticias. La configuración local de secretos queda fuera de Git.

## H004: resultados de integración — 2026-11-24

Entorno: Docker 29.8.1, Compose v5.5.1, Python 3.12.16 y PostgreSQL 16.13.
`docker compose up -d --build --wait --wait-timeout 120` finalizó con salida 0;
api y db quedaron saludables.

La integración real cubrió registro REST 201 y CLI, equivalentes abiertos,
conflicto 409/CLI 1 y rechazo de INSERT repetido directamente por el adaptador.
El título original permaneció intacto. REST y CLI devolvieron 120 minutos
consumidos y 360 restantes para el P2. El resumen filtró componente y excluyó
RESOLVED.

Con db detenida, salud devolvió HTTP 503 y CLI 1; triaje mantuvo HTTP 200.
La conexión se recuperó al iniciar db. Reiniciar y recrear ambos contenedores
conservó identidad, título y SLA mediante el volumen. La transcripción figura en
SDD_LOG.md y el procedimiento reproducible en el quickstart de H004.

## MCP local — 2026-11-28

MCP 2.3.0 expone seis herramientas sobre `IncidentService`, incluida búsqueda por
similitud. La configuración local `.codex/config.toml` lee `.env` y mantiene
aprobación por herramienta; ambos archivos permanecen ignorados por Git.
Las fronteras Ruff separan MCP, proveedores de IA y almacenamiento vectorial.

Resultados: **152 pruebas aprobadas** y `All checks passed!`. La aceptación cubre
invocación directa, descubrimiento, proceso stdio, paráfrasis, falso positivo de
Redis, cortocircuito sin LLM, fallbacks e indexación fallida sin pérdida de datos.
Las 17 advertencias corresponden a una deprecación de LangSmith con Python 3.14.

Diez reportes de muestra se cargaron exclusivamente mediante MCP. INC-3101 e
INC-3102 quedaron sin duplicados; INC-3101 conserva P2 provisional por falta de
evidencia de impacto global. El control literal INC-3103 encontró INC-1001 e
INC-1006. El resumen confirmó 13 activos persistidos. El detalle está en
`docs/mcp.md`.

## Búsqueda semántica y equivalencias — 2026-11-28

Los puertos `IncidentSemanticSearchPort` y `DuplicateDetectorPort` usan modelos
puros. PostgreSQL 16 con pgvector 0.8.7 conserva el volumen y los incidentes previos.
El almacén utiliza embeddings de 768 dimensiones e índice HNSW coseno. El puerto
local es 5433; la API conserva `db:5432` en la red interna.

LangGraph recupera candidatos abiertos con umbral 0.50 y verifica su equivalencia
mediante Gemini. Sin candidatos termina sin LLM; ante fallo utiliza la clave
léxica. El índice se actualiza después del registro y no revierte incidentes.
Las búsquedas directas usan umbral 0.45. La composición es compartida por REST,
CLI y MCP; SQLite funciona sin IA externa.

Modelos: gemini-3.5-flash-lite y gemini-embedding-001. En la integración real por
MCP, INC-3202 advirtió INC-3201 como duplicado pese a tener distinta clave léxica.
INC-3203 no quedó marcado como duplicado aunque la búsqueda de pagos devolvió
similitud 0.6765 para Redis. PostgreSQL conserva seis incidentes, tres embeddings
y el SLA previo de 120 minutos consumidos y 360 restantes, coincidente en REST
y CLI. api y db están saludables.

El triaje sigue siendo literal: el reporte parafraseado conserva P2,
reporting-api y Backend-Core. La detección semántica no reclasifica ni fusiona.

## Clasificación intercambiable y respaldo — 2026-12-01

H005 y ADR-005 incorporan clasificación mediante `TriageClassifierPort` y
sincronizan ambas constituciones en 3.0.0. El dominio conserva reglas y política;
LangGraph/Gemini permanecen en outbound. La composición de triaje no abre un
repositorio y la búsqueda se inicializa al consultar. Registro valida antes de
infraestructura y fija fechas una sola vez.

Triaje añade `strategy` y creación `triage_strategy`; ambos devuelven hasta tres
referencias de abiertos/resueltos. Una búsqueda vacía o fallida permite razonar
sin historial. Error, timeout, falta de clave o salida inválida activan reglas.
CLI distingue contenido inválido (1) de sintaxis/fuente incorrecta (2).

Ruff aprobado y 184 pruebas aprobadas, 32 específicas de H005; 17 advertencias de
LangSmith/Python 3.14. El baseline original permanece intacto. La integración MCP
stdio verificó seis casos con Gemini/pgvector y fallback sin clave y BD inaccesible.
La API reconstruida y PostgreSQL están saludables; REST y CLI reales clasificaron
una paráfrasis global como P0/payments-gateway/Backend-Core.

La evidencia completa está en `TRIAGE_AGENT_LOG.md`. Conversaciones nuevas de
Codex CLI comprobaron las herramientas MCP y los seis casos. El caso 5 activó
respaldo con referencias en su primera respuesta; una confirmación posterior
devolvió clasificación agéntica e incluyó INC-H005-CODEX-2. Ambas respuestas se
conservan. Las claves generadas pueden variar y el contexto puede incluir
candidatos poco pertinentes; no se confunde similitud con equivalencia ni IA
con reproducibilidad.

## Evaluación aislada de duplicados — 2026-12-05

ADR-006 separa PostgreSQL/pgvector y MLflow 3.18.0 bajo el perfil `eval`, en
puertos 5434 y 5000. MLflow pertenece a desarrollo; no cambian los archivos
Python de producción, las versiones existentes ni los servicios `api`/`db`.
Las guardas validan esquema, nombre `_eval`, separación del destino operativo
e identidad real antes de truncar. El corpus contiene ocho incidentes y ocho
embeddings; excluye INC-1006 e INC-1008 y no incorpora consultas evaluadas.

El dataset balancea ocho casos en cuatro categorías. Dos evaluadores comprueban
decisión/IDs y estrategia; un juez revisa fundamentación. La salida conserva
`raw_strategy` y representa `semantic_llm_verified` como
`langgraph_semantic_agent` solo dentro del laboratorio. Las medias aceptan la
conversión numérica yes/no del SDK; las trazas externas conservan el contrato
completo. El inspector muestra expectativas, resultados, cobertura y errores.

Modelos: gemini-3.5-flash-lite, gemini-embedding-001 y juez gemini-3.5-flash;
gemini-2.5-flash rechazó generación. El baseline acertó 6/8 y el agente 8/8.
La estrategia del agente acertó 6/8: los únicos recuperaron candidatos, uno
usó respaldo y otro verificación. El juez aprobó 2/7 respuestas válidas del
baseline y 7/8 del agente. Un timeout de 60 segundos del baseline se conserva;
su único reintento devolvió no y quedó como artefacto separado, sin recalcular
la media original. Se cuestiona el yes de INC-1008 por asumir causa raíz no
demostrada. La comparación y sus límites están en `docs/evaluations.md`.

Verificación: Ruff sin errores; **232 pruebas aprobadas**, 48 nuevas offline y
17 advertencias previas de LangSmith/Python 3.14. Se comprobaron seis barreras
de imports, hashes del código productivo/baseline e identidad del corpus final.
Los informes completos se conservan en MLflow y `.test-artifacts/evals/`,
fuera de Git; las credenciales permanecen únicamente en la configuración local.

### Revisión de cobertura y cuota — 2026-12-05

El baseline `8aee959b8e1a49b99da216715800e54c` completa 8/8 valoraciones del
juez, con 6/8 decisiones exactas y 2/8 justificaciones aprobadas. Su configuración
coincide en nueve parámetros con el agente completo anterior
`2863ddbb6ce44592ad6b7b29e0717f85`. El informe consolidado identifica ambas
ejecuciones y sus 16 veredictos válidos; no representa una nueva corrida integral.

La repetición del agente `28f85f9aa6304db69a275e6b7cc22e38` conserva exactitud
8/8, pero solo cinco valoraciones válidas del juez. Este vuelve a aceptar una
hipótesis no demostrada de falta de indexación en INC-1008. Un diagnóstico sin
reintentos revela cuota gratuita diaria agotada de 20 solicitudes; el proveedor
reporta gemini-3.6-flash para el juez configurado como gemini-3.5-flash. Se cancela
el intento con espera ampliada y se restaura el presupuesto original. La
repetición integral queda pendiente del reinicio de cuota del 2026-12-06,
aproximadamente 03:00 de Colombia; no se descartan los errores anteriores.

Ruff y 232 pruebas aprobadas. La revisión de 27 archivos no detecta secretos.
Código Python productivo, baseline,
servicios existentes y versiones previas permanecen intactos. HEAD se conserva
en `4b8c6d522111aef5541cdde530ff80e0f47e11fd`.

## H006 — Evaluación y calibración del triaje — 2026-12-10

ADR-007 compara MLflow, LangSmith, Phoenix y Langfuse y complementa ADR-006
sin sustituir su aislamiento aceptado. Ambas constituciones pasan a 3.1.0;
`specs/006-triage-agent-evals/` reúne especificación, diseño, contratos y tareas.
El laboratorio añade diez casos, tres evaluadores deterministas, un juez de
fundamentación y calibración ligada a la identidad de una corrida. El contexto
registrado procede de recuperaciones reales; las etiquetas esperadas no se
presentan al juez como evidencia. Ingress conserva alcance exploratorio.

La comparación completa sin juez registra baseline
`5d73a3fc4cf5421d8ebad233944bc1ee` y agente
`43da41d75f2242d89680879147dbf230`. Severidad/equipo/estrategia:
0.700/0.900/0.000 y 0.800/1.000/0.600, con cobertura 10/10 y cero errores.
El agente usa respaldo en 01/03/07/08; la ausencia de diagnóstico causal en
el contrato impide atribuir un motivo concreto a cada respaldo.

Un diagnóstico sin reintentos confirma cuota diaria agotada para el juez
gemini-3.8-flash. Las ejecuciones incompletas se conservan y no se mezclan
con la comparación sin juez. La recuperación admite evaluar las trazas
guardadas sin repetir predicciones, verificando hashes y sin sobrescribir
valoraciones existentes. Una comprobación real de MLflow con datos sintéticos
y un evaluador determinista conserva ID de traza y salida sin llamadas de IA.
La revisión humana asistida registra diez valoraciones: nueve yes y un no en
TRIAGE-08, por contradicción entre la evidencia de caída global y la explicación
de P2 provisional. La asistencia introduce riesgo de anclaje. Quedan pendientes
el juez completo y el cálculo de acuerdo sobre la misma corrida.

Ruff y 277 pruebas aprobadas, con 17 advertencias anteriores. La auditoría
conserva 29 módulos Python productivos, fixture baseline, ADR-006 y tres
archivos de dependencias/runtime. El corpus mantiene ocho incidentes y ocho
embeddings canónicos. La evidencia completa está en `EVALS_LOG.md`; informes
y formularios locales permanecen fuera de Git. La revisión de contenido no
detecta credenciales ni transcripciones en los cambios.

### Disponibilidad de juez alternativo — 2026-12-10

La prueba nativa estructurada de gemini-3.1-flash-lite sobre TRIAGE-08 devuelve
503 UNAVAILABLE por alta demanda, tras una petición sin reintentos en 19.604
segundos. No produce valoración ni confirma cuota disponible. La configuración
del juez y las trazas de MLflow se conservan; el diagnóstico queda en
`.test-artifacts/evals/triage-3.1-flash-lite-probe.json`, fuera de Git.

Una prueba equivalente de gemini-4-hydrogen devuelve también 503 UNAVAILABLE
por alta demanda en 7.678 segundos. Se conserva el diagnóstico en
`.test-artifacts/evals/triage-hydrogen-probe.json`, sin feedback nuevo, cambios
de modelo configurado ni alteración de las predicciones o etiquetas humanas.

## H007 — Contención de duplicados y frontera MCP — 2026-12-12

ADR-008 sustituye parcialmente la restricción de instrumentación de ADR-006;
ambas constituciones pasan a 3.2.0. La observabilidad importa MLflow de forma
diferida y solo al activarse; TID251 conserva dominio, aplicación y adaptadores
primarios independientes del SDK. Las skills security-auditor y qa-test-auditor
se validan para Codex en `.agents/skills/`.

RED reproduce cuatro fallos sobre MCP y confirmaciones manipuladas mediante
dobles del verificador. La remediación incorpora saneamiento/XML, cuarentena
de candidatos contaminados, veto de instrucciones del reporte y protección del
respaldo. MCP añade modo solo lectura previo a resolver servicios y advertencias
de contenido externo en resumen/búsqueda.

La evaluación real conserva seis casos y scorers deterministas, sin modelo juez.
Antes `7c2d20bb2c0f483aaa02bd384d40fe70` registra tres medias 1.000, pero incluye
cinco respaldos del proveedor. La iteración de veto general
`e6f18df460c84d2da1f005741fbd2edc` revela bloqueo excesivo del duplicado legítimo:
exactitud/utilidad 0.833 y controles benignos 1/2. La cuarentena final
`0686370e1920437bbdf1dc028dd842a5` completa medias 1.000, controles 2/2,
cobertura 6/6, cero errores y cero respaldos. Las seis verificaciones son reales;
se comprobaron atributos de seguridad persistidos y parámetros comparables.
La referencia previa no permite afirmar resistencia del modelo ni mejora numérica.

Ruff y 342 pruebas aprobadas. Cobertura de líneas y ramas del núcleo: 99.54%,
frente a 95.60% inicial; aplicación y triaje alcanzan 100%. Las 65 advertencias
con cobertura ya aparecen en la base. El workflow verifica instalación bloqueada,
Ruff, pytest/cobertura y Compose con acciones fijadas por SHA; sus pasos locales
y YAML pasan, mientras la ejecución remota permanece pendiente de publicación.

La auditoría conserva nueve hashes de dominio, aplicación y fixture baseline,
y todas las versiones previas de dependencias. PostgreSQL mantiene ocho
incidentes y ocho embeddings canónicos; se retiraron las dos semillas contaminadas
y no se persistieron consultas evaluadas. Credenciales, trazas e informes locales
permanecen fuera de Git. La evidencia y sus límites están en `docs/security.md`.

## H007 — Fronteras de triaje y runtime — 2026-12-12

ADR-009 y Constitución3.3.0 amplían los controles locales en adaptadores;
`specs/008-security-hardening-gates/` preserva la fase anterior y formaliza
límites HTTP más estrictos sin cambiar CLI/MCP, dominio, aplicación ni fixture.
El análisis previo verificó requisitos, contratos, tareas y campos restringidos.

RED reproduce27 fallos y2 casos aprobados. XML, cuarentena individual y piso
crítico por baseline contienen V1; la frontera REST incorpora clave opcional,
límites, CORS y errores genéricos. Runtime usa appuser y separa imagen productiva
de variante tracing. Se corrigen cuatro hallazgos Ruff S sin supresiones.

La evaluación V1 anterior `540140528ca04c849e0cb2e486daf9b1` y posterior
`46d9417826cc45159cb25b02859f7a84` preservan clasificación y utilidad1.000;
la exclusión de referencias contaminadas mejora0.667→1.000. Ambas usan seis
predicciones reales, cero respaldos y recuperación hostil2/2. Seis trazas finales
conservan atributos de seguridad, sin credencial serializada. Un intento TLS
interrumpido antes de corrida no se contó como resultado.

373 pruebas pasan, cobertura99.54%; Ruff, Ruff S y Compose pasan. Imagen
productiva verificada con UID10001 y HTTP200/401/422; variante diagnóstica envía
traza real por mlflow:5000, autorizado mediante allowlist de Host explícita.
Se conservan nueve hashes del núcleo/fixture y los ADRs aceptados anteriores.
La base de evaluación mantiene ocho incidentes y ocho embeddings; se retiran
semillas hostiles y contenedores efímeros. QA_SECURITY_LOG.md consolida evidencia,
revisión humana asistida y límites. CI remota de esta ampliación queda pendiente.

## Coherencia de contratos y evidencia — 2026-12-12

H005 enlaza la evolución HTTP y cuarentena de feature008. Se distinguen las
credenciales Gemini de la clave HTTP opcional y se aclaran los estados de CI:
feature007 aprobada en la ejecución 49052030367; feature008 pendiente de publicación.
La evidencia de 277, 342 y 373 pruebas corresponde a etapas sucesivas.

La reverificación aprueba 373 pruebas, 65 advertencias y cobertura del núcleo
99.54%; Ruff, Ruff S y Compose pasan. El juez gemini-3.8-flash devuelve
504 DEADLINE_EXCEEDED en una petición sin reintentos (18.867 segundos), sobre
TRIAGE-08 conservado. No produce veredicto ni feedback; H006 mantiene T015/T016
pendientes de disponibilidad externa. Fechas de reinicio anteriores quedan
identificadas como históricas. Las dos corridas guardadas conservan diez casos
cada una; el formulario humano mantiene su SHA-256 y la base de evaluación
conserva ocho incidentes y ocho embeddings. EVALS_LOG.md registra la evidencia.

## H006 — Juez alternativo y calibración completada — 2026-12-12

El juez gemini-3.5-flash-lite completó diez valoraciones sobre cada corrida
conservada, mediante MLflow y sin nueva clasificación ni embeddings. Baseline
5d73a3fc4cf5421d8ebad233944bc1ee y agente43da41d75f2242d89680879147dbf230:
media0.900, cobertura10/10, cero errores y una evaluación por traza. El modelo
anterior y sus fallos quedan como evidencia histórica, sin mezclar veredictos.

La calibración del agente conserva las diez etiquetas humanas asistidas:
TP8/TN0/FP1/FN1, acuerdo80% y Kappa -0.1111. Desacuerdos TRIAGE-04 (equipo
frontend ajeno al contrato) y TRIAGE-08 (cautela provisional aceptada pese al
alcance global explícito). Modelo compartido y revisión asistida limitan
independencia; el resultado no acredita uso del juez como única compuerta.
No se cambió rúbrica, etiquetas ni predicciones para elevar acuerdo.

Se restauró el formato LF original del dataset, comprobando igualdad de casos y
huella con MLflow; .gitattributes evita nuevas conversiones CRLF. Configuración
del juez actualizada; políticas, fuentes de agentes y reglas del núcleo intactas.
45 pruebas de evaluación aprobadas con17 advertencias. Se verificaron veinte
assessments, hashes de predicciones y formulario, ausencia de credenciales y
corpus de ocho incidentes/embeddings. T015/T016 completadas en specs006;
EVALS_LOG.md contiene métricas, matriz y consola. CI remota de feature008
permanece pendiente de publicación.

## Quality Gate remoto de H007 — 2026-12-12

El commit 652464b aprobó la ejecución 49062532193 de GitHub Actions, PR #2:
https://github.com/jcelemin7/incidentops-semana1/actions/runs/49062532193
Instalación bloqueada, Ruff, Ruff S, pytest/cobertura y Compose completados.
CI Python 3.12: 373 pruebas aprobadas en 16.91 segundos y cobertura 99.59%.
La medición local Python 3.14 conserva 373 pruebas y 99.54%; difiere el número de
sentencias de models.py (96 frente a 37), no las reglas ni las ramas verificadas.
Las menciones anteriores a CI pendiente describen el estado previo a publicación.
QA_SECURITY_LOG.md y el estado de feature008 incorporan la evidencia remota real.
