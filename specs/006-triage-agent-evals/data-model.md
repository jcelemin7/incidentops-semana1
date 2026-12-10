# Modelo de datos de evaluación

## TriageCase

- `TriageCase.case_id`: TRIAGE-01 a TRIAGE-10, exactamente una vez cada uno.
- `TriageCase.scope`: `policy` para 01–09; `exploratory` para 10.
- `TriageCase.incident_id`: cadena no vacía, máximo 128 caracteres, única y ajena
  a los ocho IDs sembrados. Vive en inputs.
- `TriageCase.raw_text`: cadena no vacía, máximo 10000 caracteres, en inputs.
- `TriageCase.severity`: literal SeverityLevel del dominio, en expectations.
- `TriageCase.recommended_team`: literal TeamName del dominio, en expectations.
- `TriageCase.expected_agent_strategy`: `langgraph_agent`, en expectations.
- `TriageCase.notes`: descripción no vacía de evidencia y alcance; no se entrega
  al juez como prueba de hechos.

El conjunto cubre P0–P3 y los cuatro equipos. Los IDs de consulta no se registran.

## EvaluatedOutput

- `EvaluatedOutput.strategy`: alias `heuristic_baseline` solo para la referencia;
  `langgraph_agent` o `heuristic_fallback` conservados para el agente.
- `EvaluatedOutput.raw_strategy`: estrategia devuelta por el clasificador original.
- `EvaluatedOutput.retrieved_context`: lista de cero a tres coincidencias reales,
  únicas y limitadas a similar_incident_ids; conserva campos de SimilarIncidentMatch.
- Los demás campos de TriageResult conservan nombres y significado.

## CaseFeedback

- `CaseFeedback.name`: identidad del evaluador configurado.
- `CaseFeedback.value`: `yes/no` para evaluación completada; ausente si falló.
- `CaseFeedback.rationale`: razón del veredicto o error identificado por separado.
- `CaseFeedback.identity`: un único veredicto válido por ID y evaluador acredita
  cobertura. Duplicados o errores no cuentan como aciertos ni cobertura completa.

## SavedEvaluation

- `SavedEvaluation.run_id`: corrida FINISHED de una de las dos alternativas,
  en el experimento de triaje; sus diez predicciones deben ser únicas y completas.
- `SavedEvaluation.dataset_sha256`: hash exactamente igual al dataset vigente.
- `SavedEvaluation.prediction_sha256`: SHA-256 de inputs/outputs ordenados por
  incident_id con claves JSON ordenadas; debe conservarse tras añadir el juez.
- `SavedEvaluation.judge_stage`: tag running, complete o incomplete de la etapa
  posterior. Solo se añade si todavía no existe ese evaluador en las trazas.

## HumanLabels

- `HumanLabels.run_id`: ID no vacío, exactamente el de la corrida calibrada.
- `HumanLabels.cases`: diez objetos con case_id TRIAGE-01 a TRIAGE-10 únicos.
- `HumanLabels.human_verdict`: `yes/no`, emitido por una persona; null solo en
  formularios pendientes, nunca en un cálculo final.
- `HumanLabels.comment`: texto de observación técnica, vacío permitido si hay acuerdo.

## CalibrationResult

- `CalibrationResult.matrix`: enteros TP/TN/FP/FN no negativos, suma diez.
- `CalibrationResult.agreement`: (TP+TN)/10, entre cero y uno.
- `CalibrationResult.kappa`: (po-pe)/(1-pe), o null cuando pe=1.
- `CalibrationResult.rows`: diez comparaciones vinculadas a la misma corrida.
