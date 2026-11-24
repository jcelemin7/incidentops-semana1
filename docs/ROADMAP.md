# Roadmap de IncidentOps

Borrador de evolución de producto y operaciones. Los hitos describen resultados esperados; no implican funcionalidades ya disponibles ni fechas comprometidas.

## H001 — Triaje multi-interfaz

Clasificar y enrutar reportes de forma determinista desde web y terminal, para consumo inmediato y sin persistencia.

**Resultado esperado:** un mismo reporte obtiene una clasificación y un enrutamiento consistentes en ambas interfaces, sin quedar registrado.

## H002 — Resumen de incidentes activos

Consultar desde web y terminal los incidentes actualmente activos, identificar incumplimientos de SLA y filtrar por componente.

**Resultado esperado:** obtener una visión consistente de los incidentes activos y sus incumplimientos, tanto global como por componente.

## H003 — Ciclo de vida, duplicados y SLA

Registrar incidentes entrantes de forma persistente, advertir cuando exista otro equivalente abierto y auditar su SLA en cualquier instante de referencia.

**Resultado esperado:** conservar los incidentes registrados, recibir advertencias de posibles duplicados abiertos y consultar su situación de SLA para el instante elegido.

## H004 — Persistencia relacional dedicada y runtime en contenedores

Preparar el servicio para una ejecución reproducible en contenedores con una base de datos relacional dedicada y un chequeo real de conectividad operativa.

**Resultado esperado:** reproducir la puesta en marcha y comprobar que el servicio puede conectarse efectivamente a la base de datos, más allá de que esté iniciado.
