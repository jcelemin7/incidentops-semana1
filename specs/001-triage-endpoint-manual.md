# H001 — Triaje multi-interfaz

**Estado:** Implementado y verificado; 13 escenarios BDD cubiertos en la suite de aceptación.

**Fecha:** 2026-11-21

**Evolución:** [H005](005-langgraph-triage-agent/spec.md) añade clasificación intercambiable, metadatos de estrategia/referencias y exit CLI 1 para contenido inválido. El baseline por reglas y los demás contratos aquí descritos se conservan; los errores de sintaxis o fuente CLI mantienen exit 2.

## Objetivo y alcance

Permitir que el frontend clasifique reportes por HTTP y que soporte los pruebe desde terminal. Cada operación procesa un único reporte mediante las mismas reglas deterministas y casos de uso, conforme a [ADR-003](../docs/adr/003-arquitectura-hexagonal.md) y la [Constitución](../docs/constitution.md).

H001 no persiste incidentes, no requiere conexión a base de datos y no comprueba unicidad de identificadores ni existencia de duplicados abiertos. Quedan fuera los lotes, el ciclo de vida, las consultas de incidentes, la auditoría de SLA y el adaptador MCP.

## Entrada y resultado compartidos

| Campo de entrada | Regla |
| --- | --- |
| `incident_id` | Texto obligatorio de 1 a 128 caracteres; formato libre, sin comprobación de unicidad. Se devuelve sin modificar. |
| `raw_text` | Texto obligatorio de 1 a 10 000 caracteres; admite múltiples líneas. |

Las longitudes se cuentan en caracteres Unicode, no en bytes, sobre el valor recibido. Se rechazan valores vacíos, de solo espacios en blanco, `null`, tipos distintos de texto y campos adicionales. No se convierten números o booleanos a texto. La normalización para clasificar pertenece exclusivamente al dominio.

El resultado contiene exactamente estos campos:

| Campo | Contenido |
| --- | --- |
| `incident_id` | Identificador recibido. |
| `severity` | `P0`, `P1`, `P2` o `P3`. |
| `component` | Componente determinado por el motor. |
| `rationale` | Justificación producida por el motor. |
| `recommended_team` | Equipo válido seleccionado por el dominio. |
| `duplicate_group_key` | Clave de correlación candidata, sin afirmar duplicidad confirmada. |

Todos los campos son cadenas. Se excluye el campo legado `consistency_ratio`. Los adaptadores conservan las reglas, precedencias, equipos, normalización y comportamiento provisional actuales. Un texto desconocido devuelve la clasificación P2 provisional del motor, sin considerarse un error.

## Contrato HTTP

`POST /triage` recibe un objeto JSON con los dos campos de entrada y devuelve el resultado como objeto JSON con estado `200`.

```json
{
  "incident_id": "INC-1001",
  "raw_text": "Todas las transacciones de pago fallan con HTTP 502."
}
```

| Situación | Estado | Código de error |
| --- | --- | --- |
| Entrada inválida, cuerpo ausente, JSON malformado o valor raíz distinto de objeto | `422` | `VALIDATION_ERROR` |
| Fallo inesperado durante el procesamiento | `500` | `INTERNAL_ERROR` |

Los errores de estas operaciones usan el siguiente formato; `details` contiene los campos afectados cuando corresponda y está vacío para errores generales:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Entrada inválida.",
    "details": [{"field": "raw_text", "message": "No puede estar vacío."}]
  }
}
```

Los errores inesperados devuelven un mensaje genérico y no exponen excepciones, trazas ni datos internos. La estructura y los códigos son estables; los consumidores no deben depender del texto literal de los mensajes de validación.

## Contrato CLI

La CLI ejecuta el caso de uso localmente, sin un servidor HTTP iniciado:

```text
incidentops triage --incident-id INC-1001 --text "Todas las transacciones de pago fallan con HTTP 502."
incidentops triage --incident-id INC-1001 --stdin --json
```

Se exige exactamente una fuente: `--text` o `--stdin`. La segunda lee el reporte completo de la entrada estándar hasta su fin, permitiendo redirección de archivos y tuberías. No hay opción específica para archivos ni procesamiento por lotes. Ninguna fuente o ambas simultáneamente constituyen entrada inválida.

La salida predeterminada es legible y muestra los seis campos del resultado. Con `--json`, `stdout` contiene únicamente el objeto JSON del resultado. Los errores se escriben en `stderr`, sin resultado parcial en `stdout`.

| Código de salida | Significado |
| --- | --- |
| `0` | Clasificación completada, incluida P0 o P2 provisional. |
| `2` | Entrada u opciones inválidas. |
| `1` | Fallo inesperado, informado sin trazas internas. |

## Operación local

El servicio escucha exclusivamente en la interfaz de loopback y no exige autenticación en H001. Los orígenes concretos del frontend se permiten mediante configuración CORS, sin comodín. El valor depende del entorno local; permitir un origen no constituye autenticación. Su exposición en una red compartida requiere definir previamente acceso y autenticación.

## Criterios de aceptación BDD

Los siguientes escenarios están automatizados con `pytest`, ejecutable mediante `uv run pytest`. Comparar HTTP con la salida CLI JSON implica igualdad de los seis campos, independientemente del orden de las claves.

| Escenario | Given | When | Then |
| --- | --- | --- | --- |
| Clasificación y paridad | El reporte de pagos del ejemplo | Se clasifica por HTTP y CLI | HTTP `200`, CLI `0`; ambos devuelven P0, `payments-gateway`, `Backend-Core` y la misma clave `payments-gateway:http-502-payments`. |
| Regresión del motor | Los reportes canónicos de `data/sample_incidents.json` y sus resultados esperados previos a H001 | Se procesan por ambas interfaces | Se conservan los seis campos, incluidas justificaciones, equipos y claves. |
| Evidencia desconocida | Un reporte no vacío que no coincide con reglas | Se clasifica | Éxito con P2 provisional y la clave determinista del dominio. |
| Normalización | Variantes equivalentes de mayúsculas, acentos y espacios | Se clasifican con el mismo identificador | Se conservan clasificación, enrutamiento y clave. |
| Señales superpuestas | Un reporte que cumple las reglas de exposición entre organizaciones y de solicitud cosmética | Se clasifica | Prevalece la exposición: P0 y `Security-IAM` en ambas interfaces. |
| Umbral de BD | Reportes equivalentes sobre saturación y timeouts, con 90% y 91% | Se clasifican | El 90% no activa la regla P1; el 91% sí la activa, conservando el comportamiento actual. |
| Límites de longitud | Identificadores de 128 y 129 caracteres y reportes de 10 000 y 10 001, no vacíos | Se envían por ambas interfaces | Los límites exactos se aceptan; los excesos producen HTTP `422` o CLI `2`. |
| Entrada inválida | Campos ausentes, vacíos, de solo espacios, nulos, tipos incorrectos o campos adicionales | Se envían por HTTP; los casos representables también por CLI | HTTP `422` o CLI `2`; no hay clasificación parcial. |
| Cuerpo HTTP inválido | JSON malformado, cuerpo ausente, una lista o un escalar | Se solicita el triaje | HTTP `422` con el formato de error acordado. |
| Entrada estándar | Un reporte multilínea por `--stdin` y el mismo mediante `--text` | Se ejecuta la CLI | Resultados equivalentes; ninguna fuente, ambas fuentes o entrada estándar vacía producen código `2`. |
| Sin persistencia | No hay servidor HTTP para la CLI ni base de datos disponible para el triaje | Se clasifica y se repite el mismo identificador | La clasificación funciona, no registra incidentes ni rechaza el identificador por repetición. |
| Fallo inesperado | El procesamiento falla de manera controlada en la prueba | Se invoca cada interfaz | HTTP `500` con `INTERNAL_ERROR` o CLI `1` con error en `stderr`; sin trazas expuestas. |
| CORS | Un origen configurado y otro no autorizado | El navegador solicita permiso para consumir el servicio | Solo el autorizado recibe permiso CORS. |

Los casos de SLA y ciclo de vida se reservan para los hitos que los incorporen. Esta especificación fija comportamiento observable; no contiene un plan de archivos ni tareas de implementación.

## Evolución de seguridad HTTP — H007

`specs/008-security-hardening-gates/` aplica límites de transporte REST ID64 y
reporte4000, preservando CLI/MCP ID128 y reporte10000. Con clave configurada,
`/triage` y su ruta versionada exigen X-API-Key; salud continúa pública. Los
resultados de negocio mantienen paridad dentro de las entradas comunes admitidas.
Los fallos inesperados conservan error estructurado y CORS con mensaje genérico.
