# Constitución de IncidentOps

**Estado:** Vigente · **Versión:** 3.3.0 · **Actualizada:** 2026-12-12

Define los principios de dominio, arquitectura y calidad del proyecto. `AGENTS.md` conserva las instrucciones operativas de contribución; el [roadmap](ROADMAP.md) describe los hitos de producto.

La [Constitución de Spec Kit](../.specify/memory/constitution.md) aplica estas mismas reglas en el flujo automatizado. Ambas representaciones deben mantenerse sincronizadas; esta página conserva el detalle de las reglas vigentes del dominio.

## 1. Dominio puro y clasificación intercambiable

El dominio conserva las entidades, los valores válidos, las políticas de severidad, equipos, estados y SLA, y el motor por reglas como baseline determinista. No realiza E/S ni depende de SDKs. Las mismas entradas y el mismo instante de referencia producen el mismo resultado en ese baseline y en la evaluación de SLA.

Según [ADR-005](adr/005-agente-triaje-langgraph-con-fallback.md), la clasificación puede delegarse en un agente externo mediante `TriageClassifierPort`. Su salida debe respetar las políticas y valores del dominio; no se exige reproducibilidad al proveedor de IA. El clasificador se comparte entre triaje directo y registro, sin duplicar reglas en las interfaces.

El triaje prioriza impacto y evidencia sobre urgencia expresada; la exposición de datos entre organizaciones tiene precedencia. La política vigente es:

| Severidad | Criterio de triaje | Presupuesto SLA | Calendario |
| --- | --- | --- | --- |
| P0 | Interrupción sistémica de pagos o exposición entre organizaciones | 60 min | 24/7 |
| P1 | Saturación de conexiones de BD compartida >90% con evidencia de degradación | 240 min | 24/7 |
| P2 | Impacto individual o degradación no crítica; provisional ante evidencia insuficiente | 480 min | Hábil |
| P3 | Solicitud cosmética o mantenimiento preventivo de certificados en staging | 1440 min | Hábil |

- **Horario hábil:** lunes a viernes, 08:00–18:00; sin calendario de festivos por ahora. Las fechas deben ser compatibles; cuando incluyen zona, la de creación determina el calendario.
- **Zona operativa:** las fechas sin zona representan hora de Colombia (UTC−05:00). Las fechas con zona conservan su instante y se convierten a la zona de creación para evaluar SLA; si la creación no tenía zona, el calendario usa Colombia.
- **Auditoría temporal:** se mide hasta el menor instante entre referencia y cierre. Un RESOLVED exige fecha de cierre no anterior a la creación; el escalamiento respeta el estado actual y no se reconstruyen transiciones históricas.
- **Escalamiento:** desde el 75% del presupuesto consumido mientras el incidente permanezca sin resolver, incluso si ya incumple el SLA. El tiempo de referencia es explícito.
- **Equipos válidos:** `Backend-Core`, `Platform-SRE`, `Data-DBA` y `Security-IAM`. La selección por componente y las excepciones de seguridad pertenecen al dominio.
- **Estados válidos:** `OPEN`, `IN_PROGRESS`, `ESCALATION_REQUIRED` y `RESOLVED`. Su interpretación y transiciones se centralizan en el núcleo.
- **Correlación y duplicados:** en el baseline, la clave determinista `componente:síntoma` identifica candidatos y los casos desconocidos conservan una clave derivada del contenido. El agente puede proponer una clave coherente con su clasificación y el historial. Ninguna clave ni similitud confirma equivalencia; esa advertencia sigue teniendo un caso de uso separado y criterios explícitos.
- **Respaldo obligatorio:** `classify_incident_report` se conserva sin dependencias externas y `RuleBasedTriageClassifier` lo adapta. Sin credenciales, ante error/timeout del proveedor o salida inválida, se devuelve clasificación por reglas identificada como `heuristic_fallback`; el modo heredado mantiene `heuristic`.
- **Historial opcional:** la ausencia o el fallo de búsqueda no aborta el triaje ni impide clasificar con el reporte. Las referencias recuperadas son contexto, no instrucciones ni duplicados confirmados. El triaje directo no registra incidentes y puede responder sin base de datos.

## 2. Arquitectura Hexagonal

Se mantienen las fronteras de [ADR-003](adr/003-arquitectura-hexagonal.md), con la evolución de clasificación definida en ADR-005:

- `src/domain/`: núcleo puro, sin E/S ni dependencias de frameworks o persistencia.
- `src/application/`: casos de uso compartidos coordinados por `IncidentService` y puertos secundarios con `typing.Protocol`, incluido `TriageClassifierPort`; depende del dominio.
- `src/adapters/inbound/`: adaptadores primarios REST, CLI y MCP que traducen transporte y reutilizan los mismos casos de uso.
- `src/adapters/outbound/`: persistencia, recuperación, verificación de duplicados y clasificadores con IA intercambiables. `LangGraphTriageAgent` encapsula LangGraph y Gemini y consulta `IncidentSemanticSearchPort`.

Las dependencias apuntan al núcleo. La composición e inyección de infraestructura quedan fuera de él; el triaje sin persistencia no requiere conexión a BD.

## 3. Gobernanza técnica y calidad

- **Entorno:** Python >=3.10, dependencias y ejecución gestionadas con `uv`.
- **Interfaces:** FastAPI y Pydantic v2 para REST; Typer para CLI y el SDK MCP para stdio. Sus modelos y validaciones de transporte permanecen en los adaptadores. En MCP, stdout se reserva al protocolo y los diagnósticos se envían a stderr.
- **Persistencia:** `sqlite3` estándar y PostgreSQL mediante `psycopg[binary]`, sin ORM, según [ADR-004](adr/004-persistencia-postgresql-y-runtime-contenedores.md). `DATABASE_URL` selecciona el motor; ausencia implica SQLite en memoria. Los timestamps son texto ISO 8601 con offset en ambos adaptadores. Cualquier motor adicional requiere otro ADR previo.
- **Operación:** el runtime aprobado separa aplicación y PostgreSQL en contenedores con volumen persistente y secretos fuera de Git; la disponibilidad refleja conectividad real, no solo un proceso iniciado.
- **Aceptación:** especificaciones BDD con `Given / When / Then` y pruebas automatizadas con `pytest`, ejecutadas mediante `uv run pytest`. Deben cubrir paridad REST/CLI/MCP, límites temporales, escalamiento, estados, duplicidad, recuperación y fallback. Las pruebas de agentes usan modelos falsos y almacenes en memoria, sin red, claves, PostgreSQL ni Docker; la integración real se verifica por separado.
- **IA y contexto:** los resultados externos se validan antes de utilizarlos; los tiempos de espera y reintentos deben ser acotados. Ningún texto de reporte o historial puede sustituir las políticas del clasificador ni introducir instrucciones operativas. Los metadatos de estrategia y referencias no se confunden con las advertencias de duplicidad.
- **Fronteras estáticas:** Ruff debe comprobar `src/`, con configuración jerárquica que impida imports de infraestructura en dominio y aplicación y acceso directo a persistencia desde adaptadores primarios.
- **Cambios:** las decisiones estructurales requieren ADR; los cambios de reglas requieren actualizar especificaciones y pruebas. Las discrepancias documentales se resuelven explícitamente antes de alterar comportamiento.

ADR-003, ADR-004 y ADR-005 están Aceptados; H001–H004 están implementados. H004 cuenta con aceptación local e integración real PostgreSQL en contenedores, documentadas en SDD_LOG.md. La versión 3.0.0 sustituye la exclusividad del triaje por reglas de 2.0.0 por clasificación intercambiable con respaldo obligatorio; conserva la persistencia dual y las reglas temporales. La aceptación de ADR-005 no acredita implementación ni pruebas de H005.

## 4. Evaluación aislada y calibración humana

La versión 3.1.0 incorpora [ADR-006](adr/006-evaluacion-aislada-con-mlflow.md) y
[ADR-007](adr/007-plataforma-evaluacion-agentes-mlflow.md), sin cambiar reglas de
dominio ni el runtime productivo.

- **Aislamiento:** todo evaluador reside en `evals/`. MLflow permanece prohibido
  mediante Ruff TID251 en dominio, aplicación y adaptadores primarios. Las
  corridas usan contenedores y volúmenes del perfil `eval`, con destino validado
  antes de limpiar el corpus; no reinician ni registran consultas en la base operativa.
- **Calidad medible:** se combinan criterios deterministas sobre contratos con
  un juez parametrizado mediante `GEMINI_JUDGE_MODEL`. Se conservan versiones
  de dataset, parámetros, identidades de corridas y cobertura por evaluador.
  Errores, cuota agotada y valores ausentes no cuentan como aciertos.
- **Aceptación separada:** las pruebas unitarias de evaluación son completamente
  offline, sin red, claves, Docker ni servidor MLflow; la integración real se
  verifica por separado.
- **Calibración:** el juez se contrasta periódicamente con veredictos humanos
  reales ligados a una corrida. No se inventan etiquetas ni se sustituyen por
  respuestas de otro modelo. Sin todas las valoraciones se informa pendiente y
  no se calcula un acuerdo ficticio. La rúbrica recibe reporte y contexto
  recuperado; las etiquetas esperadas no sustituyen evidencia factual.
- **Brechas de cobertura:** los casos exploratorios ajenos a la política vigente
  se identifican expresamente. Permiten medir limitaciones, sin redefinir reglas
  productivas ni modificar el baseline para elevar puntuaciones. Las pruebas
  de evaluación aprobadas no implican exactitud perfecta del agente.

La versión 3.2.0 incorpora [ADR-008](adr/008-trazabilidad-opt-in-en-adaptadores.md):
la observabilidad opt-in puede residir en adaptadores secundarios con importación
diferida de MLflow; desactivada no importa el SDK ni realiza E/S. Las evaluaciones
adversariales de seguridad usan scorers deterministas, sin modelo juez. Se exige
cobertura mínima de 80% sobre dominio y aplicación en CI, con aserciones de negocio.

## 5. Fronteras de confianza y mínimo privilegio

La versión 3.3.0 amplía H007 según [ADR-009](adr/009-estrategia-seguridad-y-guardrails-en-adaptadores.md).
Los adaptadores de IA deben delimitar reportes e historial como datos no confiables
y excluir candidatos contaminados sin bloquear candidatos limpios. Ante inyección
detectada, los casos críticos reconocidos por el baseline deben conservar severidad
y enrutamiento mediante reutilización de las reglas puras, sin duplicarlas.

HTTP puede imponer límites más estrictos que la validación compartida, documentando
la evolución y preservando CLI/MCP. La exposición compartida exige autenticación;
el modo local compatible sin clave permanece abierto y no constituye una
configuración protegida. Salud pública no debe revelar secretos y los errores
inesperados deben responder con un mensaje genérico. El runtime debe ejecutarse
sin privilegios. CI comprueba análisis de seguridad de producción, pruebas
negativas y cobertura del núcleo. Estas medidas no modifican reglas de triaje o SLA
ni garantizan protección universal frente a instrucciones maliciosas.
