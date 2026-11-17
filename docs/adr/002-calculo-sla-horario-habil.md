# ADR-002: Cálculo de SLA en horario hábil mediante intervalos diarios

- **Estado**: Propuesto
- **Fecha**: 2026-11-17
- **Autor(es)**: Jorge Celemin
- **Componentes Afectados**: [`src/sla_calculator.py`, `src/incident_repository.py` (integración existente), `src/models.py` (contrato conservado)]

---

## 1. Contexto y Problema

El cálculo actual de `evaluate_sla_status` contabiliza tiempo continuo para todas las severidades, sin aplicar la configuración `operates_24x7` de la política SLA. Esto sobreestima el tiempo consumido por incidentes P2 y P3 durante noches y fines de semana, y puede provocar incumplimientos y escalaciones incorrectos.

Las reglas de negocio son: P0 y P1 consumen tiempo continuo (24/7); P2 y P3 consumen únicamente minutos de lunes a viernes entre las 08:00 y las 18:00. No se excluyen festivos, pues no existe un calendario de festivos definido para el taller.

Se debe preservar la firma `evaluate_sla_status(incident: Incident, reference_time: datetime) -> SLAEvaluation`, los atributos del modelo `SLAEvaluation` y la integración con el repositorio. Solo se permiten librerías estándar de Python. El cálculo debe ser determinista, explícito en sus límites temporales y verificable con pruebas reproducibles.

El tiempo termina en `resolved_at` cuando el incidente está resuelto; en caso contrario, termina en `reference_time`. Una resolución y un estado inconsistentes deben identificarse como error de datos, sin corregirse silenciosamente. Las fechas deben usar una zona horaria coherente y tipos de fecha compatibles.

---

## 2. Opciones Consideradas

1. **Opción A — Restar períodos no laborables al tiempo total**:
   - *Ventajas*: Parte de la duración total y puede resultar intuitiva en casos simples.
   - *Desventajas*: Complica los cruces parciales de jornada, fines de semana y múltiples días; aumenta el riesgo de restar intervalos incorrectamente.
2. **Opción B — Recorrer minuto a minuto el período**:
   - *Ventajas*: Fácil de entender conceptualmente y permite verificar cada minuto.
   - *Desventajas*: Complejidad proporcional al número de minutos transcurridos; trabajo innecesario para incidentes de larga duración.
3. **Opción C — Sumar intersecciones con intervalos hábiles diarios**:
   - *Ventajas*: Cálculo determinista, legible y verificable; complejidad O(D), donde D es el número de días calendario recorridos; no necesita dependencias externas.
   - *Desventajas*: Requiere tratar explícitamente límites de jornada, fines de semana, fechas inválidas y resolución.

---

## 3. Decisión Arquitectónica

Se adopta la **opción C**. La política SLA existente determina la modalidad mediante `operates_24x7`:

- **P0/P1**: minutos transcurridos entre inicio y fin, sin excluir horarios.
- **P2/P3**: para cada día laborable del intervalo, calcular la intersección entre `[inicio, fin)` y la ventana diaria `[08:00, 18:00)`; sumar únicamente las duraciones positivas. Sábados y domingos aportan cero minutos. La complejidad es **O(D)** en tiempo y **O(1)** en memoria adicional.

El intervalo se trata como semiabierto para evitar doble conteo en los límites. Un incidente creado antes de las 08:00 comienza a consumir SLA a las 08:00; uno creado a las 18:00 o después espera hasta el siguiente día laborable. La evaluación a las 18:00 incluye el tiempo trabajado hasta ese instante, pero no minutos posteriores.

Se conserva la precisión del contrato actual en **minutos completos** y se preserva el valor negativo de minutos restantes para expresar exceso del SLA. El umbral preventivo se alcanza al consumir **al menos el 75%** del tiempo permitido. `requires_escalation` permanece activo para todo incidente **abierto** desde ese umbral, incluso si `is_breached` pasa a verdadero; se desactiva al resolver el incidente. La bandera `is_breached` conserva el incumplimiento histórico de un incidente resuelto fuera de plazo.

Para evitar ambigüedades en el vencimiento, se establece: un incidente **abierto** que alcanza exactamente el 100% de su presupuesto se considera vencido (`is_breached = True`); un incidente **resuelto exactamente en el límite** se considera cumplido (`is_breached = False`). Una resolución posterior al límite constituye incumplimiento. Esta distinción deberá verificarse mediante pruebas específicas.

La función de evaluación no envía alertas ni modifica el estado del incidente: únicamente devuelve `SLAEvaluation`. La capa que consume ese resultado decide las acciones de notificación y gestión.

```mermaid
flowchart TD
    A["evaluate_sla_status: incidente y fecha de referencia"] --> B["Validar fechas, estado y resolución"]
    B --> C["Obtener regla SLA por severidad"]
    C --> D{"¿operates_24x7?"}
    D -->|Sí: P0 y P1| E["Calcular minutos continuos"]
    D -->|No: P2 y P3| F["Recorrer días del intervalo"]
    F --> G{"¿Lunes a viernes?"}
    G -->|Sí| H["Sumar intersección con 08:00 a 18:00"]
    G -->|No| I["Sumar cero minutos"]
    H --> J["Siguiente día, si existe"]
    I --> J
    J --> F
    F -->|Días agotados| K["Minutos consumidos"]
    E --> K
    K --> L["Calcular porcentaje y minutos restantes"]
    L --> M["Evaluar vencimiento según estado y límite"]
    M --> N{"¿Incidente abierto y consumo >= 75%?"}
    N -->|Sí| O["requires_escalation = True"]
    N -->|No| P["requires_escalation = False"]
    O --> Q["Devolver SLAEvaluation"]
    P --> Q
```

---

## 4. Consecuencias e Impacto

- **Positivas**: El tiempo consumido corresponde a la política de cada severidad; se evitan vencimientos ficticios fuera de jornada; el cálculo es determinista, O(D), y no agrega dependencias; se mantienen la firma, el modelo de respuesta y los consumidores existentes. El escalamiento no desaparece cuando un incidente abierto supera el 100%.
- **Negativas / Trade-offs**: Recorrer días sigue costando tiempo proporcional a D; no se contemplan festivos, calendarios regionales ni jornadas configurables; los cambios de horario por zona y las fechas inconsistentes exigen validaciones explícitas. Mantener el escalamiento activo después del vencimiento cambia el comportamiento anterior, por lo que sus consumidores deben revisarse para evitar notificaciones duplicadas. La política de límite exacto para abiertos y resueltos debe quedar alineada con el negocio.
- **Verificación**: Ejecutar pruebas deterministas que cubran: P0/P1 durante noches y fines de semana; P2/P3 creados antes de las 08:00, después de las 18:00 y en sábado; cruces viernes-lunes y varios fines de semana; límites exactos de las 08:00 y 18:00; consumo justo antes, exactamente en y después del 75% y del 100%; incidentes abiertos y resueltos en el instante de vencimiento; resolución tardía y fechas inconsistentes. Como casos de referencia: un P2 creado viernes 17:00 y evaluado lunes 09:00 consume 120 minutos; uno creado sábado y evaluado lunes 09:00 consume 60 minutos. Comprobar que `SLAEvaluation` conserva todos sus atributos y que el repositorio sigue consumiéndolo sin cambios.
