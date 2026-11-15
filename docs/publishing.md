# Publicar en GitHub: instrucciones para el usuario

**Guía manual; no ejecutada por la tarea 09.5.** Publicar requiere una petición
explícita separada. No instala GitHub CLI, configura credenciales, cambia remotos,
crea repositorios, hace push, tags/releases ni despliega automáticamente.

## Situación de esta entrega

El checkout ya es un repositorio Git, rama `master`, con origin
`https://github.com/paablobs/docvernia.git`. La publicación de `207ee3e` fue pedida
por el usuario y verificada antes de iniciar 09.5. El commit de este cierre es
**local**; consulte `git log -1` para su hash. No asuma que llegó al remoto por
estar documentado aquí ni que el workflow de Actions ya pasó.

**Para este checkout use la ruta A.** No cree otro repositorio, no ejecute
`git init`, no renombre la rama y no sustituya origin. La ruta B solo sirve para
una copia Git que de verdad no tenga origin y para un repositorio nuevo vacío.

Todos los bloques son para Bash en Ubuntu WSL, desde la raíz del checkout. Lea
las condiciones antes de ejecutar; no pegue todos los bloques de ambas rutas.

## Revisión previa, antes de cualquier operación remota

```bash
git status --short --branch
git diff --stat
git diff --cached --stat
git log -5 --oneline
git remote -v
git ls-files
```

Revise localmente los archivos y commits que pretende publicar, no solo los
archivos ignorados. `.gitignore` **no retira un secreto ya versionado**, y un push
publica los commits alcanzables, incluido su historial. No incluir `.env`, API
keys, contraseñas, tokens, corpus privados, índices, pesos, entornos, logs ni
reportes privados. Los reportes demo elegidos contienen datos ficticios públicos;
no constituyen permiso para publicar futuros reportes.

Si encuentra información sensible: **deténgase**, no haga push ni borre/reescriba
historial automáticamente. Revocar/rotar una credencial y sanear su historial
requiere un procedimiento deliberado; borrar el archivo del último commit no
elimina versiones anteriores. La revisión de esta entrega no es una auditoría
exhaustiva de secretos del historial. No comparta salidas con credenciales en URLs.

Compruebe [MIT y atribuciones](../THIRD_PARTY_NOTICES.md), derechos de todos los
archivos y visibilidad deseada. Mantener privado no sustituye retirar secretos.
Autentíquese con su mecanismo GitHub existente (HTTPS mediante gestor de
credenciales o SSH configurado por usted). No ponga tokens en URLs/comandos,
archivos del repo o capturas; no hay que crear API keys para ejecutar Docvernia.

El cierre ya contiene su commit local. Si hay cambios adicionales sin commit,
no los incluya ciegamente: revise su propósito y autoría, añada **rutas explícitas**
y haga un commit deliberado con identidad existente. No usar `git add .`, inventar
identidad, modificar configuración global ni descartar cambios ajenos. Para
comprobar software sin GPU/Ollama, consulte [los checks del cierre](v1-status.md).

## Ruta A: origin ya existe (caso actual)

1. Compruebe que `git remote get-url --all origin` y
   `git remote get-url --all --push origin` señalan únicamente al mismo destino
   esperado **sin credenciales embebidas**. Si no coinciden
   con su intención, deténgase; no cambie URL ni borre origin por reflejo.
2. Solo después de aprobar la publicación, actualice referencias remotas y revise
   divergencia. `fetch` usa red/autenticación y actualiza referencias locales,
   pero no hace merge ni push:

```bash
branch=$(git symbolic-ref --quiet --short HEAD) || exit 1
test -n "$branch" || exit 1
git fetch origin || exit 1
git log --oneline "origin/$branch..HEAD" || exit 1
git log --oneline "HEAD..origin/$branch" || exit 1
```

Para la entrega actual `branch` debe ser `master`. Si aparece error por rama
remota inexistente, deténgase y revise; no convierta este caso automáticamente
en creación de repo. El primer log muestra commits locales a enviar, el segundo
commits remotos no incorporados. Si el segundo no está vacío, o hay divergencia,
revise con el usuario; no hacer pull/rebase/merge/reset ni push forzado automático.

3. Confirme árbol limpio, los commits/destino revisados y consentimiento para
   enviar. Entonces, y solo entonces, el usuario puede ejecutar:

```bash
test -z "$(git status --porcelain)" || exit 1
branch=$(git symbolic-ref --quiet --short HEAD) || exit 1
git push origin "$branch"
```

Si no hay commits nuevos, Git puede indicar que ya está actualizado. Si falla por
permisos, protección de rama o non-fast-forward, conserve el error y revise la
causa: no usar `--force`, cambiar visibilidad ni saltarse políticas.

## Ruta B: no existe origin y el usuario quiere un repositorio nuevo

**No corresponde al checkout de esta entrega.** Si origin existe, vuelva a A.

1. Con su sesión GitHub y permisos apropiados, cree un repositorio en la cuenta
   u organización elegida. Decida visibilidad explícitamente; privado es una
   opción prudente, no una garantía de confidencialidad.
2. Créelo **vacío**, sin inicializar README, licencia ni `.gitignore`: esos archivos
   y su historia ya están en el repositorio local. No usar importadores que
   reciban documentos privados ni crear un segundo historial por accidente.
3. Copie su URL HTTPS sin credenciales. En una copia Git sin origin, este bloque
   pide esa URL y solo añade origin si corresponde a GitHub y no contiene datos
   de autenticación ni caracteres de shell. Requiere confirmar antes el destino:

```bash
if git remote get-url origin >/dev/null 2>&1; then
  printf '%s\n' 'STOP: origin ya existe; use la ruta A.'
else
  read -r -p 'URL HTTPS del repo GitHub vacío, sin credenciales: ' remote_url
  if [[ "$remote_url" =~ ^https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+\.git$ ]]; then
    git remote add origin "$remote_url"
  else
    printf '%s\n' 'URL no admitida; revisar sin cambiar remotos.'
  fi
fi
```

4. Revise `git remote -v` y las comprobaciones previas. Si el repositorio es
   realmente vacío y aprobó enviar todos los commits alcanzables, publique la
   rama actual, sin renombrarla ni sobreescribir historia remota:

```bash
test -z "$(git status --porcelain)" || exit 1
branch=$(git symbolic-ref --quiet --short HEAD) || exit 1
git push -u origin "$branch"
```

Si Git rechaza el envío porque el remoto ya tiene historia, deténgase. No borrar
el repositorio, forzar el push ni resolver una historia ajena automáticamente.

## Verificación posterior al push manual

Con el mismo remoto/rama aprobados y después de que el push termine correctamente:

```bash
branch=$(git symbolic-ref --quiet --short HEAD) || exit 1
local_sha=$(git rev-parse HEAD) || exit 1
remote_sha=$(git ls-remote --exit-code origin "refs/heads/$branch" | cut -f1)
test -n "$remote_sha" && test "$local_sha" = "$remote_sha" || exit 1
git status --short --branch
printf 'HEAD local/remoto verificado: %s\n' "$local_sha"
```

Inspeccione también en GitHub la rama/commit y que no haya archivos sensibles.
El SHA coincidente confirma publicación de esa rama, **no** tests remotos ni
que todas las ramas/tags del repositorio sean iguales. Revise Actions por separado
si decide verificar CI: registre URL/commit/resultado realmente observados, nunca
invente un badge PASS. No se publica un tag/release ni se cambia a público como
parte de estos comandos.

## Fuentes oficiales

Consultadas el 2026-11-15; son referencia, no autorización para ejecutar sus
recetas completas ni sus ejemplos de `git add .`/creación/push automáticos:

- [Código local a GitHub](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github).
- [Administrar remotos](https://docs.github.com/en/get-started/git-basics/managing-remote-repositories).
- [Secret scanning y sus límites](https://docs.github.com/en/code-security/secret-scanning/introduction/about-secret-scanning).

[Volver al balance de v1](v1-status.md). No hay siguiente tarea automática.
