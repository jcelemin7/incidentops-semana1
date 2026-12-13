# ADR-006: Laboratorio de evaluación aislado con MLflow

- **Estado**: Aceptado
- **Reemplazado parcialmente por**: [ADR-008](008-trazabilidad-opt-in-en-adaptadores.md), respecto a la instrumentación opt-in en adaptadores secundarios; el aislamiento permanece vigente.
- **Fecha**: 2026-12-05
- **Autor(es)**: Equipo IncidentOps
- **Reemplaza a**: Ninguno; complementa ADR-004 y ADR-005 sin cambiar el runtime de aplicación.

---

## 1. Contexto y Problema

IncidentOps necesita comparar sus detectores sobre datos de referencia y conservar
resultados inspeccionables. Los experimentos requieren reiniciar su corpus y
ejecutar modelos externos; compartir almacenamiento con la aplicación pondría en
riesgo los incidentes registrados y contaminaría las mediciones.

La decisión estructural es dónde ejecutar y persistir esa evaluación. El dominio,
los casos de uso y los contratos de detección existentes deben permanecer
independientes de MLflow. La topología experimental necesita aprobación previa
conforme a la Constitución, aunque no sustituya la topología operativa.

## 2. Opciones Consideradas

1. **Opción A — Base de evaluación separada en el servidor PostgreSQL operativo**:
   - *Ventajas*: Menor consumo de recursos y reutilización de administración y respaldos.
   - *Desventajas*: Comparte proceso, credenciales y capacidad; exige más controles para evitar interferencia y errores de destino durante reinicios del corpus.
2. **Opción B — PostgreSQL y MLflow dedicados bajo un perfil experimental**:
   - *Ventajas*: Separa contenedores, bases y volúmenes; permite activar y reiniciar el laboratorio sin alterar la aplicación. Los resultados quedan en un servidor local inspeccionable.
   - *Desventajas*: Añade servicios, almacenamiento y configuración; exige mantener versiones compatibles y gestionar cuotas del proveedor al ejecutar experimentos.

## 3. Decisión Arquitectónica

Se adopta la **opción B**. Un perfil `eval` agrupa PostgreSQL con pgvector y MLflow
autohospedado, con volúmenes exclusivos y puertos publicados en loopback. La
aplicación mantiene sus servicios y almacenamiento existentes.

La evaluación reside fuera de `src/`, reutiliza puertos y adaptadores existentes
y depende de MLflow como herramienta de desarrollo. Ningún módulo Python de
producción incorpora instrumentación o dependencias de evaluación.

Toda operación de reinicio valida una base PostgreSQL con nombre terminado en
`_eval`, distinta del origen operativo; además comprueba la identidad real de la
base antes de limpiar tablas. Las mediciones conservan las estrategias originales
y explicitan sus equivalencias, sin modificar expectativas para favorecer un
detector. El juez complementa los criterios deterministas y requiere revisión.

## 4. Consecuencias y Trade-offs

- **Positivas**: Aísla datos y recursos, conserva resultados comparables y mantiene las fronteras hexagonales. Permite pruebas del laboratorio sin servicios reales mediante dobles.
- **Negativas / Trade-offs**: Aumenta el consumo local y la superficie de configuración. Las llamadas a modelos tienen costo/cuota y variabilidad; ocho casos no demuestran calidad general. Los veredictos del juez no constituyen verdad de referencia.
