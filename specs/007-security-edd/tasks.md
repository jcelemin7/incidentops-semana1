# Tareas

- [x] S001 Verificar base y registrar decisión de observabilidad y constituciones.
- [x] S002 Crear skills security-auditor y qa-test-auditor para Codex.
- [x] S003 Implementar y probar trazabilidad opt-in; verificar spans persistidos.
- [x] S004 Crear seis casos, scorers y runner; ejecutar RED real y pruebas MCP negativas.
- [x] S005 Implementar guardrails de duplicados y controles MCP con pruebas GREEN.
- [x] S006 Comparar corridas reales antes/después, inspeccionar spans y controles benignos.
- [x] S007 Añadir pytest-cov y pruebas de contratos que mantengan cobertura del núcleo >=80%.
- [x] S008 Configurar y validar Quality Gate local sin servicios ni credenciales.
- [x] S009 Documentar evidencia técnica, límites, privacidad y ausencia de cambios al núcleo.

La corrida real final `0686370e1920437bbdf1dc028dd842a5` completa seis casos,
sin respaldos, con cobertura completa y los controles benignos preservados.
La referencia anterior conserva cinco respaldos y no acredita resistencia del
modelo. La validación local completa alcanza 342 pruebas y 99.54% de cobertura.
El workflow remoto no se ha ejecutado; requiere publicación posterior.
