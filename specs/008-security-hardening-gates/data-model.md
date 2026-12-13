# Modelo de contratos de seguridad

No se añaden entidades persistentes ni migraciones.

| Identidad canónica | Restricción | Fuente |
| --- | --- | --- |
| TriageRequest.incident_id | str estricto, máximo 64 caracteres | schemas.py |
| TriageRequest.raw_text | str estricto, máximo 4000 caracteres | schemas.py |
| CreateIncidentRequest.incident_id | str estricto o None, máximo 64 | schemas.py |
| CreateIncidentRequest.title | str estricto, máximo 200 | schemas.py |
| CreateIncidentRequest.raw_text | str estricto, máximo 4000 | schemas.py |
| SLAPath.incident_id | máximo 64 caracteres | app.py |

La aplicación conserva obligatoriedad, texto no vacío, ID128 y raw_text10000;
el adaptador HTTP aplica el techo adicional. Clave de acceso: variable de entorno
opcional, comparación exacta por bytes UTF-8; nunca pertenece a DTOs ni trazas.
El guardrail deriva la clasificación crítica del baseline puro. Referencias de
salida incluyen solo candidatos limpios; la traza distingue recuperados y cuarentena.
