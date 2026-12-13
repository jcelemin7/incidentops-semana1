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

## H005 — Triaje agéntico con respaldo determinista

Clasificar severidad, componente, equipo y correlación comprendiendo el reporte y usando incidentes históricos similares como referencia, desde REST, CLI y MCP. Conservar el motor por reglas como respaldo automático cuando la clasificación con IA no esté disponible o resulte inválida.

**Resultado esperado:** interpretar reportes parafraseados, mostrar las referencias históricas utilizadas y continuar respondiendo ante fallos de IA o ausencia de historial, sin registrar el triaje directo.

## H006 — Evaluación sistemática de agentes

Comparar clasificadores por reglas y agentes mediante métricas exactas y calidad
de justificación, sobre una plataforma de evaluación autohospedada y aislada.
Contrastar periódicamente los veredictos automáticos con valoraciones humanas.

**Resultado esperado:** disponer de comparaciones reproducibles, identificar
degradaciones y conocer los desacuerdos del juez sin afectar datos operativos.

## H007 — Contención de entradas y calidad operacional

Contener instrucciones maliciosas en el triaje y la correlación de reportes,
limitar las operaciones de escritura y distinguir datos externos de instrucciones
confiables. Proteger el acceso compartido, acotar entradas y ejecutar el servicio
sin privilegios administrativos.

**Resultado esperado:** decisiones auditables, controles benignos preservados y
una compuerta automática de calidad con cobertura verificable del núcleo,
análisis de seguridad y evidencia reproducible de ataques y controles benignos.
