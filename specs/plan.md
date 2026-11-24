# Plan técnico — H001: primer corte de Arquitectura Hexagonal

**Estado:** Implementado y verificado; 45 pruebas aprobadas.

**Fecha:** 2026-11-21

**Referencias:** [Especificación H001](001-triage-endpoint-manual.md), [ADR-003](../docs/adr/003-arquitectura-hexagonal.md) y [Constitución](../docs/constitution.md).

## Alcance y diseño

Implementar triaje determinista por REST y CLI mediante la dependencia **adaptadores primarios → aplicación → dominio**. Ambas interfaces delegan en `IncidentService` y conservan las reglas actuales, sin persistencia ni conexión obligatoria a BD.

El dominio usa únicamente la biblioteca estándar y no realiza E/S. La aplicación valida entradas compartidas y coordina la clasificación. Los adaptadores interpretan transporte, presentan resultados y traducen errores. Los modelos Pydantic y Typer permanecen fuera del núcleo.

Este corte no incorpora MCP, gestión de incidentes, puertos de repositorio ni adaptadores secundarios sin uso. Los futuros puertos secundarios se definirán en la aplicación mediante `typing.Protocol` cuando exista una necesidad externa real. La migración de SLA preserva comportamiento; no añade una interfaz para auditarlo.

## Tareas atómicas ordenadas

1. [x] **Dependencias.** Añadir `fastapi`, `uvicorn`, `pydantic>=2,<3` y `typer` a `pyproject.toml`; declarar `pytest` y `httpx` en el grupo de desarrollo. Resolver versiones compatibles con Python >=3.10 y actualizar `uv.lock` mediante `uv`.

2. [x] **Configuración de pruebas.** Incorporar en `pyproject.toml`:

   ```toml
   [tool.pytest.ini_options]
   pythonpath = ["."]
   testpaths = ["tests"]
   ```

3. [x] **Modelos de dominio.** Crear los paquetes necesarios con sus `__init__.py` y trasladar las entidades a `src/domain/models.py`, conservando campos, tipos y contratos públicos.

4. [x] **Reglas de triaje.** Trasladar la clasificación a `src/domain/triage_rules.py`, actualizando imports sin cambiar normalización, precedencias, equipos, justificaciones ni claves. Separar lectura JSON e impresión de la demostración. Resolver `data/sample_incidents.json` desde la ubicación final de esa demostración, sin depender del directorio de ejecución ni conservar una profundidad relativa incorrecta tras la migración.

5. [x] **Reglas SLA.** Trasladar el cálculo a `src/domain/sla_calculator.py`, ajustar imports y mantener la demostración fuera del núcleo. Conservar políticas, firmas y resultados.

6. [x] **Compatibilidad heredada.** Mantener `src/models.py`, `src/triage_rules.py` y `src/sla_calculator.py` como fachadas hacia las definiciones canónicas, conservando las demostraciones existentes. No copiar reglas ni redefinir entidades. Comprobar que `src/incident_repository.py` mantiene su integración.

7. [x] **Auditoría de contexto.** Adaptar `src/context_audit.py` para descubrir módulos anidados y localizar las definiciones del dominio, evitando tratar las fachadas como implementaciones duplicadas.

8. [x] **Caso de uso compartido.** Crear `src/application/services.py` con `IncidentService.triage_incident(...)` y una `ValidationError` propia. Centralizar validaciones compartidas de tipos, longitudes y blancos; preservar el identificador recibido y devolver `TriageResult`. Mantener esta capa independiente de Pydantic, FastAPI, Typer y SQLite.

9. [x] **Esquemas REST.** Crear `src/adapters/inbound/api/schemas.py` con entrada estricta, rechazo de campos adicionales y modelos de resultado y error. La respuesta expone exclusivamente los seis campos especificados, sin `consistency_ratio`. La validación de transporte no replica reglas de clasificación.

10. [x] **Aplicación REST.** Crear `src/adapters/inbound/api/app.py` con `create_app()`, composición del servicio y `POST /triage`. Unificar errores de entrada y aplicación en el contrato `422`; traducir fallos inesperados a `500` sin trazas internas. Configurar CORS mediante orígenes explícitos, sin comodines ni dependencia de BD.

11. [x] **Aplicación CLI.** Crear `src/adapters/inbound/cli.py` con un grupo Typer que conserve explícitamente el subcomando `triage`. Implementar `--incident-id`, fuentes excluyentes `--text`/`--stdin` y `--json`; delegar en el servicio. Separar resultados en `stdout`, errores en `stderr` y códigos de salida `0`, `2` y `1`.

12. [x] **Comando instalable.** Ajustar el actual `package = false`, declarar un backend de construcción y descubrimiento de paquetes explícitos y registrar el punto de entrada `incidentops` hacia la aplicación CLI. Verificar su disponibilidad mediante `uv run incidentops triage --help`; no asumir que declarar únicamente el script lo instala.

13. [x] **Fixtures BDD.** Crear `tests/conftest.py` con servicio, aplicación construida por la factory, `fastapi.testclient.TestClient`, `typer.testing.CliRunner` y datos sintéticos. Preparar la prueba de errores HTTP sin propagar al cliente la excepción interna. Evitar servidores y bases de datos reales.

14. [x] **Aceptación automatizada.** Crear `tests/test_spec_001_triage.py` con casos `Given / When / Then` trazables a los 13 escenarios de la especificación. Usar parametrización para entradas equivalentes y expectativas explícitas previas a la migración; no calcular los resultados esperados invocando la misma función que se prueba.

15. [x] **Guía de contribución.** Actualizar `AGENTS.md` con la estructura real, las fronteras arquitectónicas y los comandos de instalación, REST, CLI y pruebas. Sustituir la recomendación de aceptación con `unittest` por `pytest`, sin afirmar cobertura inexistente.

16. [x] **Verificación final.** Ejecutar los comandos siguientes, revisar la independencia del núcleo y registrar resultados en `CONTEXT_LOG.md`. Confirmar que no se cambiaron las reglas ni se añadió persistencia al triaje.

## Trazabilidad de aceptación

La especificación contiene **13 escenarios**, organizados aquí en **cuatro bloques de pruebas**, sin reducir su alcance:

| Bloque | Escenarios de la especificación |
| --- | --- |
| Clasificación y paridad | Clasificación y paridad; regresión del motor; evidencia desconocida; normalización; señales superpuestas; umbral de BD. |
| Validación | Límites de longitud; entrada inválida; cuerpo HTTP inválido. |
| CLI e independencia | Entrada estándar; sin persistencia. |
| Errores y operación | Fallo inesperado; CORS. |

La paridad compara los seis campos HTTP/CLI JSON. La operación sin persistencia debe permitir repetir identificadores y clasificar desde CLI sin servidor HTTP. Los fallos deben respetar estados, códigos de salida y canales de salida de la especificación.

## Comandos de verificación

Desde la raíz del repositorio:

```text
uv sync
uv run pytest
uv run incidentops triage --help
uv run incidentops triage --incident-id INC-1001 --text "Todas las transacciones de pago fallan con HTTP 502." --json
uv run python -m src.triage_rules
uv run python -m src.sla_calculator
uv run python -m src.incident_repository --iterations 1
uv run python -m src.context_audit --symbol classify_incident_report
uv run python -m src.context_audit --symbol evaluate_sla_status
```

Arranque REST local para la comprobación manual del frontend:

```text
uv run uvicorn src.adapters.inbound.api.app:create_app --factory --host 127.0.0.1
```

Verificación realizada: 45 pruebas aprobadas con Python 3.14.7, comandos CLI y demostraciones heredadas operativos, auditoría de símbolos del dominio y petición HTTP real contra Uvicorn local. En la salida redirigida de Windows, las demostraciones con símbolos Unicode se verificaron mediante `python -X utf8`. Los directorios temporales de pytest requirieron ejecución fuera del aislamiento. Véase [CONTEXT_LOG.md](../CONTEXT_LOG.md) para la evidencia y el aviso de deprecación de TestClient con httpx.
