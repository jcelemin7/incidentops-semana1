---
name: bdd-acceptance
description: Redactar escenarios de negocio Given/When/Then y traducirlos a aceptación pytest para features de IncidentOps, con paridad REST/CLI y resultados deterministas. Usar al especificar, aclarar o verificar comportamiento observable.
---

# Aceptación BDD de IncidentOps

Lee la especificación vigente y los contratos que ya existen. Mantén requisitos
de producto en `spec.md`, diseño en `plan.md` y unidades de implementación en
`tasks.md`; no copies la misma lista entre los tres documentos.

Para cada escenario:

1. Describe el contexto de negocio con Given, una acción observable con When
   y resultados verificables con Then. Usa identificadores estables y datos sintéticos.
2. Fija horas, zonas y valores esperados cuando intervenga SLA. No uses el reloj
   real para calcular expectativas ni invoques la función probada para obtenerlas.
3. Incluye éxito y errores relevantes: campos inválidos, ausencia de registros,
   límites de tiempo y fallos de infraestructura cuando formen parte del contrato.
4. Comprueba REST con `TestClient` y CLI con `CliRunner`: resultados equivalentes,
   estados HTTP, JSON, códigos de salida y separación de stdout y stderr.
5. Usa repositorios temporales o dobles del puerto para aislar escenarios; reserva
   las comprobaciones con servicios reales para integración identificada como tal.

Antes de implementar, señala contradicciones o expectativas ambiguas para
resolverlas. Automatiza los escenarios en `tests/test_spec_*.py`, parametriza
variantes relacionadas y ejecuta `uv run pytest -v`. Registra salidas reales y
comprobaciones pendientes; no afirmes que una prueba pasó si no se ejecutó.
