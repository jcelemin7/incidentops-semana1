---
name: qa-test-auditor
description: Auditar pruebas de contratos y cobertura del núcleo, detectar aserciones vacías o mocks que ocultan reglas y diseñar casos límite TDD con resultados verificables.
---

# Auditoría de pruebas y cobertura

Lee contratos antes de modificar pruebas o implementación. Formula primero un
caso RED con una salida esperada independiente y verifica GREEN sin relajar el contrato.

Busca cuatro señales de pruebas engañosas: aserciones triviales, mocks que
reemplazan la lógica probada, ausencia de entradas inválidas o límites, y pruebas
que seguirían pasando al invertir una condición de negocio. Propón casos que
distingan cada rama real; una cobertura alta por sí sola no demuestra calidad.

Mide dominio y aplicación con pytest-cov y exige al menos 80%. Prioriza límites
de horario/SLA, precedencias, validación, identidad, duplicados y fallos de puertos.
Fija relojes y calcula expectativas a mano. Sustituye infraestructura externa,
conservando la ejecución de reglas y servicios bajo prueba. No excluyas líneas
ni regeneres fixtures para esconder regresiones. Registra comandos, cobertura
real y brechas restantes.
