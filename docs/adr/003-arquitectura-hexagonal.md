# ADR-003: Adopción de Arquitectura Hexagonal — Puertos y Adaptadores — para IncidentOps

- **Estado**: Aceptado
- **Fecha**: 2026-11-21
- **Autor(es)**: Equipo IncidentOps (redacción asistida por Codex)
- **Reemplazado parcialmente por**: [ADR-005](005-agente-triaje-langgraph-con-fallback.md), respecto a la exclusividad del triaje por reglas; las fronteras y la dirección de dependencias permanecen vigentes.

---

## 1. Contexto y Problema

IncidentOps tiene una organización plana en `src/`. `models.py` define las entidades; las funciones de `triage_rules.py` y `sla_calculator.py` contienen reglas deterministas, aunque sus módulos también incluyen demostraciones de terminal. `incident_repository.py` combina acceso SQLite, construcción de entidades y coordinación de evaluaciones de SLA. `context_audit.py` es una herramienta de desarrollo, ajena al núcleo de negocio. Actualmente no hay una interfaz FastAPI.

La evolución prevista en el [roadmap](../ROADMAP.md) incorpora múltiples interfaces y persistencia dedicada. La decisión estructural es **dónde situar las fronteras y hacia dónde dirigir las dependencias**, para que las reglas y los casos de uso sobrevivan a cambios de transporte o almacenamiento. Revertir esa dirección tras incorporar varias interfaces implicaría modificar transversalmente sus consumidores.

Se deben conservar el determinismo y los contratos públicos vigentes durante la transición. Este ADR complementa ADR-002 sin reemplazarlo ni modificar las reglas de SLA. Define una arquitectura objetivo; no describe una reorganización ya realizada ni reproduce requisitos de `spec.md` o tareas de `plan.md`.

---

## 2. Opciones Consideradas

1. **Opción A — Arquitectura en capas tradicional acoplada a FastAPI/SQLite**:
   Una capa de presentación FastAPI utiliza servicios que dependen del repositorio SQLite concreto. Los modelos de transporte o persistencia pueden atravesar las capas; la CLI reutiliza esos servicios y su configuración tecnológica.
   - *Ventajas*: Menor abstracción inicial, integración directa con SQLite y recorrido de ejecución sencillo. Es viable para un servicio pequeño con transporte y almacenamiento estables.
   - *Desventajas*: Los servicios conocen infraestructura concreta. Cambiar de motor o incorporar interfaces obliga a revisar dependencias, configuración y pruebas; compartir modelos tecnológicos facilita que el acoplamiento alcance las reglas de negocio.
2. **Opción B — Arquitectura Hexagonal con puertos y adaptadores**:
   El dominio permanece independiente; la aplicación coordina casos de uso mediante `IncidentService` y declara sus necesidades externas como puertos con `typing.Protocol`. Los adaptadores conectan interfaces y persistencia sin dirigir el diseño del núcleo.
   - *Ventajas*: REST, CLI y un futuro MCP pueden compartir casos de uso. Permite sustituir adaptadores de almacenamiento y probar la aplicación con dobles sin levantar infraestructura.
   - *Desventajas*: Añade fronteras, traducciones de datos y composición explícita de dependencias. Los puertos requieren mantenimiento y no eliminan las diferencias transaccionales u operativas entre motores.

---

## 3. Decisión Arquitectónica

Se adopta la **opción B — Arquitectura Hexagonal con puertos y adaptadores**, porque la diversidad prevista de interfaces y almacenamiento justifica mantener las dependencias tecnológicas fuera del núcleo. La decisión se acepta el 2026-11-21. El primer corte H001 implementa dominio, aplicación y adaptadores REST/CLI; los puertos secundarios y adaptadores de persistencia se incorporarán cuando los siguientes hitos los requieran.

- **`src/domain/`**: entidades, tipos y reglas deterministas de triaje y SLA. No depende de la aplicación, los adaptadores, frameworks web ni controladores de base de datos.
- **`src/application/`**: `IncidentService` coordina los casos de uso y depende del dominio. Los puertos de salida pertenecen a esta capa y se expresan mediante `typing.Protocol`, con vocabulario del negocio y sin tipos HTTP, SQL o de controladores. El servicio recibe las implementaciones desde el exterior.
- **`src/adapters/inbound/`**: REST y CLI traducen entradas y resultados e invocan la aplicación. Un adaptador MCP futuro respetaría la misma frontera; su implementación no queda comprometida por este ADR.
- **`src/adapters/outbound/`**: implementaciones de persistencia satisfacen estructuralmente los protocolos de la aplicación y encapsulan sus tecnologías. SQLite y un futuro motor relacional dedicado son alternativas detrás de esa frontera.

La composición se sitúa fuera del núcleo: selecciona y conecta adaptadores con `IncidentService`. La clasificación sin persistencia no debe exigir una conexión de base de datos. Las comprobaciones de conectividad operativa pertenecen a infraestructura y no alteran las reglas del dominio.

Las flechas siguientes representan **dependencias de código hacia el núcleo**, no el flujo de llamadas ni de datos. En ejecución, la aplicación utiliza el adaptador de salida inyectado a través de su puerto.

```mermaid
flowchart TB
    subgraph IN["src/adapters/inbound/"]
        REST["REST"]
        CLI["CLI"]
        MCP["MCP futuro"]
    end
    subgraph APP["src/application/"]
        SERVICE["IncidentService"]
        PORTS["Puertos de salida: typing.Protocol"]
    end
    subgraph DOMAIN["src/domain/"]
        RULES["Entidades y reglas de triaje / SLA"]
    end
    subgraph OUT["src/adapters/outbound/"]
        SQLITE["Adaptador SQLite"]
        RELATIONAL["Adaptador de BD relacional dedicada futuro"]
    end
    REST --> SERVICE
    CLI --> SERVICE
    MCP --> SERVICE
    SERVICE --> RULES
    SERVICE --> PORTS
    PORTS --> RULES
    SQLITE -->|satisface| PORTS
    RELATIONAL -->|satisface| PORTS
```

Se fijan únicamente estas fronteras y la dirección de dependencias. Las firmas concretas de los puertos, los contratos de transporte, la equivalencia de duplicados, la política transaccional, el motor dedicado y la topología de contenedores quedan pendientes de sus respectivas especificaciones o decisiones. La intercambiabilidad exige preservar la semántica del negocio; no supone compatibilidad automática entre motores.

## 4. Consecuencias y Trade-offs

- **Positivas**: Un núcleo compartido reduce la divergencia entre interfaces; las reglas pueden verificarse sin web ni base de datos. El almacenamiento queda sustituible mediante adaptadores, con menor propagación de cambios tecnológicos y mayor portabilidad del núcleo.
- **Negativas / Trade-offs**: Aumentan la composición, las traducciones y el mantenimiento de protocolos. La transición deberá atender los consumidores actuales y las herramientas que asumen módulos planos. Cada motor seguirá requiriendo validación de su comportamiento y operación; esta separación no resuelve por sí sola consultas N+1, concurrencia, migraciones ni escalabilidad.
