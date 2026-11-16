# Brisal 0.4 — operación y copias manuales

Procedimiento de ejemplo para [Brisal ficticio](00-overview.md). No ejecutar estas
instrucciones sobre datos reales de Docvernia. Los paths son sintéticos y no
contienen credenciales.

## Copia consistente

1. Detener Brisal con Ctrl+C y esperar la salida del proceso.
2. Confirmar que ningún proceso usa el archivo SQLite de esa instancia.
3. Copiar `storage.database` y el TOML a un directorio nuevo de backup.
4. Reiniciar Brisal con el mismo `--config` si se desea seguir operando.

Ejemplo desde el directorio del TOML usando los defaults y un destino nuevo:

```bash
# Solo después de detener el servicio ficticio.
mkdir backup-demo
cp -- var/brisal.sqlite3 backup-demo/brisal.sqlite3
cp -- brisal.toml backup-demo/brisal.toml
```

La copia no incluye logs; no hacen falta para restaurar avisos. No copiar una
base en uso: este procedimiento no implementa hot backup. Como se usa
journal_mode=DELETE y cierre limpio, no se esperan archivos WAL para esta copia.

## Restore without overwriting the original

Create a new empty directory, copy the database and config there, and set
`storage.database = "brisal.sqlite3"` in that copied TOML. Relative paths resolve
from the copied TOML, not from the old working directory. Stop the old service
or choose a different port before starting the restored instance.

```toml
[server]
port = 7311

[storage]
database = "brisal.sqlite3"
```

Remove BRISAL_PORT from the process environment if the restored TOML port must
win. The default log path remains `var/brisal.log` under the restored TOML folder.
Check GET `/health`, then list notices to inspect restored content. Health alone
does not prove that the expected database was copied.

## Diagnóstico local

Para un fallo HTTP, buscar el request_id en `logging.file`. Los logs incluyen
método/ruta/estado, no payloads completos. Para fallos de arranque, leer stderr y
la [tabla de errores](05-errors.md). No habilitar exposición pública para depurar.
No hay calendario automático de copias, retención programada ni failover definido.
