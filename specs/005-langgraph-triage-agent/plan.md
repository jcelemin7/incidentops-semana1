# Implementation Plan: Triaje agéntico con respaldo determinista

**Feature**: `005-langgraph-triage-agent` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

## Summary

Inyectar `TriageClassifierPort` en `IncidentService` conservando el modo heredado.
Un clasificador puro adapta las reglas existentes; `LangGraphTriageAgent` consulta
historial opcional, solicita clasificación estructurada y vuelve a reglas ante
fallos. REST, CLI y MCP comparten la composición y exponen metadatos aditivos.

## Technical Context

- **Language/Version**: Python >=3.10, uv; runtime local Python 3.14.
- **Primary Dependencies**: FastAPI/Pydantic v2, Typer, MCP, LangGraph y
  langchain-google-genai ya presentes en `pyproject.toml` y `uv.lock`.
- **Storage**: SQLite/PostgreSQL existentes; pgvector opcional. Sin migración SQL.
- **Testing**: pytest, TestClient, CliRunner, clientes MCP, modelo falso y almacén
  en memoria. Ninguna prueba automática exige claves, red o Docker.
- **Target Platform**: Windows local y contenedores Linux existentes.
- **Project Type**: Servicio REST, CLI y servidor MCP stdio.
- **Performance Goals**: Hasta tres referencias; embeddings y razonamiento con
  espera HTTP configurada de 20 segundos por solicitud y un único intento.
  Los límites por solicitud no constituyen una garantía de latencia total.
- **Constraints**: Dominio/aplicación sin SDKs; entrada validada antes de IA/E/S;
  triaje disponible sin BD; baseline intacto; código CLI de contenido inválido 1
  y de sintaxis/fuente incorrecta 2.
- **Scale/Scope**: Un reporte por operación, seis casos reales, tres interfaces;
  sin playbooks, reclasificación histórica ni cambio de motor.

## Constitution Check

| Principio | Diseño previo y posterior a investigación |
| --- | --- |
| Dominio puro y respaldo | `RuleBasedTriageClassifier` usa las reglas sin E/S; política y literales canónicos permanecen en dominio. |
| Dependencias hacia el núcleo | Protocolo en aplicación; LangGraph, Pydantic del verificador y Gemini en outbound. |
| Casos de uso compartidos | Las tres interfaces reciben la composición común; registro delega en el mismo método de clasificación. |
| Persistencia explícita | Triaje no abre repositorio; búsqueda vectorial se inicializa al consultar. Registro conserva su repositorio requerido. |
| Aceptación y evidencia | Dobles offline, baseline preservado y verificación real registrada por separado. |

Resultado de diseño: conforme a Constitución 3.0.0 y ADR-005; sin excepciones.

## Project Structure

### Documentation

`spec.md`, `research.md`, `data-model.md`, `contracts/triage.md`, `quickstart.md`
y `tasks.md` en este directorio. Evidencia de integración en `TRIAGE_AGENT_LOG.md`.

### Source Code

```text
src/domain/models.py                    # metadatos y literales
src/domain/triage_classifier.py         # política y adaptador puro de reglas
src/application/ports.py                # TriageClassifierPort
src/application/services.py             # inyección y resultados de creación
src/adapters/outbound/langgraph_triage_agent.py
src/adapters/outbound/factory.py         # clasificación y búsqueda diferida
src/bootstrap.py                        # composición de triaje sin repositorio
src/adapters/inbound/api/{schemas,app}.py
src/adapters/inbound/cli.py
src/adapters/inbound/mcp_server.py
tests/test_spec_005_triage_agent.py
```

## Design

1. Añadir valores por defecto a los metadatos de dominio; el motor heredado
   conserva exactamente sus decisiones. El clasificador puro permite distinguir
   `heuristic` de `heuristic_fallback` sin dependencias de aplicación.
2. El grafo contiene `retrieve_similar_incidents`, `reason_triage` y
   `fallback_rule_based`. La recuperación utiliza `only_open=False`, `limit=3`,
   `min_similarity=0.45` y exclusión del ID propio. Vacío/error continúa al modelo.
3. El modelo recibe reporte, política del dominio y candidatos como datos no
   confiables. Severidad, equipo, componente, textos y clave se validan; los IDs
   de referencia proceden del recuperador, nunca del modelo.
4. La composición de triaje no crea repositorios. Una envoltura diferida del
   almacén vectorial pospone su construcción hasta la primera operación. Un fallo
   se captura como ausencia de contexto. La composición de registro reutiliza
   esa selección y mantiene la propiedad/cierre del repositorio existente.
5. La aplicación valida ID, texto, estado y fechas antes de clasificación o E/S.
   Las interfaces de creación realizan validación compartida antes de resolver
   el servicio persistente. El conflicto de identidad sigue siendo estricto.
6. Creación expone `triage_strategy`, no un segundo `strategy`; sus esquemas
   comparten los campos anteriores mediante una base común. Tuplas internas se
   convierten a listas JSON en todos los canales.
7. La recuperación utiliza componente y fragmento disponibles. No se atribuyen
   al historial severidad, equipo o clave que su contrato no devuelve.

## Validation

Primero aceptación offline del puerto, grafo, fallback, entradas y paridad. Luego
regresiones H001–H004 y MCP/duplicados. Se actualizan las aserciones de campos
aditivos y el código CLI documentado; no se regenera el baseline.

La integración real verifica salud y los seis casos con datos sintéticos;
la evidencia desde una conversación independiente de Codex se distingue de una
prueba de cliente stdio. No se borran incidentes o volúmenes existentes.
