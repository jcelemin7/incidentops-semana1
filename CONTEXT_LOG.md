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

### 1.1. Problemas del prompt inicial

La formulación inicial del problema era:

> El archivo `triage_rules.py` funciona mal con algunos tickets del JSON. Agrégale el equipo recomendado y una clave para duplicados, y no pongas P0 cuando no sea urgente.

La formulación tiene cuatro problemas:

1. No explica qué condiciones corresponden a P0, P1, P2 y P3.
2. Usa «urgente» como criterio, aunque una solicitud urgente para una persona no siempre es un incidente crítico.
3. No indica cuáles son los equipos válidos ni el formato de la clave de duplicados.
4. No incluye ejemplos para mostrar cómo tratar casos parecidos con consecuencias diferentes.

La formulación mejorada incorpora reglas de severidad, valores permitidos, ejemplos y el contexto concreto del código.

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

**Figura 3. Primer análisis con IA:** captura de la respuesta con los criterios de clasificación.

![Figura 3. Análisis inicial de los incidentes con IA](evidencias/04_analisis_IA.png)

### 1.3. Prompt mejorado para el triaje

El prompt se organizó con etiquetas XML para separar la función que se quiere modificar, las reglas de negocio, los ejemplos y la tarea.

```xml
<role>
Actúa como ingeniero de software especializado en Python y gestión de incidentes.
</role>
<context>
Definición de classify_incident_report, modelo TriageResult y los diez incidentes.
[Aquí se pega el bloque lsp_context obtenido con context_audit]
</context>
<domain_rules>
P0: caída global crítica o exposición de datos entre empresas.
P1: degradación severa de infraestructura compartida.
P2: rendimiento degradado o bloqueo de una cuenta individual.
P3: cambios visuales o mantenimiento preventivo en staging.
Equipos: Backend-Core, Platform-SRE, Data-DBA, Security-IAM.
La palabra "hoy" no es suficiente para asignar P0.
La clave debe tener el formato component:symptom_category.
</domain_rules>
<examples>
INC-1002: cuenta bloqueada -> P2 / Security-IAM.
INC-1007: facturas de otra empresa por company_id -> P0 / Security-IAM.
INC-1001 e INC-1006: misma clave para el error 502 en pagos.
INC-1003 e INC-1008: misma clave para lentitud con muchos registros.
</examples>
<task>
Refactoriza src/models.py y src/triage_rules.py.
Agrega recommended_team y duplicate_group_key a TriageResult.
Conserva las firmas existentes y explica los cambios.
</task>
```

El clasificador propuesto sigue reglas deterministas. Primero tienen prioridad los casos de seguridad y las caídas graves; después se revisan la degradación, los bloqueos individuales y las solicitudes de mantenimiento. Las claves solo ayudan a buscar reportes relacionados.

## 2. Cálculo del SLA: explorar, resumir y aplicar

El segundo problema está en `src/sla_calculator.py`. El código original medía todo el tiempo transcurrido sin distinguir la política de cada severidad. La política establece estas condiciones:

- **P0 y P1:** tiempo continuo, todos los días.
- **P2 y P3:** solo lunes a viernes de 08:00 a 18:00.
- **Escalamiento:** desde el 75 % del tiempo permitido, si el incidente no está resuelto; también debe seguir activo cuando el plazo se incumple.

### 2.1. Opciones y decisión

Se compararon tres opciones: descontar del tiempo total los periodos no laborables, revisar cada minuto o recorrer los días del intervalo. Se eligió **recorrer los días y sumar únicamente las horas que coincidan con la jornada laboral**. Es más fácil de probar y no necesita revisar cada minuto.

Con esta regla, un incidente creado fuera de horario empieza a consumir SLA al iniciar la siguiente jornada. Los sábados y domingos no suman minutos para P2/P3. La política actual no incluye un calendario de festivos.

**Resumen de decisión para el cambio de contexto:**

> Para P0/P1 se cuenta tiempo continuo. Para P2/P3 se suma el tiempo dentro de la jornada de lunes a viernes, de 08:00 a 18:00, recorriendo cada día. Se conserva la firma de `evaluate_sla_status` y se utiliza `datetime`. El escalamiento inicia desde el 75 % para incidentes abiertos y continúa si se supera el SLA. No se cuentan festivos especiales.

**Figura 4. Resumen de la primera exploración (evidencia E12):** alternativas descartadas y decisión de cálculo por intervalos diarios, antes de revisar el código original.

![Figura 4. Resumen destilado de la exploración SLA](evidencias/12_resumen_SLA.png)

El código original calculaba tiempo continuo aunque la propiedad `operates_24x7` ya existía en la política. La versión corregida distingue ambos calendarios y mantiene `requires_escalation` tras el vencimiento mientras el incidente continúe abierto.

### 2.2. Prompt para el ADR-002 y la implementación

```xml
<context>
[Bloque lsp_context de evaluate_sla_status]
[Contenido de docs/adr/000-template.md]
</context>
<decision_summary>
[Resumen anterior]
</decision_summary>
<constraints>
Mantener la firma de evaluate_sla_status y utilizar la librería estándar.
Cubrir días laborales, fines de semana y escalamiento.
</constraints>
<task>
Redactar docs/adr/002-calculo-sla-horario-habil.md con Mermaid.
Después, actualizar src/sla_calculator.py y comprobar al menos cinco casos.
</task>
```

ADR-002 documenta el cálculo por intervalos diarios y su relación con las reglas del dominio. La figura 4 conserva el resumen de alternativas y de la decisión técnica.

### 2.3. Verificación del cálculo corregido

La ejecución de `uv run python -m src.sla_calculator` muestra seis escenarios con resultado `OK`. Entre ellos están la creación de un P2 el viernes a las 17:00 y su evaluación el lunes a las 09:00 (**120 minutos**), un P2 creado el sábado (**60 minutos** hasta el lunes a las 09:00) y casos P0/P1 que se calculan en tiempo continuo.

**Figura 5. Prueba del SLA corregido:** los seis escenarios muestran el resultado calculado y el valor esperado.

![Figura 5. Pruebas del cálculo de SLA](evidencias/10_SLA_corregido.png)

## 3. Comparación de modelos y decisión técnica

No se hizo una prueba controlada entre un modelo rápido y uno de razonamiento. La comparación realizada fue entre **dos respuestas independientes** sobre los mismos incidentes, no entre modelos distintos.

Para tareas sencillas de redacción puede bastar un modelo rápido. Para analizar casos especiales y comparar soluciones puede ser útil uno con mayor capacidad de razonamiento. En ambos casos hay que revisar la respuesta con las reglas del ejercicio y ejecutar el código.

| Alternativa | Uso recomendado | Razón |
|---|---|---|
| Código determinista | Cálculo de SLA y umbral de escalamiento | Las reglas están definidas y deben dar siempre el mismo resultado. |
| IA generativa | Apoyo para analizar reportes, prompts y decisiones | Ayuda con información en lenguaje natural, pero puede equivocarse. |
| ML clásico | Detección de patrones con datos históricos suficientes | Es útil si hay datos para entrenar y evaluar un modelo. |

**Decisión:** mantener el cálculo de SLA y el triaje de este ejercicio con código determinista. La IA se utiliza como apoyo para el análisis y la elaboración de propuestas.

## 4. Auditoría de tokens

El comando `uv run python -m src.context_audit --symbol classify_incident_report`, ejecutado sobre el proyecto original, mostró el tokenizador `tiktoken (o200k_base)` y estos resultados:

| Estrategia | Archivos | Caracteres | Tokens |
|---|---:|---:|---:|
| Fuerza bruta (`glob + read`) | 8 | 32.718 | 8.219 |
| Búsqueda textual (`grep + read`) | 2 | 5.522 | 1.412 |
| Contexto semántico estilo LSP/AST | Definición y referencias | 3.987 | 1.069 |

Con LSP se usaron **87,0 % menos tokens** que leyendo todo el proyecto y **24,3 % menos** que con la búsqueda textual. La diferencia principal es que el prompt recibe la definición de la función y las partes relacionadas, sin cargar archivos completos que no hacen falta.

**Figura 6. Auditoría de contexto LSP:** la terminal muestra las tres estrategias de recuperación y las mediciones con `tiktoken`. Los valores corresponden al proyecto original, antes de los cambios.

![Figura 6. Mediciones de tokens y extracción de contexto LSP](evidencias/03_auditoria_LSP.png)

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

**Figura 7. Motor de triaje corregido:** salida de la terminal con la clasificación y las claves de agrupación.

![Figura 7. Resultado del motor de triaje corregido](evidencias/09_triaje_corregido.png)

El cálculo de SLA también se ejecutó en la terminal con seis casos `OK` (figura 5). Las auditorías de contexto de ambos módulos y la comparación de formatos quedaron registradas con los resultados medidos mediante `tiktoken` en las tablas de la sección 4.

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
