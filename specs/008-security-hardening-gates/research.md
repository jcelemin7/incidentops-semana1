# Research: fronteras de seguridad

## Piso crítico y recuperación

**Decision**: reutilizar `classify_incident_report` solo ante detección directa o
indirecta y baseline P0. Reconstruir clasificación completa cuando difiere para
no conservar componente/clave/explicación incoherentes. Cuarentena por candidato.
**Rationale**: preserva reglas y utilidad; candidatos recuperados y usados difieren.
**Alternatives considered**: veto global del historial (falso positivo ya observado),
copiar reglas al adaptador (deriva), guardián externo (ADR-009).

## HTTP y CORS

**Decision**: dependencia de autenticación en todas las operaciones y alias,
comparación UTF-8 con hmac; Field/Path para techo de transporte. Handler genérico
invocado desde middleware interior a CORS.
**Rationale**: evita bypass de alias, errores Unicode y pérdida de CORS en500.
**Alternatives considered**: auth global bloquearía salud; solo handler externo
perdería CORS; límites compartidos cambiarían innecesariamente CLI/MCP.

## Imagen y observabilidad

**Decision**: base común sin SDK experimental, usuario appuser, target tracing con
grupo eval y target production final/default; Compose selecciona target explícito.
**Rationale**: propagar flag no instala MLflow; URI dentro de red es mlflow:5000.
**Alternatives considered**: SDK siempre instalado (contradice aislamiento), flag
sin variante (observabilidad inoperante). UID y permisos se comprueban en ejecución.

La comprobación de la variante detectó HTTP403 por defensa DNS rebinding de
MLflow. Se autoriza explícitamente el Host interno mlflow:5000 y loopback local,
sin desactivar esa defensa ni admitir todos los hosts. Se conserva el volumen.

Investigación local de código y compatibilidad completada; no quedan decisiones
críticas abiertas. No se incorporan dependencias nuevas ni cambios de motor.

## Análisis de consistencia previo a implementación

Requisitos FR-001/002→T003/T004; FR-003→T005; FR-004/005/006→T006/T007/T008;
FR-007/008→T009; FR-009→T002/T003/T010/T011. SC-001/002/003→T010;
SC-004→T011. Los seis campos restringidos de data-model.md tienen cita canónica
y tarea de implementación T007. Checklist16/16. Sin requisitos huérfanos,
contradicciones constitucionales ni ambigüedades críticas. La evolución HTTP se
refleja en especificaciones001/003 y conserva límites CLI/MCP.
