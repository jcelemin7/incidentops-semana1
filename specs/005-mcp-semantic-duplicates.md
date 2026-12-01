# MCP y advertencias de duplicidad semántica

**Relación con H005:** Este documento regula búsqueda y advertencias de duplicidad. [Triaje agéntico](005-langgraph-triage-agent/spec.md) incorpora clasificación con IA como responsabilidad separada, conservando los filtros y el respaldo de este detector.

## Alcance

MCP comparte los casos de uso de REST y CLI. La búsqueda semántica y la
verificación de candidatos son adaptadores opcionales: generan advertencias,
sin fusionar incidentes ni cambiar severidad, componente, equipo, identidad o SLA.
La clave léxica sigue siendo determinista y el dominio permanece sin E/S.

## Comportamiento

- Registrar conserva el contrato existente, incluidos is_duplicate y duplicate_of.
- La similitud recupera hasta cinco candidatos abiertos, excluyendo el propio ID.
  Para detección se usa similitud mínima 0.50; buscar directamente usa 0.45.
- Un verificador solo puede seleccionar IDs incluidos entre los candidatos.
- Sin candidatos se devuelve semantic_short_circuit sin invocar el LLM.
- Ante fallo de recuperación, verificación o falta de credenciales se utiliza
  la búsqueda léxica y se identifica internamente como heuristic_fallback.
- La indexación ocurre después del registro. Su fallo no revierte el incidente.
- search_similar_incidents devuelve identidad, título, componente, estado,
  similitud y fragmento. Rechaza query vacía y limit no entero positivo.
- Sin almacén semántico configurado, la búsqueda informa indisponibilidad;
  registro, triaje y auditoría siguen disponibles según su origen.

## Aceptación BDD

1. **Given** dos reportes parafraseados del mismo problema y un candidato abierto,
   **When** el verificador confirma equivalencia, **Then** se advierte el ID existente.
2. **Given** dos problemas de Redis con alta similitud y causas diferentes,
   **When** el verificador descarta equivalencia, **Then** no se marca duplicado.
3. **Given** ausencia de candidatos cercanos, **When** se detecta duplicidad,
   **Then** se termina sin llamadas al LLM.
4. **Given** un fallo semántico o del LLM, **When** se registra un reporte,
   **Then** se conserva la detección léxica y el registro persistente.
5. **Given** registro válido e indexación fallida, **When** finaliza la operación,
   **Then** el incidente permanece guardado y el diagnóstico no muestra secretos.
6. **Given** SQLite o ausencia de clave, **When** se compone el servicio,
   **Then** se usa la heurística sin exigir Gemini ni PostgreSQL vectorial.
7. **Given** MCP conectado, **When** se consulta similitud, **Then** se reutiliza
   IncidentService y se devuelve JSON serializable sin contaminar stdout.
8. **Given** PostgreSQL existente, **When** se habilita vector y se reinicia,
   **Then** se conservan incidentes y volumen; la integración real se distingue
   de las pruebas locales con dobles.

## Operación

PostgreSQL 16 conserva su motor y volumen; vector añade almacenamiento de 768
dimensiones e índice HNSW coseno. Las credenciales permanecen en .env ignorado.
El puerto local es configurable; los modelos se seleccionan por entorno.
