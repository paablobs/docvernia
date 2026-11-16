# Brisal 0.4 — arquitectura local

Esta es la arquitectura del proyecto ficticio [Brisal](00-overview.md).
No describe la arquitectura RAG de Docvernia.

## Componentes y flujo

```text
CLI client (curl / Python)
          |
          v
HTTP router on 127.0.0.1:7310
          |
          v
Notice service: validation and fixed quotas
          |
          v
SQLite repository -> var/brisal.sqlite3
```

Un único proceso atiende peticiones y una única conexión SQLite serializa
escrituras. No hay workers, broker, vector store, LLM ni llamadas a proveedores.
La configuración se carga y valida antes de abrir el puerto; un error impide el
arranque completo, sin aceptar peticiones parcialmente.

## Persistence model

The `notices` table has five columns:

```sql
CREATE TABLE notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL CHECK (state IN ('open', 'closed')),
    created_at TEXT NOT NULL
);
```

The service, not the SQL schema, enforces character lengths and the 500-notice
quota. Count checking and insertion are performed in one transaction. A failed
write rolls back; the process must not report 201 before the transaction commits.
Closed notices remain stored and still count toward the quota.

Brisal 0.4 uses SQLite journal_mode=DELETE, not WAL. Clean shutdown closes the
connection; [backup](07-operations.md) requires stopping the service first.
Schema version is stored as `PRAGMA user_version = 1`. Startup refuses another
schema version with `SCHEMA_UNSUPPORTED`; no migration procedure is specified.

## Consistencia

Leer un aviso después de que su creación devolvió 201 permite verlo en la misma
instancia. La paginación por ID no ofrece snapshot entre peticiones: pueden
aparecer avisos nuevos al continuar una lista. Cerrar no altera `id` ni
`created_at`. No hay replicación ni sincronización entre instancias.

Los logs guardan request_id, método, ruta y estado HTTP. No guardan cuerpos ni
cabeceras completas. Los avisos se persisten como texto plano; ver
[límites y alcance](06-limits.md) antes de usar datos sensibles.
