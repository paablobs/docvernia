# Brisal 0.4 — límites y alcance

Estos límites pertenecen a Brisal, proyecto ficticio. **No son los límites de
archivos, contexto ni preguntas de Docvernia.** En Brisal 0.4 son constantes:
no se cambian desde TOML ni variables de entorno.

## Cuotas de entrada

| Campo/recurso | Límite | Resultado al exceder |
| --- | --- | --- |
| title | 1–120 caracteres Unicode después de trim | 422 VALIDATION_ERROR |
| body | 0–4000 caracteres Unicode, sin trim | 422 VALIDATION_ERROR |
| Cuerpo HTTP | 16384 bytes (16 KiB), incluso JSON/espacios | 413 PAYLOAD_TOO_LARGE |
| Avisos almacenados | 500 entre abiertos y cerrados | 409 CAPACITY_REACHED al crear el 501 |
| page_size | 1–50; default 10 | 422 VALIDATION_ERROR |
| after | Entero >= 0; default 0 | 422 VALIDATION_ERROR |

Un carácter Unicode aquí es un punto de código, no un byte ni un grafema visual.
Por ejemplo, `á` precompuesta ocupa un carácter y dos bytes UTF-8. El servicio no
normaliza Unicode. No trunca títulos ni cuerpos silenciosamente: los rechaza.

```text
"á" * 120  -> título válido (120 caracteres, 240 bytes UTF-8)
"a" * 121  -> 422 VALIDATION_ERROR
page_size=51 -> 422 VALIDATION_ERROR
```

La cuota de 500 cuenta también los avisos cerrados. No existe borrado ni limpieza
automática; cerrar un aviso no recupera capacidad. El máximo por petición puede
rechazar un cuerpo válido en caracteres si su JSON supera el límite en bytes.

## Supported scope

Brisal binds only to 127.0.0.1. It has no login or access-control layer: other
local processes can call it. Data at rest is plain SQLite text; it must not hold
secrets or personal data. There is no browser UI, CORS integration, attachment
upload, full-text search, reopening, deletion or cross-instance replication.

Manual backup of a stopped instance is documented in [operations](07-operations.md).
This is not a high-availability design or a claim of durability under every
hardware failure. No production performance measurements are provided.

## Temas deliberadamente sin respaldo

El corpus no define precios o licencias comerciales, SLA, despliegue Kubernetes,
integración SAML, migración entre esquemas ni un benchmark de peticiones/segundo.
Una pregunta que exija esos datos no se puede responder con estas fuentes.
Mencionar un tema como ausente no documenta su implementación o sus valores.
