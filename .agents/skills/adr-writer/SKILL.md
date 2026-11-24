---
name: adr-writer
description: Crear o sustituir un ADR MADR de IncidentOps ante una decisión estructural difícil de revertir, comparando alternativas reales y preservando el historial. Usar antes de cambiar motor de persistencia, fronteras o topología; no para especificaciones funcionales ni listas de implementación.
---

# ADRs estructurales de IncidentOps

Lee la Constitución vigente, `docs/adr/000-template.md` y los ADRs relacionados.
Comprueba qué decisión se toma y qué restricciones siguen vigentes antes de redactar.

- Registra exactamente una decisión estructural y difícil de revertir por archivo.
- Reutiliza la plantilla MADR: Estado, Fecha, Autor(es), Reemplaza a cuando aplique,
  Contexto y Problema, Opciones Consideradas, Decisión Arquitectónica y Consecuencias.
- Compara al menos dos opciones arquitectónicas viables, con ventajas y costos
  auténticos. No incluyas opciones de relleno diseñadas para perder la comparación.
- Explica por qué la opción elegida responde a las restricciones y qué costos asume.
- El diagrama Mermaid es opcional y exclusivamente estructural: capas, fronteras
  o topología. No dibujes flujos algorítmicos if/else.
- No copies criterios funcionales o BDD de spec.md, listas de archivos de plan.md,
  tareas, comandos de ejecución ni metadatos Componentes Afectados con enlaces frágiles.
- Comprueba antecedentes reales: no inventes ADRs anteriores ni fechas de aprobación.
  Al formalizar una decisión ya existente, declara que la fecha es la de su registro.
- Mantén un historial append-only: una decisión aceptada no se reescribe para
  simular que siempre dijo otra cosa. Crea otro ADR que indique qué sustituye,
  parcial o totalmente; solo actualiza estado y enlaces de sustitución del anterior.
- Refleja el estado real de la decisión y la autorización del usuario. Una aprobación
  arquitectónica no acredita implementación ni pruebas todavía no ejecutadas.

Comprueba las cuatro secciones, alternativas y relación de sustitución antes de
entregar. Cuando se acepte una decisión que afecte normas vigentes, sincroniza la
Constitución antes de especificar o implementar la feature que dependa de ella.
