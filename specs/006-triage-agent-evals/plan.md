# Implementation Plan: Evaluación del agente de triaje

**Branch**: `006-triage-agent-evals` | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

## Summary

Reutilizar el laboratorio de duplicados para comparar dos clasificadores mediante
puertos existentes, sin cambios Python en `src/`. Capturar contexto factual en un
decorador del almacén, registrar cuatro evaluadores y calibrar el juez contra
diez etiquetas humanas vinculadas a una corrida explícita.

## Technical Context

- **Language/Version**: Python >=3.10 gestionado con uv.
- **Primary Dependencies**: MLflow 3.18.0 y adaptadores LangGraph/Gemini existentes.
- **Storage**: PostgreSQL/pgvector dedicado, MLflow con SQLite; JSON para referencia
  y etiquetas. Sin nuevas dependencias ni motores productivos.
- **Testing**: pytest con dobles de red, seguimiento, almacén y clasificadores.
- **Target Platform**: Desarrollo Windows/Linux, servicios Compose del perfil eval.
- **Project Type**: Herramientas experimentales ejecutables desde la raíz.
- **Performance Goals**: Diez casos por alternativa, concurrencia uno y espera
  finita del juez; no se establece una latencia garantizada del proveedor.
- **Constraints**: Credenciales y reportes temporales fuera de Git; corpus fijo;
  contexto limitado a tres referencias; evaluación real separada de pytest.
- **Scale/Scope**: Dos corridas, cuatro evaluadores y diez valoraciones humanas.

## Constitution Check

| Puerta | Antes de investigación | Tras diseño |
| --- | --- | --- |
| Dominio y baseline intactos | Cumple | Cumple; solo composición evaluativa |
| ADR previo a gobernanza | Cumple | ADR-006 y ADR-007; Constitución 3.1.0 |
| Aislamiento y destinos validados | Cumple | Se reutiliza prepare_eval_environment |
| Pruebas offline | Cumple | Dobles y bloqueo de conexiones |
| Evidencia factual y humana real | Cumple | Contexto capturado y corrida ligada |
| Cuota y resultados incompletos | Cumple | Cobertura por caso, errores y pendiente |

No se requieren excepciones. TRIAGE-10 es exploratorio y no cambia la regla P1.

## Project Structure

### Documentation (this feature)

`spec.md`, `research.md`, `data-model.md`, `contracts/evaluation.md`,
`quickstart.md`, `tasks.md` y `checklists/requirements.md`.

### Source Code (repository root)

```text
evals/
  datasets/triage_golden.json
  scorers/triage_scorers.py
  run_triage_eval.py
  calibrate_triage.py
tests/test_week4_triage_evals.py
EVALS_LOG.md
```

**Structure Decision**: Reutilizar siembra, inspección y agregación existentes;
el nuevo código permanece fuera de las capas productivas.

## Diseño de ejecución

1. Validar referencia y configuración antes de crear recursos. Sembrar una sola
   vez por comparación y prestar el mismo entorno a ambos clasificadores.
2. Adaptar `RuleBasedTriageClassifier(strategy="heuristic")` en evaluación a
   `heuristic_baseline`, conservando `raw_strategy`. El agente conserva su estrategia.
3. Decorar `IncidentSemanticSearchPort`: almacenar resultados por ID de consulta
   bajo bloqueo y extraer únicamente referencias que el agente conservó. No
   trasladar contexto entre casos ni escribir consultas en repositorios.
4. Aplicar `mlflow.trace` a la frontera `predict_fn(incident_id, raw_text)`.
   El juez recibe inputs y outputs con contexto; no recibe etiquetas como hechos.
5. Registrar medias, cobertura y errores por ID y evaluador. Un `yes` con error,
   veredictos duplicados o casos ausentes no acreditan cobertura.
6. La calibración carga una corrida completa, valida diez etiquetas y calcula
   matriz, acuerdo y kappa opcional. El formulario humano no incluye veredictos
   del juez para reducir anclaje. Las etiquetas faltantes quedan pendientes.
7. Si la cuota impide valorar, conservar las predicciones y completar después
   únicamente el juez mediante trazas existentes. Se valida fuente, versión y
   huella de inputs/outputs antes y después, sin reclasificar ni duplicar jueces.

## Complexity Tracking

Sin violaciones constitucionales. El decorador de contexto y la calibración pura
son las únicas piezas nuevas de soporte; se evita instrumentación productiva.
