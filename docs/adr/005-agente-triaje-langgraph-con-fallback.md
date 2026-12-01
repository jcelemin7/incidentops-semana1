# ADR-005: Clasificación de triaje mediante puerto y agente con respaldo determinista

- **Estado**: Aceptado
- **Fecha**: 2026-12-01
- **Autor(es)**: Equipo IncidentOps
- **Reemplaza a**: ADR-003, parcialmente: exclusividad del triaje por reglas deterministas. Sustituye esa misma restricción en ambas constituciones; conserva las fronteras hexagonales, el dominio puro y las reglas de SLA.

---

## 1. Contexto y Problema

IncidentOps comparte clasificación entre interfaces, pero el clasificador estático no interpreta de forma suficiente reportes parafraseados. El historial semántico y la verificación de duplicados ya están aislados tras puertos; actualmente no cambian severidad ni enrutamiento. La decisión estructural es cómo incorporar un clasificador externo intercambiable sin convertir al proveedor de IA ni al historial en requisitos de disponibilidad del triaje.

El reporte de checkout sin términos literales obtiene P2 provisional con el motor actual. En cambio, la exposición entre empresas ya obtiene P0 y el reporte de cuenta personal con «hoy» obtiene P2; esos casos no justifican atribuirle errores que esta versión no presenta. Se preservan el motor existente como baseline, los contratos de identidad y la evaluación determinista de SLA.

## 2. Opciones Consideradas

1. **Opción A — Orquestación de IA integrada en el servicio de aplicación**:
   `IncidentService` coordina directamente LangGraph, Gemini, recuperación y respaldo; el dominio permanece puro.
   - *Ventajas*: Menos abstracciones y composición inicial; permite entregar la clasificación enriquecida manteniendo las interfaces compartidas.
   - *Desventajas*: La aplicación depende de SDKs, estados del grafo y errores del proveedor. Sustituir el clasificador o probar sus fallos obliga a modificar o interceptar esa coordinación tecnológica.
2. **Opción B — Clasificador intercambiable mediante puerto y adaptador secundario**:
   La aplicación consume `TriageClassifierPort`; `LangGraphTriageAgent` encapsula IA y recuperación mediante `IncidentSemanticSearchPort`. Un clasificador puro adapta las reglas existentes como baseline y respaldo.
   - *Ventajas*: Conserva las dependencias hacia el núcleo, permite dobles offline y comparte la estrategia en REST, CLI y MCP. El proveedor y el historial son opcionales para el triaje directo.
   - *Desventajas*: Añade un contrato, traducciones y composición explícita. Se deben mantener criterios de clasificación consistentes, límites de espera y validación de las respuestas externas.

## 3. Decisión Arquitectónica

Se adopta la **opción B**. `IncidentService` recibe el clasificador mediante un protocolo de aplicación y lo reutiliza tanto en triaje directo como en registro. Sin clasificador inyectado conserva la clasificación heredada. `RuleBasedTriageClassifier` pertenece al dominio, permanece puro y delega en `classify_incident_report`; `LangGraphTriageAgent` pertenece a los adaptadores secundarios.

La composición selecciona el agente cuando hay credenciales y el respaldo por reglas cuando faltan. El agente consulta historial de forma opcional y continúa clasificando si esa consulta no responde. Un error, timeout o resultado inválido del proveedor activa el respaldo determinista. Los metadatos distinguen la estrategia y las referencias históricas de las advertencias de duplicidad.

La clasificación no persiste reportes ni exige abrir correctamente un repositorio. El registro sigue requiriendo persistencia disponible. Se conservan por separado la recuperación de contexto para triaje y la verificación de equivalencia entre incidentes abiertos. Ningún SDK de IA, MCP o persistencia entra al dominio o a la aplicación.

Las flechas representan **dependencias de código**, no secuencias de ejecución:

```mermaid
flowchart TB
    subgraph IN["src/adapters/inbound/"]
        REST["REST"]
        CLI["CLI"]
        MCP["MCP"]
    end
    subgraph APP["src/application/"]
        SERVICE["IncidentService"]
        CLASSIFIER["TriageClassifierPort"]
        SEARCH["IncidentSemanticSearchPort"]
    end
    subgraph DOMAIN["src/domain/"]
        MODELS["Tipos y políticas válidas"]
        RULES["RuleBasedTriageClassifier y reglas existentes"]
    end
    subgraph OUT["src/adapters/outbound/"]
        AGENT["LangGraphTriageAgent / Gemini"]
        STORE["PgVectorIncidentSemanticStore"]
    end
    REST --> SERVICE
    CLI --> SERVICE
    MCP --> SERVICE
    SERVICE --> CLASSIFIER
    SERVICE --> MODELS
    CLASSIFIER --> MODELS
    SEARCH --> MODELS
    AGENT -->|implementa| CLASSIFIER
    AGENT -->|consulta mediante puerto| SEARCH
    AGENT --> RULES
    AGENT --> MODELS
    RULES --> MODELS
    STORE -->|implementa| SEARCH
```

## 4. Consecuencias y Trade-offs

- **Positivas**: El núcleo conserva pureza, las interfaces comparten el clasificador y la clasificación externa puede sustituirse mediante su puerto. La indisponibilidad de IA o del historial no elimina la respuesta de triaje. El baseline sigue siendo reproducible y verificable sin red.
- **Negativas / Trade-offs**: La clasificación con IA puede variar entre ejecuciones y acumula latencia, cuota y dependencia de modelos. El historial puede contener errores y no constituye autoridad sobre severidad ni prueba de duplicidad. Se asumen validación estructurada, esperas acotadas y mantenimiento de criterios coherentes con las políticas del dominio. El respaldo conserva las limitaciones del motor heredado.
