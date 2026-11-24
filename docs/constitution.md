# Constitución de IncidentOps

**Estado:** Propuesta · **Fecha:** 2026-11-21

Define los principios de dominio, arquitectura y calidad del proyecto. `AGENTS.md` conserva las instrucciones operativas de contribución; el [roadmap](ROADMAP.md) describe los hitos de producto.

## 1. Dominio determinista único

El dominio es la única autoridad sobre clasificación, severidad, enrutamiento, estados, SLA y correlación. Las mismas entradas y el mismo instante de referencia deben producir el mismo resultado. Los adaptadores y la aplicación reutilizan estas reglas sin reimplementarlas.

El triaje prioriza impacto y evidencia sobre urgencia expresada; la exposición de datos entre organizaciones tiene precedencia. La política vigente es:

| Severidad | Criterio de triaje | Presupuesto SLA | Calendario |
| --- | --- | --- | --- |
| P0 | Interrupción sistémica de pagos o exposición entre organizaciones | 60 min | 24/7 |
| P1 | Saturación de conexiones de BD compartida >90% con evidencia de degradación | 240 min | 24/7 |
| P2 | Impacto individual o degradación no crítica; provisional ante evidencia insuficiente | 480 min | Hábil |
| P3 | Solicitud cosmética o mantenimiento preventivo de certificados en staging | 1440 min | Hábil |

- **Horario hábil:** lunes a viernes, 08:00–18:00; sin calendario de festivos por ahora. Las fechas deben ser compatibles; cuando incluyen zona, la de creación determina el calendario.
- **Escalamiento:** desde el 75% del presupuesto consumido mientras el incidente permanezca sin resolver, incluso si ya incumple el SLA. El tiempo de referencia es explícito.
- **Equipos válidos:** `Backend-Core`, `Platform-SRE`, `Data-DBA` y `Security-IAM`. La selección por componente y las excepciones de seguridad pertenecen al dominio.
- **Estados válidos:** `OPEN`, `IN_PROGRESS`, `ESCALATION_REQUIRED` y `RESOLVED`. Su interpretación y transiciones se centralizan en el núcleo.
- **Duplicados:** la clave determinista `componente:síntoma` identifica candidatos, no confirma equivalencia. Los casos desconocidos conservan una clave derivada del contenido; la equivalencia exige criterios de negocio explícitos.

## 2. Arquitectura Hexagonal

Se adopta como norma objetivo la arquitectura definida en [ADR-003](adr/003-arquitectura-hexagonal.md):

- `src/domain/`: núcleo puro, sin E/S ni dependencias de frameworks o persistencia.
- `src/application/`: casos de uso compartidos coordinados por `IncidentService` y puertos secundarios con `typing.Protocol`; depende del dominio.
- `src/adapters/inbound/`: adaptadores primarios REST y CLI. Un futuro MCP reutilizará los mismos casos de uso.
- `src/adapters/outbound/`: adaptadores secundarios intercambiables que satisfacen los puertos de la aplicación.

Las dependencias apuntan al núcleo. La composición e inyección de infraestructura quedan fuera de él; el triaje sin persistencia no requiere conexión a BD.

## 3. Gobernanza técnica y calidad

- **Entorno:** Python >=3.10, dependencias y ejecución gestionadas con `uv`.
- **Interfaces:** FastAPI y Pydantic v2 para REST; Typer para CLI. Sus modelos y validaciones de transporte permanecen en los adaptadores.
- **Persistencia:** `sqlite3` de la biblioteca estándar, sin ORMs pesados. Cualquier cambio de motor requiere su propio ADR previo, incluido el previsto en H004.
- **Aceptación:** especificaciones BDD con `Given / When / Then` y pruebas automatizadas con `pytest`, ejecutadas mediante `uv run pytest`. Deben cubrir paridad REST/CLI, límites temporales, escalamiento, estados y candidatos a duplicidad con datos reproducibles.
- **Cambios:** las decisiones estructurales requieren ADR; los cambios de reglas requieren actualizar especificaciones y pruebas. Las discrepancias documentales se resuelven explícitamente antes de alterar comportamiento.

ADR-003 está Aceptado y su primer corte H001 está implementado: dominio, aplicación, REST, CLI y aceptación con `pytest`. Los puertos secundarios y la persistencia quedan para los hitos que los requieran. Esta Constitución permanece como propuesta hasta su aprobación.
