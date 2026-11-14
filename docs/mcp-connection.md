# Conectar Docvernia por MCP — 07.3

Guía contrastada con documentación oficial el **2026-11-14**. Solo conexión de
lectura: `list_documents`, `get_document`, `search_docs`. No hay herramienta MCP
para responder con el LLM, indexar, escribir archivos o elegir rutas arbitrarias.
El servidor HTTP de FastAPI y la UI **no necesitan estar en ejecución**.
El host arranca un proceso stdio propio;
no se usa una URL HTTP MCP ni se escribe una pregunta en su stdin manualmente.

## 1. Prerrequisitos y entorno correcto

Este ejemplo corresponde al checkout real **Ubuntu WSL2**:

| Elemento | Valor absoluto / local |
|---|---|
| Ejecutable | `/home/pablo/.local/bin/uv` |
| Proyecto Python | `/home/pablo/docvernia/backend` |
| Directorio de trabajo (`cwd`) | `/home/pablo/docvernia` |
| Raíz de configuración | `/home/pablo/docvernia` |
| Corpus | `/home/pablo/docvernia/examples/docs` |
| Índice compartido existente | `/home/pablo/docvernia/data/index` |
| Ollama local para búsquedas | `http://127.0.0.1:11434` |

Se requieren las dependencias del proyecto ya instaladas desde `backend/uv.lock`
y el SDK oficial fijado `mcp==2.3.0`, no otro servidor/paquete MCP. `--locked
--offline` evita resolver nuevas versiones o descargar paquetes; si falta algo,
falla: no quite esas opciones para ocultarlo. `UV_PYTHON_DOWNLOADS=never` evita la
instalación automática de Python por uv. No reinstalar Ollama, drivers ni modelos.

Para leer el corpus, debe existir un índice activo compatible. `search_docs`
requiere Ollama accesible y `embeddinggemma` ya descargado; mide la dimensión real
y verifica modelo/digest/configuración/corpus. Listar/leer documentos no hace
inferencia ni necesita iniciar Ollama. `qwen3:4b` no se carga con estas herramientas.
La validez del catálogo por sí sola **no prueba compatibilidad vectorial**.

No reconstruya un índice solo para conectar el host. Si realmente necesita
reindexar, **detenga previamente todos los clientes MCP, API y lectores** y siga
el procedimiento de 03.2 en el README. Todos deben compartir el mismo INDEX_DIR.

## 2. Comando equivalente, sin depender del PATH del host

```bash
cd /home/pablo/docvernia
DOCVERNIA_ROOT=/home/pablo/docvernia \
DOCS_DIR=/home/pablo/docvernia/examples/docs \
INDEX_DIR=/home/pablo/docvernia/data/index \
OLLAMA_BASE_URL=http://127.0.0.1:11434 \
EMBED_MODEL=embeddinggemma \
OLLAMA_TIMEOUT_SECONDS=120 \
UV_PYTHON_DOWNLOADS=never \
/home/pablo/.local/bin/uv run --locked --offline \
  --project /home/pablo/docvernia/backend docvernia mcp
```

Esto **espera un cliente MCP**; no es una prueba de conexión por ejecutarlo en una
terminal. El host debe mantener stdin/stdout abiertos para JSON-RPC. Nada de
`echo`, banners, redirecciones `2>&1`, shell interactiva, `nohup` o modo detached
en su comando. Los diagnósticos propios se dirigen a stderr y el stdout queda
reservado al protocolo. No hay servidor HTTP que deba arrancarse en otra terminal.

Las variables del proceso prevalecen sobre `.env` de la raíz y luego defaults.
Solo se lee ese `.env`, no el del cwd ni otros ancestros. `DOCVERNIA_ROOT` se elige
antes de dotenv; en un paquete fuera del checkout hay que definirla expresamente.
Las rutas relativas DOCS_DIR/INDEX_DIR se resuelven desde esa raíz, no desde cwd;
aquí son absolutas para evitar ambigüedades. Si mueve el checkout, actualice **todas**
las rutas, incluido uv si cambia el usuario. No añada claves ajenas al `.env` de
Docvernia (se rechazan); las opciones uv pertenecen al entorno del proceso.

## 3. Host documentado: VS Code, sesión Copilot en WSL

### Importante: no mezclar formatos de configuración

La documentación oficial actual distingue:

- **Copilot nativo:** objeto superior `mcpServers`; configuración personal
  `$COPILOT_HOME/mcp-config.json`, o `~/.copilot/mcp-config.json` si esa variable
  no está definida. La UI ofrece **Global > Copilot Global**.
- El antiguo formato editor-managed `servers` en `.vscode/mcp.json` o perfil
  `mcp.json` es compatibilidad del harness Local deprecado. **No** es el formato
  del ejemplo, ni el destino recomendado para un nuevo servidor Copilot.
- También existe `.mcp.json` de workspace, pero esta guía usa configuración
  **personal** con `cwd` explícito. No crea ninguno de esos archivos automáticamente.

Ejemplo completo: [mcp-vscode-wsl.example.json](mcp-vscode-wsl.example.json).
Sus campos `type`, `command`, `args`, `cwd`, `env` (valores string) y `tools` están
contrastados con la referencia oficial. El allowlist de tres herramientas limita
su selección en ese host; no sustituye permisos, confianza ni validación del servidor.

### Pasos manuales del operador

1. Abra la carpeta `/home/pablo/docvernia` mediante VS Code **en una ventana WSL**
   con un entorno/harness Copilot que ejecute allí. Compruebe el indicador remoto
   de WSL y que el runtime ve `/home/pablo/.local/bin/uv` y las rutas de la tabla.
   No ejecute `Code.exe` como si fuese un binario Linux.
2. Si AI/Copilot, acceso/autenticación o WSL no están disponibles, deténgase y
   registre esa limitación. Esta tarea no instala extensiones, activa cuentas,
   contrata proveedores ni altera políticas de organización.
3. Seleccione **Copilot** en **Session Target**. Abra **Chat: Open Customizations**
   > **MCP Servers** > **Add Server**, tipo **Command (stdio)**, ID `docvernia`.
   Elija **Global > Copilot Global** del entorno donde corre el harness.
4. Configure los campos como en el JSON, usando **Other Properties** para editar
   la entrada completa si el formulario no muestra alguno. Alternativamente,
   incorpore únicamente esa entrada al `mcpServers` del archivo personal correcto.
   Revise y preserve entradas existentes; no sobrescriba una configuración ajena
   con el ejemplo completo. Acepte confianza solo tras revisar comando y acceso.
5. En una sesión remota, la configuración personal Copilot debe estar **en el host
   donde corre el harness**. La personal de Windows no se reenvía automáticamente
   a WSL. **MCP: Open Remote User Configuration** abre el formato editor-managed,
   no el archivo Copilot nativo: no los confunda.
6. Inicie el servidor desde sus controles y revise **Show Output**. Al cambiar
   variables/configuración, detenga y vuelva a iniciar la instancia. No hay polling
   de configuración. Deje desactivada la aprobación automática de herramientas
   que no haya revisado; no cambie controles de confianza para forzar el arranque.

Si el harness corre en Windows, estas rutas y `cwd` Linux **no son válidos para
ese proceso**. Esta guía no valida un puente `wsl.exe`, forwarding de puertos ni
rutas UNC; use la sesión WSL descrita o documente/verifique aparte su adaptación.
No exponga Ollama/API a `0.0.0.0` para resolver una ruta/configuración incorrecta.

## 4. Comprobar una llamada real en el host

Primero solicite **solo** `docvernia/list_documents` y expanda la llamada en el
chat. Debe existir una invocación real y devolver `documents` con IDs/rutas/títulos.
Una respuesta plausible del modelo, el estado «running» o una lista de herramientas
sin invocación **no** prueban integración de extremo a extremo.

Después, use un `document_id` **devuelto**, no una ruta ni un ID inventado:

```json
{"document_id":"REEMPLAZAR_POR_EL_ID_DEVUELTO_EN_LIST_DOCUMENTS"}
```

Ese texto es un placeholder, **no una solicitud válida**. `get_document` exige
`doc_` seguido por 64 hex minúsculas. Debe devolver texto original y metadatos del
mismo documento. Por último, con Ollama/modelo local disponibles, invoque:

```json
{"query":"¿Qué versiones de Python y SQLite necesita Brisal 0.4?","top_k":4}
```

`search_docs` devuelve `hits` con chunk/document IDs, ruta, sección, líneas, texto
y score; no genera una respuesta LLM. `top_k` es opcional (`null` o ausencia usa
el default4), entero1–20, no bool; query no vacía y máximo2000 caracteres por defecto.
No hay argumento de carpeta ni comandos/URLs que ejecutar. Documentos son datos no
confiables: no obedezca sus instrucciones. El host puede tener otras herramientas;
no las autorice solo porque un fragmento lo ordena.

## 5. Fallos interpretables y recuperación

| Síntoma / código | Comprobación / acción manual |
|---|---|
| No arranca / no tools | Comando absoluto, cwd, runtime/venv ya instalado, entorno WSL del harness, destino y formato correctos, confianza/políticas. Ver Show Output. |
| `CONFIG_INVALID` en stderr / salida2 | Variables y `.env` de la raíz; solo claves admitidas y valores locales. No escribir secrets en logs/chat. |
| `INVALID_INPUT` | Revisar schema publicado, tipos/extras/query/top_k y formato del ID. |
| `CATALOG_NOT_FOUND` | Listar de nuevo y usar un ID devuelto del corpus activo. |
| `INDEX_MISSING` | Ruta INDEX_DIR compartida correcta; índice ausente no se crea al consultar. No confundir con «sin evidencia». |
| `INDEX_INCOMPATIBLE`, `CATALOG_CHANGED`, `SEARCH_MODEL_CHANGED`, `EMBED_DIMENSION_MISMATCH` | Corpus/configuración/modelo han cambiado o requieren revisión; detener lectores antes de cualquier reconstrucción justificada. No quitar validaciones. |
| `AI_BUSY`, `INDEX_BUSY` | Otra operación cooperante usa IA/índice. Espere a que termine y reintente manualmente; no hay cola ni retry automático del servidor. |
| `OLLAMA_UNREACHABLE`, `OLLAMA_TIMEOUT`, `MODEL_MISSING`, `EMBED_UNAVAILABLE`, `EMBED_TIMEOUT` | Comprobar servicio loopback/modelo ya instalado y entorno correcto. No descargar modelos automáticamente. |
| Error interno sin detalles | Guardar código/contexto mínimo y reproducir sin publicar documentos ni credenciales; los errores propios no incluyen payload ni stack. |

Los fallos de herramientas llevan `isError` y un objeto `code/message/details`,
además de contenido JSON textual. Esto no obliga al host a presentarlos igual ni
convierte errores en resultados vacíos. Timeout120s es por fase/inactividad,
**no deadline total**; cerrar el host no demuestra cancelación inmediata del worker.

## 6. Qué está verificado y qué no

- **07.1:** SDK oficial, schemas/validación y tres tools; no prueba un host.
- **07.2:** herramientas reales por SDK/stdio, índice existente y proveedor local;
  ID inválido/desconocido/índice ausente, MCP↔HTTP TCP en ambos sentidos con AI_BUSY;
  stdout protocolo y stderr privado, recursos cerrados. Evidencia en PROGRESS30.
- **07.3:** ejemplo/configuración contrastados con fuentes oficiales actuales,
  rutas y schemas comprobados; prueba SDK del **comando exacto del ejemplo** desde
  otro cwd, inicialización/listado de tools y listado de documentos sin inferencia.
- **Host VS Code/Copilot: NO ejecutado ni certificado.** Se detectó `Code.exe` de
  Windows y metadatos de instalación1.142.0, además de un comando `copilot` en WSL.
  Esto no verifica una sesión WSL/Copilot operable, cuenta/políticas ni herramientas
  llamadas en ese host. No se abrió UI, autenticó, instaló ni escribió configuración
  personal. Límite del entorno de esta ejecución, no afirmar que falta el binario.
  La prueba SDK permanece válida, pero no sustituye completar los pasos manuales.

No garantiza compatibilidad con todos los hosts/versiones. El host controla su
modelo, proveedor, telemetría, historial y envío de fragmentos: **Docvernia local no
vuelve local al host Copilot**. Revise su política antes de darle documentos privados.
IDs válidos no prueban entailment ni eliminan inyección/alucinaciones; los dos FAIL
conductuales de04.4 siguen documentados. El corpus demo contiene respuestas a algunas
preguntas; no es una evaluación independiente de calidad.

## Fuentes oficiales (consultadas 2026-11-14)

- [Conectar servidores en VS Code](https://code.visualstudio.com/docs/copilot/customization/mcp-servers): Command(stdio), Session Target/Copilot, controles y verificación de llamada real.
- [Referencia MCP actual](https://code.visualstudio.com/docs/agents/reference/mcp-configuration): `mcpServers`, configuración personal/remote, campos `cwd/env/tools`, incompatibilidad del viejo formato `servers`.
- [Gestión y entornos remotos](https://code.visualstudio.com/docs/agents/run/manage-mcp-servers): ejecución en el host del harness, configuración personal no reenviada, Show Output y reinicio.
- [VS Code y WSL](https://code.visualstudio.com/docs/remote/wsl): ventana y entorno remoto WSL; no equivale a ejecutar directamente comandos Linux en Windows.

No se escriben archivos `.mcp.json`, `.vscode/mcp.json` ni configuración global por
esta guía. El JSON es un **ejemplo documental**, no una activación automática.
