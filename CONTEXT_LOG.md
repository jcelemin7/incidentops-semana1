# Bitácora — Taller autónomo, semana 1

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

El módulo de SLA también tenía un error: para un P2 creado el viernes a las 17:00 y revisado el lunes a las 09:00 calculó **3.840 minutos**. Según el horario hábil del taller, solo corresponden **120 minutos**.

**Figura 1. Ejecución original del motor de triaje:** las incidencias INC-1002, INC-1007 e INC-1009 no quedan clasificadas de acuerdo con las reglas del taller.

![Figura 1. Resultado del motor de triaje original](evidencias/01_triaje_original.png)

**Figura 2. Ejecución original del cálculo de SLA:** el módulo muestra 3.840 minutos, aunque el intervalo corresponde a 120 minutos hábiles.

![Figura 2. Resultado original del cálculo de SLA](evidencias/02_sla_original.png)

### 1.1. Problemas del prompt inicial

El taller propone este prompt:

> El archivo `triage_rules.py` funciona mal con algunos tickets del JSON. Agrégale el equipo recomendado y una clave para duplicados, y no pongas P0 cuando no sea urgente.

La solicitud tiene cuatro problemas:

1. No explica qué condiciones corresponden a P0, P1, P2 y P3.
2. Usa «urgente» como criterio, aunque una solicitud urgente para una persona no siempre es un incidente crítico.
3. No indica cuáles son los equipos válidos ni el formato de la clave de duplicados.
4. No incluye ejemplos para mostrar cómo tratar casos parecidos con consecuencias diferentes.

Para mejorarla, usamos reglas de severidad, valores permitidos, ejemplos y el contexto concreto del código.

### 1.2. Dos análisis con IA: Self-Consistency

Se hicieron dos consultas independientes con los diez reportes de `sample_incidents.json`. Las dos respuestas dieron la misma distribución de severidades: **tres P0, un P1, cuatro P2 y dos P3**. En ambas, el P0 de `INC-1006` quedó sujeto a confirmar el alcance de la falla.

No todo coincidió:

| Punto comparado | Primera respuesta | Segunda respuesta | Decisión para el taller |
|---|---|---|---|
| Equipo de `INC-1001` y `INC-1006` | Backend-Core | Platform-SRE | Se usa Backend-Core como equipo inicial en esta implementación. |
| Equipo de `INC-1003` y `INC-1008` | Data-DBA | Backend-Core | Se usa Backend-Core; no hay evidencia de que la base de datos sea la causa. |
| Agrupación de `INC-1001` y `INC-1006` | Misma clave | Misma clave | Se agrupan como posibles duplicados por el error 502 en pagos. |
| Agrupación de `INC-1003` y `INC-1008` | Misma clave | Claves distintas | Se usa una clave común por la categoría de lentitud, como pide el taller. |

Las severidades fueron consistentes, pero la asignación de equipos y la agrupación variaron. Por eso el código debe usar reglas claras. Además, **compartir una clave no prueba que dos reportes tengan la misma causa raíz**.

**Figura 3. Primer análisis con IA:** captura de la respuesta con los criterios de clasificación. Las dos respuestas completas se compartieron en las conversaciones de trabajo.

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

El segundo problema está en `src/sla_calculator.py`. El código original medía todo el tiempo transcurrido sin distinguir la política de cada severidad. El taller pide estas condiciones:

- **P0 y P1:** tiempo continuo, todos los días.
- **P2 y P3:** solo lunes a viernes de 08:00 a 18:00.
- **Escalamiento:** desde el 75 % del tiempo permitido, si el incidente no está resuelto; también debe seguir activo cuando el plazo se incumple.

### 2.1. Opciones y decisión

Se compararon tres opciones: descontar del tiempo total los periodos no laborables, revisar cada minuto o recorrer los días del intervalo. Se eligió **recorrer los días y sumar únicamente las horas que coincidan con la jornada laboral**. Es más fácil de probar y no necesita revisar cada minuto.

Con esta regla, un incidente creado fuera de horario empieza a consumir SLA al iniciar la siguiente jornada. Los sábados y domingos no suman minutos para P2/P3. Los festivos no se incluyen porque el taller no define ese calendario.

**Resumen de decisión para el cambio de contexto:**

> Para P0/P1 se cuenta tiempo continuo. Para P2/P3 se suma el tiempo dentro de la jornada de lunes a viernes, de 08:00 a 18:00, recorriendo cada día. Se conserva la firma de `evaluate_sla_status` y se utiliza `datetime`. El escalamiento inicia desde el 75 % para incidentes abiertos y continúa si se supera el SLA. No se cuentan festivos especiales.

**Figura 4. Resumen de la primera exploración (evidencia E12):** alternativas descartadas y decisión de cálculo por intervalos diarios, antes de revisar el código original.

![Figura 4. Resumen destilado de la exploración SLA](evidencias/12_resumen_SLA.png)

Después se compartió el bloque `<lsp_context>` del código original en el mismo chat. La revisión confirmó que se estaba calculando tiempo continuo y que la propiedad `operates_24x7` ya existía en la política. El análisis actualizado también propuso desactivar `requires_escalation` tras el vencimiento; esa parte se ajustó porque el taller indica que el escalamiento debe seguir activo si el incidente continúa abierto.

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

El resumen de la exploración se utilizó en una conversación nueva para redactar el ADR-002. Luego se revisó ese documento para ajustarlo a las reglas del taller y al comportamiento del código. La figura 4 muestra el resumen del primer chat; el ADR-002 conserva el resultado escrito del segundo.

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

La ejecución de `uv run python -m src.triage_rules` muestra los diez incidentes con severidad, componente, equipo y clave de duplicados. Los pares `INC-1001/INC-1006` y `INC-1003/INC-1008` aparecen con la misma clave, de acuerdo con lo solicitado.

**Figura 7. Motor de triaje corregido:** salida de la terminal con la clasificación y las claves de agrupación.

![Figura 7. Resultado del motor de triaje corregido](evidencias/09_triaje_corregido.png)

El cálculo de SLA también se ejecutó en la terminal con seis casos `OK` (figura 5). Las auditorías de contexto de ambos módulos y la comparación de formatos quedaron registradas con los resultados medidos mediante `tiktoken` en las tablas de la sección 4.

## H003: implementación y aceptación — 2026-11-24

El usuario eligió limitar la auditoría al menor instante entre referencia y cierre. Se integraron las tres aclaraciones en la especificación, con checklist 16/16, y se generaron plan, modelo, contratos, tareas y revisión de cobertura de los diez requisitos. Ambas constituciones se actualizaron a 1.2.0 por la ampliación explícita de la política temporal.

Se implementaron alta persistente, detección de equivalentes abiertos, auditoría temporal, REST y CLI compartidos. Se extendió el puerto, se añadieron columnas nullable e índice sin borrar datos antiguos y se mantuvo INSERT estricto para que una identidad existente jamás se sobrescriba. La API conserva su repositorio diferido hasta el cierre del lifespan; la CLI cierra su conexión por comando. El triaje permanece independiente de persistencia.

Prueba inicial de H003: **36 fallos y 3 aprobadas** antes de añadir casos de uso e interfaces. La revisión añadió pruebas que reprodujeron IDs con barras en URL, fallo real de commit por bloqueo SQLite y pérdida prematura del origen en memoria; se corrigieron los tres casos. Verificación final: **111 passed, 1 warning** (42 H003 y 69 regresiones anteriores), `All checks passed!` con Ruff. Se mantiene el aviso previo de TestClient/httpx.

Una comprobación real con Uvicorn y CLI sobre el mismo archivo verificó alta HTTP 201, SLA de 120 minutos, conflicto 409 sin sobrescritura, advertencia de equivalencia y resumen de dos activos. También se verificó persistencia entre dos procesos CLI en la suite. Docker Compose está instalado, pero la consulta al motor falló porque no existe el pipe dockerDesktopLinuxEngine; la verificación real de contenedores queda pendiente de disponibilidad del motor.

## H003: creación de incidentes resueltos — 2026-11-24

El usuario eligió permitir la creación directa en RESOLVED exigiendo `resolved_at` igual o posterior a `created_at`. Se actualizó FR-006, la entidad y los escenarios BDD de aceptación y rechazo, comparando instantes con la política temporal vigente. La checklist mantiene 12/16 comprobaciones: aún falta definir la auditoría para un instante anterior al cierre. No se modificó código de H003.

## H003: aclaración de identificadores — 2026-11-24

El usuario eligió rechazar un identificador existente: HTTP 409 en REST y salida 1 en CLI, sin sobrescribir datos. Se actualizó FR-005 y se añadió su escenario BDD en `specs/003-incident-lifecycle-sla/spec.md`. La revisión de calidad conserva 12/16 comprobaciones satisfechas: quedan pendientes las políticas de creación en estado RESOLVED y de auditoría anterior al cierre. No se modificó código de H003.

## H002: resumen de activos y zona operativa — 2026-11-24

El usuario aceptó interpretar las fechas sin zona como hora de Colombia (UTC−05:00). Se registró la política temporal en ambas constituciones, versión 1.1.0. Se aplicaron en Codex las fases de especificación, aclaración, planificación, tareas, análisis e implementación para `specs/002-active-incidents-summary/`, con checklist 16/16 y cobertura de los nueve requisitos funcionales, sin conflictos bloqueantes en la revisión previa.

Se añadió `IncidentRepositoryPort`, lectura SQLite parametrizada de activos, composición diferida, resumen compartido en `IncidentService`, ruta REST y comando `summary`. Los instantes explícitos conservan su significado; el resultado muestra el instante equivalente en Colombia. El esquema heredado y `/triage` se conservan; se añade el alias versionado. No se siembran datos al consultar ni se incorpora otro motor.

Las pruebas BDD se ejecutaron antes de implementar el caso de uso y sus interfaces: **22 fallaron y 2 pasaron**, detectando ruta, comando y servicio ausentes. Tras implementar: `uv run pytest -q` devolvió **69 passed, 1 warning** (45 regresiones H001 y 24 pruebas H002). El aviso de TestClient/httpx es el ya existente. Ruff devolvió `All checks passed!`. Se verificaron filtrado, tres estados abiertos, exclusión de resueltos, 120 minutos hábiles de viernes a lunes, fechas equivalentes, totales, errores, consulta SQL única, ausencia de cambios en registros y lectura del reloj una sola vez.

Verificación adicional: CLI instalada devuelve resumen vacío con offset -05:00 sin origen configurado; una petición HTTP real a Uvicorn local respondió 200 con el mismo resultado. La demostración SLA conservó sus seis casos correctos y el benchmark heredado encontró 800 activos del componente consultado entre 10 000 registros. Todo el desarrollo se realizó con Codex; no se invocaron modelos desde otro entorno.

## Ajuste de integración a Codex — 2026-11-24

El usuario aclaró que todo el flujo se realiza con Codex. Se retiró la integración OpenCode añadida durante la preparación y se trasladaron `hexagonal-architecture` y `bdd-acceptance` a `.agents/skills/`, verificando que su contenido no cambiara. Se corrigieron las instrucciones operativas y README para usar la integración Codex existente. Se conservan la Constitución inicializada, Ruff y las verificaciones reales ya realizadas; no se atribuye desarrollo ni uso de modelos a OpenCode.

## Preparación de gobierno y calidad — 2026-11-24

Se inicializó la Constitución de Spec Kit en versión 1.0.0 con las reglas vigentes del proyecto y se sincronizó `docs/constitution.md`. Se añadió la integración OpenCode conservando Codex, y se crearon las habilidades locales `hexagonal-architecture` y `bdd-acceptance`. Sus dos archivos pasaron el validador de habilidades y OpenCode confirmó su descubrimiento, sin invocar modelos externos.

Se incorporó Ruff al grupo de desarrollo y se añadieron reglas jerárquicas para dominio, aplicación y adaptadores primarios. Solo se ordenaron imports y se explicitó la lista de reexportaciones de la fachada SLA; no cambiaron reglas de negocio. `uv run ruff check src/` devolvió `All checks passed!`; tres pruebas negativas por stdin confirmaron el bloqueo TID251 de imports prohibidos. `uv run pytest -v` conservó **45 pruebas aprobadas**, con el aviso de deprecación de TestClient/httpx ya existente.

La política de PowerShell requirió ejecutar el resolvedor de plantillas en un proceso con `-ExecutionPolicy Bypass`; no se cambió la política persistente. OpenCode se comprobó con `opencode.cmd debug skill --print-logs`, evitando un archivo de log global inaccesible. La instalación de Ruff se recuperó eliminando únicamente el directorio vacío y de solo lectura de metadatos que dejó una reinstalación fallida del paquete local.

Pendiente: especificar e implementar H002 antes de ampliar ciclo de vida y persistencia. No se modificaron los contratos HTTP/CLI de H001 ni se incorporó un motor de base de datos nuevo.

## Registro de cambios en Git — 2026-11-24

Por solicitud del usuario se revisaron los cambios actuales para registrarlos en un único commit: implementación H001, documentación, pruebas y configuración compartida de Spec Kit. Se corrigieron acentos dañados en README y docstrings de fachadas. Se verificó el diff y que los archivos generados y locales permanecen ignorados; la validación funcional previa consta de 45 pruebas aprobadas.

## Implementación y aceptación de H001 — 2026-11-21

Por indicación del usuario se ejecutó `specs/plan.md`. Se migraron modelos, triaje y SLA al dominio puro, manteniendo fachadas y demostraciones heredadas; se creó `IncidentService`, REST con factory FastAPI y CLI Typer instalable. Se añadieron validación compartida, contratos de error, CORS configurable, entrada estándar y JSON portable en Windows. No se incorporó persistencia ni se modificaron reglas de negocio.

Antes de migrar se capturaron los resultados originales de los diez reportes en `tests/fixtures/triage_baseline.json`. La suite verifica los 13 escenarios BDD y regresiones adicionales. Se actualizaron dependencias, `uv.lock`, auditoría recursiva de contexto, README y AGENTS, y se sincronizó el estado del primer corte en los documentos.

**Validación:** Python 3.14.7; `uv sync --cache-dir .uv-cache`; `uv run --cache-dir .uv-cache --locked pytest -q`: **45 pruebas aprobadas**. Se requirió ejecución fuera del aislamiento para que pytest pudiera acceder a directorios temporales de Windows. Quedó un aviso de deprecación de Starlette sobre su integración de TestClient con `httpx`; se mantuvo la dependencia solicitada, sin fallos de pruebas.

Se comprobó el comando instalado `incidentops`, una petición HTTP real contra Uvicorn local con estado 200 y CORS correcto, los diez reportes de la demostración de triaje, seis casos SLA y el benchmark SQLite con 10 000 filas (800 activos para el componente consultado). Las auditorías de triaje y SLA localizan las definiciones del dominio. La demostración SLA y las auditorías se ejecutaron con `python -X utf8` para admitir los símbolos de sus mensajes en la salida redirigida de Windows. No se verificaron otros intérpretes; el lock resuelve también la rama compatible con Python 3.10.

## Plan técnico H001 — 2026-11-21

Por solicitud del usuario se creó `specs/plan.md` con el plan técnico acordado, 16 tareas ordenadas, trazabilidad de los 13 escenarios BDD en cuatro bloques y comandos de verificación previstos. Validación del formato Markdown, enlaces locales y diff. No se modificó código, configuración o dependencias, ni se ejecutaron pruebas de implementación.

## Reubicación de la especificación H001 — 2026-11-21

Por indicación del usuario, se movió `docs/specs/H001-triaje-multi-interfaz/spec.md` a `specs/001-triage-endpoint-manual.md` y se corrigieron sus enlaces relativos. Se conservaron los contratos y los 13 escenarios BDD existentes. Validación de la nueva ubicación, enlaces y diff; sin cambios de código ni creación de planes o tareas en archivos separados.

## Especificación de H001 — 2026-11-21

Tras la aprobación del usuario de las decisiones de contrato, se redactó `docs/specs/H001-triaje-multi-interfaz/spec.md` con alcance, validación compartida, contratos HTTP/CLI, operación local y criterios BDD para futuras pruebas con pytest. Validación documental, enlaces locales y revisión del diff; no se implementaron ni ejecutaron pruebas y no se modificaron `src/` ni dependencias.

## Aceptación de ADR-003 — 2026-11-21

Por indicación del usuario, se actualizó ADR-003 a Aceptado y se ajustó su redacción para reflejar la adopción de Arquitectura Hexagonal, con implementación pendiente. Se sincronizó la referencia de `docs/constitution.md`, que permanece como propuesta. Validación documental y del diff; sin cambios en `src/` ni dependencias.

## Propuesta de Constitución — 2026-11-21

Con asistencia de Codex se revisaron `AGENTS.md`, el roadmap, ADR-003 y los módulos actuales para redactar `docs/constitution.md`. El borrador consolida el dominio determinista, las fronteras hexagonales y las normas solicitadas de tecnologías y aceptación BDD con pytest, distinguiendo el objetivo del estado implementado. Validación documental del contenido y del diff; sin cambios en `src/`, dependencias ni estados de ADR.

## Propuesta de arquitectura hexagonal y plantilla MADR — 2026-11-21

Con asistencia de Codex se revisaron `AGENTS.md`, el roadmap y todos los módulos actuales de `src/`. Se actualizó la plantilla MADR solicitada y se redactó ADR-003 en estado Propuesto, comparando capas acopladas a FastAPI/SQLite con puertos y adaptadores. La propuesta incluye un diagrama de dependencias y mantiene pendientes los contratos y decisiones no aclarados. Validación: revisión documental y del alcance del diff; sin cambios en `src/` ni tareas tácticas de implementación.

## Borrador del roadmap — 2026-11-21

Con asistencia de Codex se redactó `docs/ROADMAP.md` a partir de los cuatro hitos proporcionados por el usuario. Se mantuvo el alcance de producto y operaciones, con resultados esperados y sin definir rutas, librerías ni contratos pendientes de aclaración. Validación: revisión del contenido Markdown; no se modificó código.

## H004: persistencia dual y runtime — 2026-11-24

Se creó y validó la skill adr-writer en `.agents/skills/`. ADR-001 formaliza con fecha actual el antecedente SQLite, sin simular un documento histórico inexistente. ADR-004 acepta persistencia dual y servicio dedicado en contenedores, sustituyendo parcialmente la exclusividad SQLite. Ambas constituciones pasaron a 2.0.0 antes de especificar H004; se retiró el comentario temporal de sincronización tras revisar coherencia.

Se aplicó el flujo de Spec Kit mediante la integración Codex, con especificación, checklist 16/16, plan, investigación, modelo, contratos, quickstart, tareas y análisis previo sin conflictos bloqueantes. Se añadió psycopg[binary], adaptador PostgreSQL, factory por DATABASE_URL, salud real y recuperación de conexión propia. INSERT estricto conserva el rechazo de identidad repetida aprobado por el usuario; no se introdujo upsert que sobrescriba datos. Los timestamps se conservan como TEXT ISO 8601 con offset. No cambiaron reglas del dominio en H004.

La aceptación nueva se escribió antes del comportamiento: ocho fallos iniciales; después siete pruebas pasaron y cuatro quedaron pendientes para selección, adaptador y Compose. Resultado completo: `uv run --cache-dir .uv-cache --locked ruff check src/` devolvió `All checks passed!`; `uv run --cache-dir .uv-cache --locked pytest -v` aprobó **122 pruebas, con 1 aviso existente**. Son 45 de H001, 24 de H002, 42 de H003 y 11 de H004. Se capturó salida completa y evidencia CLI health, create y sla en SDD_LOG.md.

Dockerfile usa Python 3.12-slim y uv 0.12.9; Compose define api y db PostgreSQL 16-alpine, volumen persistente, dependencia saludable y salud HTTP real. `docker compose --env-file .env.example config` validó con salida 0 y credenciales ficticias. Docker Compose instalado: v5.5.1. El motor no respondió en dockerDesktopLinuxEngine; no se ejecutaron build, arranque, SQL PostgreSQL real ni reinicios. T012 queda pendiente y se pidió al usuario iniciar Docker Desktop. Las pruebas locales no acreditan esa integración.

README y AGENTS documentan operación y límites. SDD_LOG.md contiene el análisis del proceso realmente realizado, sin atribuir alternancia ni mediciones de modelos inexistentes. Se prepara el registro en Git; la publicación solo se informa después de verificar el remoto.

## H004: integración real completada — 2026-11-24

El usuario confirmó Docker Desktop activo. Se verificó motor 29.8.1 y se inició exclusivamente el proyecto Compose IncidentOps, conservando los demás proyectos existentes. Se generó `.env` ignorado con secreto aleatorio local, sin mostrar su valor. `docker compose config -q` y `docker compose up -d --build --wait --wait-timeout 120` finalizaron con salida 0. La imagen ejecuta Python 3.12.16 y la base PostgreSQL 16.13; api y db quedaron healthy.

La integración contra PostgreSQL real verificó creación REST 201 y CLI, detección de equivalentes abiertos, conflicto 409/CLI 1 y rechazo de INSERT repetido directamente por el adaptador. No se alteró el título original. REST y CLI devolvieron los mismos 120 minutos consumidos y 360 restantes para el incidente P2. El resumen filtró componente y excluyó el incidente RESOLVED.

Se detuvo únicamente db de IncidentOps: salud respondió HTTP 503 y CLI 1, mientras el triaje sin persistencia mantuvo HTTP 200. Al iniciar db, la API recuperó su conexión y consultó el mismo incidente. Se reiniciaron ambos servicios y se recrearon ambos contenedores manteniendo el volumen; identidad, título y SLA permanecieron. El script de comprobación terminó con salida 0 y los dos servicios saludables.

Se cerró T012 y se sincronizaron estados de especificación, plan, Constitución y SDD_LOG.md, incluyendo transcripción real sin credenciales. No fue necesario cambiar código ni repetir la suite local de 122 pruebas previamente aprobada; esta evidencia valida adicionalmente la integración. Los contenedores quedan disponibles en `http://127.0.0.1:8000` con datos sintéticos de comprobación. El commit anterior a55a15d ya estaba publicado y verificado en origin/main; esta entrada registra el cierre operativo posterior.

## Ajuste de estructura de SDD_LOG.md — 2026-11-24

Por solicitud del usuario se alineó la bitácora con la plantilla requerida: título, campos iniciales, cuatro apartados, rótulos de aclaración y análisis, dimensiones de comparación, dos respuestas sobre Böckeler y tres puntos de Commands/Skills, arquitectura y razonamiento. Se mantuvo la adaptación explícita a Codex y se declaró que el identificador del modelo y la alternancia no quedaron registrados, sin inventar experiencias o mediciones.

Validación documental: cuatro secciones principales, dos subsecciones de features, campos y rótulos requeridos, Markdown y diff sin errores. Se compararon los nueve bloques de evidencia mediante SHA-256: permanecen idénticos, incluidas la salida completa de 122 pruebas, Ruff, CLI y Docker. No se modificó código ni se repitieron pruebas funcionales por este ajuste editorial.

## Identificación del modelo en la bitácora — 2026-11-24

Se precisó el campo de modelos con la familia GPT-6 confirmada para esta sesión de Codex, indicando que el identificador exacto de la variante no está disponible. Se conservó la distinción entre modelo y entorno y la ausencia de una comparación documentada entre modelos. Se retiró la nota independiente de adaptación de entorno: la plantilla solicita los modelos utilizados, pero no exige esa nota adicional. La referencia a Codex permanece en los campos y explicaciones pertinentes. Validación documental y conservación de los nueve bloques de evidencia; sin cambios de código.

