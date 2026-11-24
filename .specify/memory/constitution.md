# IncidentOps Constitution

## Core Principles

### I. Dominio determinista único

El dominio DEBE ser la única autoridad sobre triaje, severidad, enrutamiento,
estados, correlación y SLA. Las mismas entradas y el mismo instante de referencia
DEBEN producir el mismo resultado. El núcleo NO DEBE realizar E/S.

P0 y P1 operan 24/7 con presupuestos de 60 y 240 minutos. P2 y P3 consumen
480 y 1440 minutos hábiles, de lunes a viernes entre 08:00 y 18:00, sin festivos
por ahora. El escalamiento comienza al consumir el 75% mientras no haya resolución.
Las reglas temporales y el tratamiento de zonas DEBEN ser explícitos y probados.
Las fechas sin zona DEBEN interpretarse como hora de Colombia (UTC-05:00),
según la decisión del usuario del 2026-11-24. Las fechas con zona conservan su
instante; el calendario laboral usa la zona de creación, o Colombia si era naïve.
La auditoría DEBE medir hasta el menor instante entre referencia y cierre, cuando
exista resolved_at. Un RESOLVED DEBE tener cierre no anterior a su creación y no
reactiva escalamiento al consultar un instante pasado; no se reconstruye su estado histórico.

Los estados válidos son OPEN, IN_PROGRESS, ESCALATION_REQUIRED y RESOLVED.
Los equipos válidos son Backend-Core, Platform-SRE, Data-DBA y Security-IAM.
La clave componente:síntoma es determinista. Toda interpretación de equivalencia
DEBE quedar definida en una especificación antes de implementarse.

### II. Dependencias hacia el núcleo

La dirección DEBE ser adaptadores → aplicación → dominio, conforme a ADR-003.
`src/domain/` NO DEBE importar aplicación, adaptadores, frameworks ni controladores
DB. `src/application/` DEBE coordinar casos de uso mediante `IncidentService`
y definir necesidades externas con puertos secundarios `typing.Protocol`.

Los adaptadores primarios pertenecen a `src/adapters/inbound/` y los secundarios
a `src/adapters/outbound/`. La composición DEBE ocurrir fuera del núcleo.
Las fronteras DEBEN verificarse con reglas jerárquicas de Ruff y pruebas.

### III. Casos de uso compartidos entre interfaces

REST y CLI DEBEN invocar los mismos casos de uso. La validación compartida
pertenece a la aplicación y las reglas de negocio al dominio; los adaptadores
interpretan transporte y presentan resultados y errores. Un futuro MCP DEBE
reutilizar el núcleo. El triaje sin persistencia DEBE funcionar sin servidor HTTP
ni conexión de base de datos.

### IV. Persistencia explícita e intercambiable

La persistencia DEBE admitir `sqlite3` estándar y PostgreSQL con `psycopg[binary]`,
sin ORM, según ADR-004. `DATABASE_URL` DEBE seleccionar el adaptador; su ausencia
usa SQLite en memoria. Las marcas temporales DEBEN conservarse como texto ISO 8601
con offset para mantener paridad entre motores.

La aplicación DEBE depender de puertos; SQL, conexiones, índices y traducción de
filas DEBEN pertenecer a adaptadores secundarios. Las consultas DEBEN parametrizar
valores y el cambio de motor NO DEBE alterar identidad, estados ni reglas SLA.
La disponibilidad DEBE comprobar acceso real a la base configurada.

Cualquier motor o topología adicionales DEBEN contar con otro ADR aceptado
previamente. El runtime aprobado separa aplicación y PostgreSQL en contenedores
con volumen persistente, credenciales fuera de Git y comprobaciones operativas.

### V. Aceptación ejecutable y evidencia real

Cada comportamiento nuevo DEBE especificarse con Given / When / Then y
automatizarse con `pytest`. Se DEBEN cubrir éxito, validación, casos temporales
aplicables y paridad REST/CLI con TestClient y CliRunner. Las regresiones DEBEN
preservar los contratos vigentes o documentar su evolución.

Las pruebas NO DEBEN depender de infraestructura de producción. La evidencia
DEBE proceder de ejecuciones reales; lo no ejecutado DEBE figurar pendiente.
Las reflexiones personales del usuario NO DEBEN inventarse, ni atribuirse
acciones a herramientas o modelos que no se utilizaron.

## Restricciones tecnológicas

- Python >=3.10, dependencias gestionadas con `uv` y `uv.lock`.
- FastAPI y Pydantic v2 para REST; Typer para CLI; `pytest` para aceptación.
- Ruff DEBE comprobar estilo y fronteras de imports sobre `src/`.
- Datos de prueba sintéticos, secretos fuera de Git y orígenes CORS explícitos.
  La exposición compartida requiere definir acceso y autenticación.

## Flujo de desarrollo

La especificación DEBE explicar qué se necesita y por qué; el plan, cómo;
las tareas, unidades verificables y ordenadas. Las ambigüedades relevantes
DEBEN resolverse antes de planificar. Antes de implementar se DEBE analizar
la consistencia entre Constitución, especificación, plan y tareas.
Antes de terminar una feature se DEBE ejecutar `uv run ruff check src/`
y `uv run pytest -v`.

Los ADRs DEBEN reutilizar `docs/adr/000-template.md`, registrar una sola decisión
estructural y comparar al menos dos alternativas reales. NO DEBEN copiar BDD
ni tareas. Los diagramas, cuando ayuden, DEBEN ser estructurales.

## Governance

Esta Constitución es la entrada normativa de Spec Kit y conserva las reglas
detalladas en `docs/constitution.md`. `AGENTS.md` contiene instrucciones
operativas; las especificaciones y tareas NO DEBEN debilitar estos principios.
Toda discrepancia DEBE resolverse explícitamente.

Los cambios DEBEN registrar motivación, impacto y fecha y sincronizar ambas
representaciones. Se usa versionado semántico: MAJOR para eliminar o redefinir
principios de forma incompatible; MINOR para añadir o ampliar principios;
PATCH para aclaraciones sin cambio normativo. Las decisiones estructurales
requieren ADR y revisión de conformidad antes de implementarse.

**Version**: 2.0.0 | **Ratified**: 2026-11-24 | **Last Amended**: 2026-11-24
