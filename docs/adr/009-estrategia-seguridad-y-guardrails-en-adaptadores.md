# ADR-009: Controles de seguridad en los adaptadores

- **Estado**: Aceptado
- **Fecha**: 2026-12-12
- **Autor(es)**: Equipo IncidentOps
- **Reemplaza a**: No sustituye decisiones anteriores; complementa ADR-003, ADR-005 y ADR-008.

---

## 1. Contexto y Problema

Los agentes reciben reportes e historial no confiables y el servicio admite varios
transportes. Se necesita ubicar la frontera de confianza sin trasladar SDKs,
credenciales ni políticas de transporte al núcleo puro. La contención debe seguir
disponible cuando un proveedor externo falle y preservar la utilidad benigna.

---

## 2. Opciones Consideradas

1. **Opción A — Controles locales en adaptadores**:
   - *Ventajas*: funciona sin servicio adicional; permite inspeccionar contexto,
     validar salidas y reutilizar el baseline puro con pruebas deterministas.
   - *Desventajas*: mantenimiento de patrones, protección incompleta ante ataques
     nuevos y necesidad de coordinar controles entre adaptadores.
2. **Opción B — Guardián externo o proxy de seguridad**:
   - *Ventajas*: centraliza políticas y puede incorporar detección semántica
     especializada, independiente del proveedor de clasificación.
   - *Desventajas*: añade latencia, disponibilidad, operación y evaluación de otro
     modelo; exige decidir qué hacer ante fallos del guardián.

---

## 3. Decisión Arquitectónica

Adoptar controles locales en las fronteras de entrada y en los adaptadores de IA.
Los datos externos se delimitan y el contexto contaminado se pone en cuarentena.
La salida crítica se contrasta con el baseline existente, sin copiar reglas de
negocio. Autenticación, límites HTTP y privilegios del runtime pertenecen a sus
adaptadores y composición. La observabilidad opt-in mantiene ADR-008.

Se elige esta opción porque conserva operación offline y degradación controlada,
sin introducir otra dependencia de disponibilidad. Un guardián externo puede
reevaluarse con evidencia de amenazas que los controles locales no contengan.

## 4. Consecuencias y Trade-offs

- **Positivas**: núcleo estable, contratos compartidos preservados salvo evolución
  explícita del transporte, evidencia por vector y runtime con menor privilegio.
- **Negativas / Trade-offs**: los patrones no garantizan protección universal;
  deben medirse falsos positivos y ataques nuevos. Una API key compartida no ofrece
  identidad individual ni autorización por rol; el modo local sin clave continúa
  abierto por compatibilidad y no sirve como configuración de exposición compartida.
