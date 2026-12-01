# Bitácora técnica de IncidentOps

**Estudiante(s)**: `[Nombre completo]`
**Fecha**: `[YYYY-MM-DD]`
**Herramientas y modelos**: `[Nombres y versiones verificados]`
**Alcance**: `[Hito o componente]`

## 1. Diagnóstico y criterios de aceptación

Describir el comportamiento observado, su impacto y el resultado esperado.
Relacionar casos concretos con las políticas del dominio y sus pruebas.

| Caso | Resultado observado | Resultado esperado | Evidencia técnica |
| --- | --- | --- | --- |
| `[ID o escenario]` | `[Comportamiento]` | `[Criterio verificable]` | `[Comando, prueba o captura de terminal]` |

Registrar criterios de severidad, equipos y correlación. Distinguir coincidencia
de candidatos y equivalencia confirmada. Las mediciones históricas deben indicar
la versión o fecha a la que corresponden.

## 2. Decisiones y restricciones

- **Problema estructural**: `[Una decisión arquitectónica concreta]`.
- **Alternativas**: `[Opciones reales, ventajas y costos]`.
- **Decisión y ADR**: `[Opción elegida, motivo y enlace]`.
- **Contratos conservados**: `[Firmas, campos y comportamiento]`.
- **Evolución explícita**: `[Cambios de contrato y compatibilidad]`.

Para SLA, registrar calendarios, zonas, límites temporales y escalamiento.
Documentar los valores esperados antes de ejecutar las comprobaciones.

## 3. Modelos y arquitectura

Identificar el papel de las reglas deterministas, la IA y otros mecanismos.
Registrar solamente comparaciones ejecutadas y sus resultados medidos.

| Componente | Mecanismo | Motivo | Límites observados |
| --- | --- | --- | --- |
| `[Componente]` | `[Reglas, IA u otro]` | `[Criterio técnico]` | `[Limitación comprobada]` |

Separar resultados del baseline, resultados generados y comportamiento de respaldo.
No atribuir mejoras de precisión, costo o velocidad sin una medición comparable.

## 4. Mediciones de contexto

Registrar resultados de `src.context_audit` cuando corresponda.

| Estrategia | Alcance | Caracteres | Tokens | Reducción frente al baseline |
| --- | --- | --- | --- | --- |
| Lectura completa | `[Archivos]` | `[Valor]` | `[Valor]` | `0 %` |
| Búsqueda textual | `[Coincidencias]` | `[Valor]` | `[Valor]` | `[Valor]` |
| Contexto semántico | `[Definiciones y referencias]` | `[Valor]` | `[Valor]` | `[Valor]` |

Comparar formatos de serialización únicamente con datos y tokenizador equivalentes.

## 5. Resultados y evidencia

Incluir comandos ejecutados, salidas reales, pruebas aprobadas, advertencias y
limitaciones. Distinguir aceptación offline e integración con servicios reales.
Los pendientes deben identificarse sin presentarlos como resultados completados.
