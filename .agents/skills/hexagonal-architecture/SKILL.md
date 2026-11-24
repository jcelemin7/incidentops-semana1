---
name: hexagonal-architecture
description: Diseñar o revisar cambios de IncidentOps que afecten dominio, casos de uso, puertos o adaptadores, preservando las fronteras de ADR-003. Usar al planificar e implementar features; no para ajustes puramente editoriales.
---

# Arquitectura Hexagonal de IncidentOps

Lee `docs/adr/003-arquitectura-hexagonal.md`, la Constitución vigente y la
especificación de la feature antes de proponer cambios estructurales.

- Mantén entidades y reglas deterministas en `src/domain/`, sin E/S ni frameworks.
- Coordina comportamiento compartido en `IncidentService`, dentro de
  `src/application/`. Define las necesidades externas mediante `typing.Protocol`
  en esa capa; expresa contratos con tipos del dominio, no filas SQL ni esquemas HTTP.
- REST y CLI traducen transporte y delegan en el mismo caso de uso. Conserva los
  contratos heredados o especifica explícitamente su evolución.
- Ubica SQL, índices, conexiones y mapeo de filas en `src/adapters/outbound/`.
  Inyecta implementaciones en la composición, fuera del núcleo.
- No crees puertos vacíos para anticipar infraestructura inexistente. Un motor
  o topología nuevos requieren su ADR previo; no cambies reglas de negocio al migrar.

Comprueba las fronteras con `uv run ruff check src/` y la aceptación con
`uv run pytest -v`. Revisa también que las pruebas puedan sustituir la
infraestructura mediante los puertos y que una nueva interfaz no copie reglas.

Entrega un cambio acotado a la feature y su evidencia real de verificación.
