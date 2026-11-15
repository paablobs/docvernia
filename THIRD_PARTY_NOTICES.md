# Licencias y atribuciones de terceros

La [MIT de Docvernia](LICENSE) cubre el código y la documentación propios,
incluido el corpus ficticio escrito para este proyecto. **No relicencia**
dependencias, herramientas, modelos ni sus pesos. Los titulares y avisos de
terceros se conservan en las copias de licencias enlazadas abajo; no implican
patrocinio. Este repositorio no distribuye pesos, entornos instalados ni bundles.

## Dependencias directas

Inventario contrastado el **2026-11-15** con
[backend/pyproject.toml](backend/pyproject.toml),
[frontend/package.json](frontend/package.json), sus locks y los `METADATA` /
`package.json` instalados. Las versiones son las observadas, no rangos de licencia.
**[Textos completos y avisos originales](docs/licenses/dependencies.txt)**:
28 archivos copiados de las distribuciones, con ruta de procedencia y SHA-256 por
bloque; se conservan también los avisos de componentes que sus autores incluyeron
allí. La cabecera/separadores del recopilatorio no forman parte de esas licencias.

| Paquete Python | Versión | Uso | Licencia principal declarada |
| --- | --- | --- | --- |
| fastapi | 0.162.0 | runtime | MIT |
| pydantic | 2.14.2 | runtime | MIT |
| pydantic-settings | 2.16.2 | runtime | MIT |
| httpx | 0.28.1 | runtime | BSD-3-Clause |
| uvicorn | 0.54.0 | runtime | BSD-3-Clause |
| llama-index-core | 0.14.25 | runtime | MIT |
| llama-index-llms-ollama | 0.11.0 | runtime | MIT |
| llama-index-embeddings-ollama | 0.10.0 | runtime | MIT |
| llama-index-vector-stores-chroma | 0.6.0 | runtime | MIT |
| chromadb | 1.5.9 | runtime | Apache-2.0 (texto LICENSE verificado) |
| mcp | 2.3.0 | runtime | MIT |
| pytest | 9.2.0 | desarrollo | MIT |
| ruff | 0.17.3 | desarrollo | MIT |

Fuentes de distribución: [PyPI](https://pypi.org/), versiones/digests en
[backend/uv.lock](backend/uv.lock); los copyrights exactos están en cada bloque,
no se sustituyen por el copyright de Docvernia.

| Paquete frontend | Versión instalada | Uso | Licencia principal declarada |
| --- | --- | --- | --- |
| react | 19.3.1 | runtime | MIT |
| react-dom | 19.3.1 | runtime | MIT |
| react-markdown | 10.1.0 | runtime | MIT |
| @eslint/js | 10.0.1 | desarrollo | MIT |
| @types/node | 24.19.2 | desarrollo | MIT |
| @types/react | 19.3.0 | desarrollo | MIT |
| @types/react-dom | 19.3.0 | desarrollo | MIT |
| @vitejs/plugin-react | 6.1.2 | desarrollo | MIT |
| eslint | 10.14.0 | desarrollo | MIT |
| eslint-plugin-react-hooks | 7.1.1 | desarrollo | MIT |
| eslint-plugin-react-refresh | 0.5.7 | desarrollo | MIT |
| globals | 17.14.0 | desarrollo | MIT |
| typescript | 6.0.3 | desarrollo | Apache-2.0 |
| typescript-eslint | 8.72.1 | desarrollo | MIT |
| vite | 8.3.5 | desarrollo | MIT |

Fuentes de distribución: [npm](https://www.npmjs.com/), versiones/integridad en
[frontend/package-lock.json](frontend/package-lock.json). El archivo de Vite, por
ejemplo, incluye avisos adicionales: **MIT en la tabla no significa que todos
sus componentes sean MIT**.

### Alcance y redistribución

No es un inventario exhaustivo ni una auditoría jurídica de todas las transitivas,
binarios nativos, herramientas o futuras versiones. Los locks fijan paquetes, no
acreditan por sí mismos cumplimiento de licencias. No se han copiado fuentes de
esas dependencias al código propio.

Al instalar, conservar los `LICENSE`, `NOTICE` y copyrights suministrados en
`backend/.venv/lib/python3.12/site-packages/` y `frontend/node_modules/`.
**Antes de distribuir un bundle, imagen o ejecutable**, inventariar también todas
las transitivas/componentes realmente incluidos y adjuntar sus avisos/textos
aplicables; este recopilatorio de directas no sustituye ese trabajo. No eliminar
avisos de terceros al minificar/empaquetar. Ollama, Python, Node, uv y Chromium
son herramientas externas, no componentes relicenciados ni redistribuidos aquí;
consultar sus respectivas distribuciones/licencias.

## Modelos: condiciones independientes

Se consultaron `/api/show` y `/api/tags` de la instalación local existente,
sin descargar ni cambiar modelos. [Copias de los campos locales `license`](docs/licenses/models.txt)
conservan sus textos y hashes, **no pesos**. Las etiquetas pueden cambiar:
registrar/revisar digest y términos de la versión usada, no inferir licencia por
el nombre de familia.

| Modelo observado | Titular/proveedor | Condiciones | Digest observado |
| --- | --- | --- | --- |
| qwen3:4b | Alibaba Cloud / equipo Qwen | Apache License 2.0 | `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7` |
| embeddinggemma:latest | Google | Gemma Terms of Use + Gemma Prohibited Use Policy; **no MIT ni Apache-2.0** | `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1` |

Fuentes oficiales consultadas el 2026-11-15:

- [Qwen3-4B: LICENSE del autor](https://huggingface.co/Qwen/Qwen3-4B/blob/main/LICENSE),
  [distribución qwen3:4b en Ollama](https://ollama.com/library/qwen3:4b).
  La copia local conserva `Copyright 2024 Alibaba Cloud` y Apache-2.0.
- [EmbeddingGemma en Ollama](https://ollama.com/library/embeddinggemma),
  [Gemma Terms of Use](https://ai.google.dev/gemma/terms),
  [Gemma Prohibited Use Policy](https://ai.google.dev/gemma/prohibited_use_policy).
  El apéndice web incluye EmbeddingGemma; no confundir con términos de otras
  familias, por ejemplo Gemma 4.

**Diferencia de fechas observada:** el campo local de EmbeddingGemma dice
`Last modified: March 24, 2025`; la página oficial consultada dice
`Last modified: April 1, 2026`. Se conserva la copia local sin alterarla, pero no
se presenta como copia de la página vigente ni se decide aquí qué versión rige
cada uso. Revisar los términos aplicables y su política antes de usar/distribuir;
los enlaces y resúmenes no sustituyen el acuerdo.

Los términos de Gemma imponen restricciones de uso y condiciones de distribución;
su definición de distribución incluye ofrecer funcionalidad por servicio alojado.
No basta con evitar copiar pesos para ignorarlos. Revisar especialmente §§3.1–3.2:
avisos, copia del acuerdo, restricciones exigibles a receptores y modificaciones,
según corresponda. Aviso exigido para distribuciones no alojadas:

> Gemma is provided under and subject to the Gemma Terms of Use found at ai.google.dev/gemma/terms

Este repositorio de código no distribuye Gemma ni derivados de modelos, no
configura un servicio público y no asegura que una futura publicación alojada
cumpla esas condiciones. Las salidas de los modelos no son garantías de exactitud
ni autorizaciones para usar datos de terceros. Los datos/capturas ajenos que se
incorporen en el futuro requieren revisar permisos por separado.
