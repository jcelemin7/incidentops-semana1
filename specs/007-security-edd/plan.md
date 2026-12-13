# Plan técnico

ADR-008 habilita observación opcional en outbound; dominio y aplicación quedan
intactos. Las skills reutilizables se alojan en `.agents/skills/` para Codex.

1. Añadir configuración idempotente y diferida de trazas a la composición y constructores de agentes.
2. Crear dataset adversarial de seis casos, scorers deterministas, runner aislado y pruebas MCP negativas; conservar evidencia RED antes de corregir.
3. Sanear y delimitar entradas en outbound; aplicar veto determinista a confirmaciones contaminadas y registrar atributos. Añadir solo lectura y advertencias en MCP.
4. Ejecutar GREEN offline y comparar MLflow real con configuración idéntica, retirando las semillas envenenadas al terminar.
5. Medir cobertura con pytest-cov y ampliar casos de negocio; configurar CI reproducible y revisar privacidad e integridad.

La evaluación utiliza `db-eval:5434` desde el host y no modifica el origen
operativo. La función de persistencia ausente actualmente lanza RuntimeError;
se prueba ese contrato sin introducir una excepción nueva solo por su nombre.
