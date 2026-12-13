# ADR-008: Trazabilidad opt-in en adaptadores secundarios

- **Estado**: Aceptado
- **Fecha**: 2026-12-12
- **Autor(es)**: Equipo IncidentOps
- **Reemplaza a**: ADR-006 parcialmente, respecto a la ausencia de instrumentación productiva; complementa ADR-007.

## 1. Contexto y Problema

Las trazas externas muestran entradas y resultados, pero no las fronteras entre
recuperación, datos externos y decisiones del agente. ADR-006 prohibía instrumentar
módulos productivos. Se debe ubicar la observabilidad conservando el núcleo
independiente y el funcionamiento del runtime sin MLflow instalado.

## 2. Opciones Consideradas

1. **Opción A — Instrumentación exclusivamente desde el laboratorio**:
   - *Ventajas*: Mantiene el aislamiento y elimina dependencias opcionales productivas.
   - *Desventajas*: Exige envolver cada consumidor; REST, CLI y MCP carecen de observación uniforme.
2. **Opción B — Instrumentación opcional en adaptadores secundarios**:
   - *Ventajas*: Observa el mismo grafo desde cualquier interfaz y adjunta atributos de seguridad junto a la decisión.
   - *Desventajas*: Introduce estado global de autologging y exportación de reportes; requiere activación explícita y manejo de fallos.

## 3. Decisión Arquitectónica

Se adopta la opción B. Los adaptadores secundarios pueden importar MLflow de
forma diferida cuando `MLFLOW_TRACING_ENABLED` esté activo. La configuración es
idempotente, respeta el destino explícito y sus fallos no interrumpen el negocio.
El valor predeterminado es false; MLflow sigue como dependencia de desarrollo y
evaluación, ausente de la imagen productiva.

Dominio, aplicación y adaptadores primarios mantienen TID251. Datasets,
evaluadores y reinicios del corpus permanecen en `evals/`. Se conserva el
aislamiento de servicios y volúmenes de ADR-006 y la plataforma de ADR-007.

## 4. Consecuencias y Trade-offs

- **Positivas**: Visibilidad de nodos, llamadas y guardrails sin cambiar entidades ni puertos; funcionamiento offline con trazas desactivadas.
- **Negativas / Trade-offs**: Autologging afecta al proceso; solo se exportan datos apropiados para el destino configurado. Una traza no acredita corrección ni elimina riesgos de inyección.
