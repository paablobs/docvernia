# Brisal 0.4 — errores y acciones

Contrato ficticio. Todo fallo HTTP usa esta estructura JSON, con mensaje legible
y un request_id para correlacionar el log, nunca un traceback:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "No existe el aviso solicitado.",
    "request_id": "demo-req-001"
  }
}
```

`demo-req-001` es un identificador inventado, no una credencial. Los mensajes pueden
estar en español o inglés; los clientes deben usar el código, no comparar textos.

## HTTP failures

| HTTP | Code | Cause | Action |
| --- | --- | --- | --- |
| 400 | `INVALID_JSON` | Body is not valid UTF-8 JSON | Encode UTF-8 and fix JSON syntax |
| 404 | `NOT_FOUND` | Unknown path or missing notice | Check path and notice ID |
| 405 | `METHOD_NOT_ALLOWED` | Wrong method for an existing route | Use the API route table |
| 409 | `CAPACITY_REACHED` | Creating would exceed 500 stored notices | Use another empty local database; closing does not free capacity |
| 413 | `PAYLOAD_TOO_LARGE` | Body exceeds 16384 bytes | Reduce the body before retrying |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Create lacks application/json | Set Content-Type correctly |
| 422 | `VALIDATION_ERROR` | Invalid fields or query parameters | Fix the value; see limits |
| 503 | `STORAGE_UNAVAILABLE` | SQLite write/read failed | Check disk space, permissions and logs |

When multiple problems coexist, body-size checking precedes JSON parsing and
field validation. Other error-precedence cases are unspecified. Do not infer
a complete precedence ordering from this table.

## Fallos de arranque

Estos errores se escriben en stderr y terminan con código de salida 2; no hay
respuesta HTTP porque el servidor no llegó a iniciar:

- `CONFIG_INVALID`: TOML ausente/inválido, claves desconocidas, puerto o nivel
  inválido. Revisar [configuración](02-configuration.md) y overrides de entorno.
- `BIND_FAILED`: el puerto ya está ocupado. Detener el otro proceso o elegir
  `BRISAL_PORT=7311`; no se prueba otro puerto automáticamente.
- `STORAGE_UNAVAILABLE`: ruta de datos/log no escribible o disco sin espacio.
  Corregir permisos/espacio; no borrar el archivo SQLite para ocultar el fallo.
- `SCHEMA_UNSUPPORTED`: user_version distinto de 1. Recuperar una copia compatible;
  este contrato no documenta migración de esquemas.

No reintentar automáticamente POST de creación ante un fallo de red ambiguo:
la escritura pudo haberse confirmado. Inspeccionar el listado antes de repetir.
La operación close es idempotente según [HTTP API](03-http-api.md).
