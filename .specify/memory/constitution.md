# IncidentOps Constitution

## Core Principles

### I. Dominio puro y clasificación intercambiable

El dominio DEBE conservar entidades, valores válidos, políticas de severidad,
equipos, estados y SLA, y el motor por reglas como baseline determinista.
El núcleo NO DEBE realizar E/S ni depender de SDKs. Las mismas entradas y el mismo
instante de referencia DEBEN producir el mismo resultado en el baseline y el SLA.

Conforme a ADR-005, la clasificación PUEDE delegarse mediante TriageClassifierPort
en un agente externo cuya salida DEBE respetar las políticas y valores del dominio.
No se exige reproducibilidad al proveedor de IA. classify_incident_report DEBE
preservarse como respaldo puro mediante RuleBasedTriageClassifier.
Sin credenciales, ante error/timeout del proveedor o salida inválida, la
clasificación DEBE usar las reglas y devolver heuristic_fallback; el modo heredado
conserva heuristic. Un fallo o ausencia de historial NO DEBE impedir clasificar.

P0 y P1 operan 24/7 con presupuestos de 60 y 240 minutos. P2 y P3 consumen
480 y 1440 minutos hábiles, de lunes a viernes entre 08:00 y 18:00, sin festivos
por ahora. El escalamiento comienza al consumir el 75% mientras no haya resolución.
Las reglas temporales y el tratamiento de zonas DEBEN ser explícitos y probados.
Las fechas sin zona DEBEN interpretarse como hora de Colombia (UTC-05:00).
Las fechas con zona conservan su
instante; el calendario laboral usa la zona de creación, o Colombia si era naïve.
La auditoría DEBE medir hasta el menor instante entre referencia y cierre, cuando
exista resolved_at. Un RESOLVED DEBE tener cierre no anterior a su creación y no
reactiva escalamiento al consultar un instante pasado; no se reconstruye su estado histórico.

Los estados válidos son OPEN, IN_PROGRESS, ESCALATION_REQUIRED y RESOLVED.
Los equipos válidos son Backend-Core, Platform-SRE, Data-DBA y Security-IAM.
En el baseline, la clave componente:síntoma DEBE ser determinista; los casos
desconocidos conservan una clave derivada del contenido. El agente PUEDE proponer
una clave coherente con su clasificación e historial. Ni la clave ni la similitud
DEBEN tomarse como confirmación de duplicidad. La verificación de equivalencia
DEBE conservar un caso de uso separado y criterios definidos en su especificación.

### II. Dependencias hacia el núcleo

La dirección DEBE ser adaptadores → aplicación → dominio, conforme a ADR-003.
`src/domain/` NO DEBE importar aplicación, adaptadores, frameworks ni controladores
DB. `src/application/` DEBE coordinar casos de uso mediante `IncidentService`
y definir necesidades externas con puertos secundarios `typing.Protocol`, incluido
TriageClassifierPort para clasificación intercambiable.

Los adaptadores primarios pertenecen a `src/adapters/inbound/` y los secundarios
a `src/adapters/outbound/`. La composición DEBE ocurrir fuera del núcleo.
Todo clasificador con IA DEBE residir en `src/adapters/outbound/`.
LangGraphTriageAgent DEBE encapsular LangGraph/Gemini y consultar historial mediante
IncidentSemanticSearchPort. Ningún SDK de IA, LangGraph o MCP DEBE importarse en
dominio o aplicación. Las fronteras DEBEN verificarse con Ruff y pruebas.

### III. Casos de uso compartidos entre interfaces

REST, CLI y MCP DEBEN invocar los mismos casos de uso y clasificador configurado,
tanto para triaje directo como para registro. La validación compartida pertenece
a la aplicación; los adaptadores interpretan transporte y presentan resultados.
El triaje directo NO DEBE persistir reportes y DEBE responder sin servidor HTTP
ni conexión de base de datos, degradando el historial a contexto opcional.
El registro DEBE seguir requiriendo persistencia disponible. Los metadatos de
estrategia y referencias históricas DEBEN distinguirse de duplicados confirmados.

### IV. Persistencia explícita e intercambiable

La persistencia DEBE admitir `sqlite3` estándar y PostgreSQL con `psycopg[binary]`,
sin ORM, según ADR-004. `DATABASE_URL` DEBE seleccionar el adaptador; su ausencia
usa SQLite en memoria. Las marcas temporales DEBEN conservarse como texto ISO 8601
con offset para mantener paridad entre motores.

La aplicación DEBE depender de puertos; SQL, conexiones, índices y traducción de
filas DEBEN pertenecer a adaptadores secundarios. Las consultas DEBEN parametrizar
valores y el cambio de motor NO DEBE alterar identidad, estados ni reglas SLA.
La disponibilidad DEBE comprobar acceso real a la base configurada.

Cualquier motor o topología adicionales DEBEN contar con otro ADR aceptado
previamente. El runtime aprobado separa aplicación y PostgreSQL en contenedores
con volumen persistente, credenciales fuera de Git y comprobaciones operativas.

### V. Aceptación ejecutable y evidencia real

Cada comportamiento nuevo DEBE especificarse con Given / When / Then y
automatizarse con `pytest`. Se DEBEN cubrir éxito, validación, casos temporales
aplicables y paridad REST/CLI/MCP con TestClient, CliRunner y clientes MCP. Las regresiones DEBEN
preservar los contratos vigentes o documentar su evolución.

Las pruebas de agentes DEBEN ser 100% offline mediante modelos falsos y almacenes
en memoria, sin red, claves, PostgreSQL ni Docker. La integración real DEBE
verificarse por separado. Las pruebas NO DEBEN depender de infraestructura de producción. La evidencia
DEBE proceder de ejecuciones reales; lo no ejecutado DEBE figurar pendiente.
Las reflexiones personales NO DEBEN inventarse, ni atribuirse
acciones a herramientas o modelos que no se utilizaron.

### VI. Evaluación aislada y calibración humana

Conforme a ADR-006 y ADR-007, la evaluación DEBE residir en `evals/`, fuera de
`src/`. MLflow DEBE permanecer prohibido mediante Ruff TID251 en dominio,
aplicación y adaptadores primarios. Los experimentos DEBEN usar los servicios y
volúmenes dedicados del perfil `eval`, con validación del destino antes de limpiar
el corpus. Nunca DEBEN reiniciar ni registrar consultas en la base operativa.

La evaluación DEBE combinar criterios deterministas sobre contratos estructurados
con un juez configurado mediante GEMINI_JUDGE_MODEL. Las pruebas unitarias DEBEN
funcionar sin red, claves, Docker ni servidor MLflow; la integración real se
verifica por separado. Los errores, cuota agotada y respuestas ausentes NO DEBEN
contarse como aciertos. Deben conservarse versiones de dataset, parámetros,
identidades de corridas y cobertura de cada evaluador.

La calidad del juez DEBE contrastarse periódicamente con veredictos humanos
reales, asociados a una corrida concreta. No se permite inventar etiquetas humanas
ni sustituirlas por valoraciones de otro modelo. Un juicio incompleto DEBE quedar
pendiente, sin porcentajes de acuerdo ficticios. La rúbrica DEBE disponer del
reporte y del contexto recuperado que sustenta la explicación, sin tratar las
etiquetas esperadas como evidencia factual.

Los casos exploratorios fuera de la política vigente DEBEN identificarse como
tales. Sus expectativas permiten medir brechas, pero NO redefinen reglas
productivas ni autorizan modificar el baseline para mejorar métricas. El éxito de
las pruebas de evaluación NO implica exactitud perfecta del agente evaluado.

ADR-008 permite observabilidad opt-in únicamente en adaptadores secundarios,
con importación diferida de MLflow. Desactivada NO DEBE importar el SDK ni realizar
E/S. Los scorers adversariales de seguridad DEBEN ser deterministas, sin modelo
juez. CI DEBE exigir cobertura mínima de 80% sobre dominio y aplicación, con
aserciones de negocio y sin reemplazar la lógica probada por mocks.

### VII. Fronteras de confianza y mínimo privilegio

Conforme a ADR-009, reportes e historial DEBEN delimitarse como datos no confiables
en los adaptadores de IA. Los candidatos contaminados DEBEN excluirse del contexto
utilizable sin bloquear candidatos limpios. Ante inyección detectada, los casos
críticos reconocidos por el baseline NO DEBEN degradar severidad ni enrutamiento;
el control DEBE reutilizar las reglas puras, sin duplicarlas.

Los adaptadores HTTP PUEDEN imponer límites de transporte más estrictos que la
validación compartida, documentando su evolución y preservando CLI/MCP. La
exposición compartida DEBE configurar autenticación; la compatibilidad local sin
clave NO constituye una configuración protegida. Salud pública NO DEBE revelar
secretos y los errores inesperados DEBEN responder con un mensaje genérico.
El runtime DEBE usar un usuario sin privilegios. CI DEBE comprobar análisis de
seguridad sobre producción y pruebas negativas, además de cobertura del núcleo.

## Restricciones tecnológicas

- Python >=3.10, dependencias gestionadas con `uv` y `uv.lock`.
- FastAPI y Pydantic v2 para REST; Typer para CLI; `pytest` para aceptación.
- SDK MCP para stdio: stdout DEBE reservarse al protocolo y los logs ir a stderr.
- LangGraph y Gemini DEBEN quedar en adaptadores secundarios; sus respuestas
  DEBEN validarse y sus esperas y reintentos DEBEN ser acotados.
- Reportes e historial DEBEN tratarse como datos no confiables y NO DEBEN
  sustituir políticas ni introducir instrucciones operativas al clasificador.
- Ruff DEBE comprobar estilo y fronteras de imports sobre `src/`.
- Datos de prueba sintéticos, secretos fuera de Git y orígenes CORS explícitos.
  La exposición compartida requiere definir acceso y autenticación.

## Flujo de desarrollo

La especificación DEBE explicar qué se necesita y por qué; el plan, cómo;
las tareas, unidades verificables y ordenadas. Las ambigüedades relevantes
DEBEN resolverse antes de planificar. Antes de implementar se DEBE analizar
la consistencia entre Constitución, especificación, plan y tareas.
Antes de terminar una feature se DEBE ejecutar `uv run ruff check src/`
y `uv run pytest -v`.

Los ADRs DEBEN reutilizar `docs/adr/000-template.md`, registrar una sola decisión
estructural y comparar al menos dos alternativas reales. NO DEBEN copiar BDD
ni tareas. Los diagramas, cuando ayuden, DEBEN ser estructurales.

## Governance

Esta Constitución es la entrada normativa de Spec Kit y conserva las reglas
detalladas en `docs/constitution.md`. `AGENTS.md` contiene instrucciones
operativas; las especificaciones y tareas NO DEBEN debilitar estos principios.
Toda discrepancia DEBE resolverse explícitamente.

Los cambios DEBEN registrar motivación, impacto y fecha y sincronizar ambas
representaciones. Se usa versionado semántico: MAJOR para eliminar o redefinir
principios de forma incompatible; MINOR para añadir o ampliar principios;
PATCH para aclaraciones sin cambio normativo. Las decisiones estructurales
requieren ADR y revisión de conformidad antes de implementarse.

ADR-005 reemplaza parcialmente la exclusividad del triaje por reglas de ADR-003 y
de la versión 2.0.0; conserva las fronteras hexagonales, persistencia y reglas SLA.
Su aceptación NO acredita implementación ni pruebas de H005.

La versión 3.1.0 añade evaluación aislada y calibración humana conforme a ADR-006
y ADR-007; conserva las reglas de dominio de 3.0.0.

La versión 3.2.0 incorpora ADR-008 y cobertura mínima del núcleo, sin modificar
políticas de triaje o SLA.

La versión 3.3.0 amplía H007 conforme a ADR-009 con controles locales en las
fronteras de IA, HTTP y runtime; conserva las reglas de triaje y SLA.

**Version**: 3.3.0 | **Ratified**: 2026-11-24 | **Last Amended**: 2026-12-12
