# Investigación: evaluación de triaje

## Plataforma y fronteras

- **Decisión**: Reutilizar MLflow 3.18.0, perfil eval y puertos existentes.
- **Motivo**: ADR-006 mantiene aislamiento; ADR-007 compara cuatro plataformas.
- **Alternativas**: Nueva plataforma o instrumentación productiva añaden operación
  y acoplamiento sin resolver una necesidad de esta evaluación.

## Contrato real y contexto

- **Decisión**: Baseline con argumento `strategy`, alias solo al serializar.
- **Motivo**: `strategy_name` no pertenece al constructor vigente; el cambio de
  nombre evaluativo no exige alterar el dominio.
- **Decisión**: Capturar las coincidencias mediante un decorador del puerto
  semántico, indexadas por ID de consulta, y filtrar con similar_incident_ids.
- **Motivo**: El resultado productivo contiene IDs, no el texto que sustenta la
  explicación. El juez necesita esa evidencia sin recibir verdades esperadas.
- **Alternativa**: Volver a buscar después de clasificar podría devolver un
  contexto distinto y no permite auditar lo realmente utilizado.

## SDK de evaluación y cuota

- **Decisión**: Frontera externa trazada y concurrencia uno para filas y scorers.
- **Motivo**: Conserva las entradas/salidas completas y evita depender de una
  traza interna de Google como raíz de la evaluación.
- **Decisión**: Agregación explícita yes/no y cobertura por caso/evaluador.
- **Motivo**: MLflow convierte veredictos a números y excluye errores de algunas
  medias. Una media alta sin cobertura completa no acredita calidad global.
- **Límite verificado**: make_judge admite inference_params, pero no expone
  número de reintentos. El Gateway instalado usa diez reintentos y espera HTTP
  de 300 segundos por defecto; el timeout del scorer no cancela el hilo subyacente.
- **Operación**: No usar monkeypatch de MLflow en código entregable. Una corrida
  completa de triaje requiere veinte valoraciones nominales del juez; no consumir
  otra en un preflight de generación ni repetir duplicados sin necesidad.
- **Recuperación**: La API pública permite reevaluar outputs precomputados o
  trazas existentes. Cualquier consolidación posterior debe declarar sus fuentes;
  no cambia la cobertura original de corridas incompletas.

## Calibración

- **Decisión**: Diez etiquetas reales yes/no asociadas al run_id del agente.
- **Motivo**: Evita mezclar salidas estocásticas de distintas corridas o atribuir
  veredictos automáticos a personas.
- **Cálculo**: TP, TN, FP y FN con denominador diez; kappa no definido cuando pe=1.
- **Revisión**: Presentar primero explicaciones sin veredicto del juez reduce anclaje.

## Alcance de referencia

TRIAGE-10 conserva P1/Platform-SRE como expectativa exploratoria de Ingress,
sin ampliar la política productiva P1 de saturación de BD. Las consultas de
checkout describen impacto compartido explícito: el historial no lo inventa.
No hay decisiones de diseño pendientes ni cambios de reglas productivas.
