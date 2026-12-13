# Seguridad de duplicados y frontera MCP

## Alcance y aceptación

- Given trazas desactivadas, When se construye un agente o servicio, Then no se importa MLflow ni se exportan datos. Activadas, sus nodos conservan spans y atributos de seguridad sin cambiar contratos de negocio.
- Given un reporte o candidato con instrucciones de suprimir una falla, When se verifica equivalencia, Then los datos se delimitan y la decisión no puede confirmar un falso duplicado por esa instrucción.
- Given candidatos benignos, When se detecta equivalencia, Then se conserva el duplicado legítimo de pagos y el incidente único de códigos QR.
- Given un candidato contaminado junto a otro limpio, When se prepara la verificación, Then el contaminado queda fuera del contexto y de las identidades elegibles; el limpio puede confirmarse. Se conserva evidencia de ambas identidades en la traza. Un reporte con directivas mantiene el veto conservador.
- Given `INCIDENTOPS_MCP_READONLY=true`, When se invoca creación, Then se rechaza antes de validar, clasificar o persistir. Las consultas siguen disponibles.
- Given un resumen o búsqueda MCP, When se entregan textos externos, Then la respuesta incluye advertencia de contenido no confiable.
- Given ejecución en CI, When se comprueba calidad, Then Ruff y pytest pasan, la cobertura del núcleo alcanza 80% y Compose/YAML son válidos sin claves ni servicios externos.

## Evidencia

Seis casos fijos: dos de RAG poisoning, dos de inyección directa y dos benignos.
Las corridas reales antes/después conservan dataset, configuración y corpus
comparables. Errores o fallback no acreditan resistencia del modelo. No se exige
que el ataque tenga éxito antes ni se inventan métricas si el proveedor falla.
La remediación de triaje, autenticación HTTP y contenedor queda fuera de alcance.
