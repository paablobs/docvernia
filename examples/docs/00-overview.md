# Brisal 0.4 — guía del proyecto ficticio

Brisal es un registro local de avisos de mantenimiento para el invernadero
imaginario Nube Clara. Todo este corpus es sintético, público y sin secretos,
datos personales ni documentación de clientes. Los nombres e IDs son inventados.

**Brisal no está implementado en este repositorio.** Sus comandos, rutas y
respuestas describen un contrato ficticio estable para practicar recuperación
de documentación. No son instrucciones de instalación ni endpoints de Docvernia.
No ejecutar los ejemplos esperando encontrar un paquete Brisal real.

## Contrato de la versión

- Versión del contrato: **0.4**; todos los documentos describen esa versión.
- Un proceso HTTP local en `http://127.0.0.1:7310`, sin autenticación.
- Un archivo SQLite por instancia; no usa servicios externos ni modelos de IA.
- Un aviso tiene `id`, `title`, `body`, `state` y `created_at`.
- Los estados posibles son `open` y `closed`. Cerrar es idempotente;
  no hay reapertura ni borrado en 0.4.

## Mapa de lectura

1. [Instalación](01-installation.md): entorno y arranque ficticio.
2. [Configuración](02-configuration.md): TOML y precedencia.
3. [HTTP API](03-http-api.md): rutas y payloads.
4. [Arquitectura](04-architecture.md): flujo y persistencia.
5. [Errores](05-errors.md): códigos y acciones.
6. [Límites](06-limits.md): unidades y cuotas.
7. [Operación](07-operations.md): copia y restauración local.
8. [Python client](08-python-client.md): ejemplo inglés con biblioteca estándar.
9. [Preguntas demo](09-demo-questions.md): respuestas comprobables y abstención.

## Example notice

```json
{
  "id": 17,
  "title": "Revisar sensor del bancal azul",
  "body": "Lectura sintética de prueba; no corresponde a un dispositivo real.",
  "state": "open",
  "created_at": "2026-01-15T09:30:00Z"
}
```

This fictional documentation is a retrieval fixture, not a working product or
an assertion about Docvernia's current capabilities. All examples are local.
