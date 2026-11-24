# ADR-001: Persistencia inicial con SQLite estándar

- **Estado**: Aceptado
- **Fecha**: 2026-11-24
- **Autor(es)**: Equipo IncidentOps, redacción asistida por Codex
- **Reemplazado parcialmente por**: ADR-004, respecto a la exclusividad de SQLite

---

## 1. Contexto y Problema

La primera persistencia operativa de IncidentOps usa SQLite estándar. Este registro
formaliza esa elección ya implementada; su fecha corresponde a la documentación,
sin atribuir existencia previa al ADR. Se necesita persistencia local sencilla,
manteniendo el núcleo desacoplado del motor.

---

## 2. Opciones Consideradas

1. **Opción A — SQLite embebido**:
   - *Ventajas*: operación local sin servidor, pruebas aisladas y biblioteca estándar.
   - *Desventajas*: escritura concurrente limitada y almacenamiento ligado al proceso o archivo.
2. **Opción B — PostgreSQL dedicado desde el inicio**:
   - *Ventajas*: servicio de datos independiente y mejores posibilidades de operación concurrente.
   - *Desventajas*: requiere servidor, controlador, credenciales y mantenimiento adicional.

---

## 3. Decisión Arquitectónica

Se registra la opción A como base inicial, con `sqlite3` estándar y sin ORM.
La persistencia permanece detrás de puertos y adaptadores. La exclusividad del
motor queda sustituida parcialmente por ADR-004; SQLite continúa siendo válido
para desarrollo local y pruebas.

## 4. Consecuencias y Trade-offs

- **Positivas**: arranque local sencillo y menor costo operativo inicial.
- **Negativas / Trade-offs**: un despliegue con servidor relacional dedicado exige otra decisión y validación de compatibilidad.
