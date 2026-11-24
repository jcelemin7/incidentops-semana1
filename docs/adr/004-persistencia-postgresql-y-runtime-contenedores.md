# ADR-004: Persistencia dual y servicio relacional dedicado en contenedores

- **Estado**: Aceptado
- **Fecha**: 2026-11-24
- **Autor(es)**: Equipo IncidentOps, redacción asistida por Codex
- **Reemplaza a**: ADR-001, parcialmente: restricción de persistencia exclusiva con sqlite3 sin controlador externo

---

## 1. Contexto y Problema

IncidentOps necesita separar el servicio de aplicación de su almacenamiento
relacional en el entorno desplegado, conservando pruebas locales sin servidor.
La decisión estructural es adoptar una topología con persistencia dedicada y
un contrato de repositorio común, sin acoplar el dominio a su motor.

Se mantienen Arquitectura Hexagonal, prohibición de ORM pesado y las reglas de
identidad y tiempo ya acordadas. Una decisión aceptada no acredita por sí misma
que el despliegue haya sido ejecutado o validado.

---

## 2. Opciones Consideradas

1. **Opción A — PostgreSQL como único motor en todos los entornos**:
   - *Ventajas*: menor divergencia entre pruebas y despliegue; un solo dialecto SQL y modelo operativo.
   - *Desventajas*: las pruebas de integración y el uso local requieren servidor relacional; aumenta el costo de arranque y mantenimiento para tareas pequeñas.
2. **Opción B — SQLite local y PostgreSQL dedicado en el despliegue**:
   - *Ventajas*: mantiene pruebas rápidas y operación local ligera; permite separar los ciclos de vida de aplicación y datos mediante un servicio relacional dedicado.
   - *Desventajas*: exige validar semántica equivalente en dos adaptadores, mantener sus esquemas y operar credenciales, red, respaldos y volumen persistente.

---

## 3. Decisión Arquitectónica

Se adopta la opción B. `DATABASE_URL` selecciona SQLite estándar o PostgreSQL
mediante `psycopg[binary]`, sin ORM, detrás del mismo puerto. Las marcas temporales
se conservan como texto ISO 8601 con offset en ambos motores, evitando conversión
implícita a la zona del servidor. El registro de identidades continúa siendo
estricto: cambiar de motor no autoriza sobrescrituras.

El runtime separa aplicación y PostgreSQL en dos contenedores coordinados con
Docker Compose. La aplicación usa Python 3.12 y uv; la base usa PostgreSQL 16
Alpine y un volumen persistente. Las comprobaciones operativas verifican el acceso
real a datos; arrancar un proceso no basta para declarar disponibilidad.

```mermaid
flowchart LR
    subgraph LOCAL["Desarrollo local"]
        CLI["Aplicación / CLI"] --> SQLITE["SQLite"]
    end
    subgraph DEPLOY["Docker Compose"]
        API["api: aplicación"] -->|"red interna"| DB["db: PostgreSQL 16"]
        DB --> VOLUME["Volumen persistente"]
    end
```

## 4. Consecuencias y Trade-offs

- **Positivas**: dominio y casos de uso permanecen portables; aplicación y datos adquieren ciclos de vida separados y el entorno puede reproducirse con dependencias fijadas.
- **Negativas / Trade-offs**: la paridad entre motores requiere pruebas reales además de dobles; se asumen mantenimiento del servicio de datos, gestión de secretos y recuperación ante conectividad interrumpida.
