# Decisiones de diseño H002

- **Puerto de lectura:** `IncidentRepositoryPort` en aplicación. Se descarta usar el repositorio heredado: mezcla SQL y evaluación SLA y conserva un N+1 intencional.
- **Lectura SQLite:** un SELECT parametrizado filtra estados y componente; la aplicación calcula SLA con el dominio. Se descarta copiar políticas en SQL.
- **Composición diferida:** `src/bootstrap.py` abre el repositorio al consultar y lo cierra al terminar. Se descarta abrir conexiones al importar la CLI o construir el triaje, porque H001 debe funcionar sin BD.
- **Fechas:** las fechas sin zona se interpretan con offset UTC−05:00, elegido por el usuario; las explícitas conservan su instante. Se usa `datetime.timezone` de la biblioteca estándar, sin depender de datos de zonas del sistema operativo.
- **Origen:** `DATABASE_URL=sqlite:///ruta` permite compartir un archivo entre procesos. Sin variable se usa memoria vacía, sin semillas ni persistencia entre comandos. PostgreSQL no está habilitado en esta feature.
- **Contrato:** lista y totales con un único instante, orden por identificador. Se conserva `/triage` y se añade su alias versionado para mantener compatibilidad y una familia de rutas coherente.
