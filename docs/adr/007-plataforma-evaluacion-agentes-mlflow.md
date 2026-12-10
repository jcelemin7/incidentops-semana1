# ADR-007: Plataforma común de evaluación de agentes con MLflow

- **Estado**: Aceptado
- **Fecha**: 2026-12-10
- **Autor(es)**: Equipo IncidentOps
- **Reemplaza a**: Ninguno; complementa ADR-006, que mantiene la decisión de aislamiento.

---

## 1. Contexto y Problema

La evaluación de duplicados dispone de un laboratorio independiente. H006 amplía
la comparación a clasificadores de triaje y exige conservar métricas, justificaciones
y contraste con juicio humano. La decisión es qué plataforma común debe sostener
esa evidencia sin introducir un SDK en el núcleo ni depender de una cuenta externa
para alojar experimentos. El acceso a modelos sigue requiriendo un proveedor.

ADR-006 ya aceptó la separación física del laboratorio. Se conserva su identidad,
archivo e historial; esta decisión registra la elección de plataforma entre cuatro
alternativas y no redefine las políticas de clasificación o el runtime productivo.
La fecha corresponde al registro de esta comparación; el laboratorio existente
conserva sus antecedentes en ADR-006.

## 2. Opciones Consideradas

1. **Opción A — MLflow 3 autohospedado**:
   - *Ventajas*: Licencia Apache 2.0, servidor local con almacenamiento SQLite y
     API común para evaluadores deterministas y jueces. Reutiliza el laboratorio,
     reduce migración y permite conservar evidencias sin una cuenta de seguimiento
     en la nube. [Licencia](https://github.com/mlflow/mlflow/blob/v3.18.0/LICENSE.txt).
   - *Desventajas*: Exige mantenimiento del servidor, adaptación de trazas y
     control explícito de cobertura; los jueces mantienen cuotas y variabilidad.
2. **Opción B — LangSmith con evaluadores del ecosistema LangChain**:
   - *Ventajas*: Integración cercana con LangGraph y herramientas especializadas
     de observabilidad, evaluación y análisis de agentes.
   - *Desventajas*: El autohospedaje es un complemento Enterprise que utiliza
     Kubernetes y licencia comercial; excede las condiciones locales del proyecto.
     [Autohospedaje oficial](https://docs.langchain.com/langsmith/self-hosted).
3. **Opción C — Arize Phoenix**:
   - *Ventajas*: Plataforma orientada a OpenTelemetry, con trazas y experimentos,
     viable para una instalación local compacta.
   - *Desventajas*: Requiere integrar varios paquetes y adaptar la evaluación
     existente; su Elastic License 2.0 incorpora restricciones distintas de una
     licencia permisiva. [Licencia](https://github.com/Arize-ai/phoenix/blob/main/LICENSE).
4. **Opción D — Langfuse autohospedado**:
   - *Ventajas*: Interfaz completa para trazas, datasets y evaluación; núcleo MIT,
     con funcionalidades empresariales bajo otra licencia.
   - *Desventajas*: Su despliegue Compose completo agrupa siete servicios,
     incluyendo almacenamiento y procesamiento adicionales; aumenta la carga de
     operación y recursos para desarrollo local.
     [Despliegue](https://langfuse.com/self-hosting/deployment/docker-compose),
     [licencia](https://github.com/langfuse/langfuse/blob/main/LICENSE).

## 3. Decisión Arquitectónica

Se adopta la **opción A**, MLflow 3.18.0 autohospedado. La continuidad con el
laboratorio vigente, la licencia y la operación local pesan más que las
capacidades adicionales de las otras alternativas.

`evals/` consume clasificadores y puertos existentes y registra resultados en
MLflow; `src/` no depende de la evaluación. El perfil `eval` conserva PostgreSQL
con pgvector y MLflow en contenedores y volúmenes exclusivos. La evaluación usa
scorers exactos y un juez parametrizado, cuya calibración requiere etiquetas
humanas identificables y evidencia de los reportes y contexto realmente recuperado.

Las flechas representan dependencias de código o conexiones de infraestructura:

```mermaid
flowchart LR
    subgraph CODE["Código"]
        E["evals/ · evaluadores y calibración"]
        IN["src/adapters/inbound/"]
        APP["src/application/ · puertos"]
        OUT["src/adapters/outbound/ · clasificadores y persistencia"]
        D["src/domain/ · entidades y reglas"]
        IN --> APP
        APP --> D
        OUT --> APP
        OUT --> D
        E --> OUT
        E --> APP
        E --> D
    end
    subgraph LAB["Perfil eval · volúmenes exclusivos"]
        PG["db-eval · PostgreSQL/pgvector · 5434"]
        M["MLflow · SQLite y artefactos · 5000"]
    end
    subgraph OPS["Runtime operativo"]
        API["api"]
        DB["db · volumen operativo · 5433"]
        API --> DB
    end
    E --> PG
    E --> M
```

## 4. Consecuencias y Trade-offs

- **Positivas**: Plataforma común e inspeccionable, independencia del núcleo,
  reutilización de herramientas y separación de datos. Las mediciones distinguen
  calidad, estrategia y cobertura; la calibración permite cuestionar al juez.
- **Negativas / Trade-offs**: Se mantienen almacenamiento y servicios adicionales,
  dependencia del SDK y consumo de cuota externa. Una media sobre respuestas
  válidas puede ocultar errores; deben registrarse cobertura y resultados faltantes.
  Diez casos y el acuerdo simple no demuestran confiabilidad general del juez.
