"""Generaciones locales: locks cooperantes Linux/WSL2 y punto de publicación ACTIVE."""

import errno
import fcntl
import json
import os
import stat
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docvernia.manifest import IndexSpec, StorageError
from docvernia.storage import IndexStore

MAX_ACTIVE_BYTES = 4096


class ActiveGeneration(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    generation: str = Field(pattern=r"^gen_[0-9a-f]{32}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    chunks: int = Field(gt=0)

    @field_validator("schema_version", mode="before")
    @classmethod
    def exact_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("Versión no entera")
        return value


def _directory(path: Path) -> None:
    try:
        valid = path.is_absolute() and stat.S_ISDIR(path.lstat().st_mode)
    except OSError:
        valid = False
    if not valid:
        raise StorageError("INDEX_LAYOUT", "Se requiere directorio absoluto local no symlink.")


@contextmanager
def index_lock(root: Path, *, exclusive: bool = False) -> Iterator[None]:
    """No esperar. Nunca borrar/reemplazar .lock; conservarlo entre generaciones.

    Lectores deben cerrar su IndexStore ANTES de liberar LOCK_SH. No protege a
    consumidores directos de IndexStore ni a procesos que ignoren este protocolo.
    """
    fd = None
    try:
        if not root.is_absolute():
            raise StorageError("INDEX_LAYOUT", "INDEX_DIR debe ser absoluto.")
        if exclusive:
            root.mkdir(parents=True, exist_ok=True)
        elif not root.exists():
            raise StorageError("INDEX_MISSING", "No hay índice; ejecutar docvernia index.")
        _directory(root)
        flags = os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
        flags |= (os.O_RDWR | os.O_CREAT) if exclusive else os.O_RDONLY
        fd = os.open(root / ".lock", flags, 0o600)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise StorageError("INDEX_LAYOUT", "Lock no regular; revisar INDEX_DIR.")
        try:
            fcntl.flock(fd, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in (errno.EAGAIN, errno.EACCES):
                raise StorageError(
                    "INDEX_BUSY", "Índice ocupado; detener lectores/API/MCP y reintentar."
                ) from None
            raise
    except FileNotFoundError:
        if fd is not None:
            os.close(fd)
        raise StorageError(
            "INDEX_MISSING", "No hay índice activo; ejecutar docvernia index."
        ) from None
    except BaseException as error:
        if fd is not None:
            os.close(fd)
        if isinstance(error, OSError):
            raise StorageError("INDEX_LOCK", "No se pudo bloquear INDEX_DIR.") from None
        raise
    try:
        yield
    finally:
        # close libera flock incluso en excepciones/cancelación; sin unlink.
        os.close(fd)


@contextmanager
def ai_lock(root: Path) -> Iterator[None]:
    """Solo dentro de index_lock: serializar IA cooperante por INDEX_DIR.

    Orden índice → IA, nunca recursivo. No protege clientes externos de Ollama.
    API/ask/MCP deben integrarlo en sus tareas, no adquirirlo otra vez al anidar.
    """
    _directory(root)
    fd = None
    try:
        fd = os.open(
            root / ".ai.lock",
            os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
            0o600,
        )
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise StorageError("AI_LOCK", "Lock de IA no regular; revisar INDEX_DIR.")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in (errno.EAGAIN, errno.EACCES):
                raise StorageError("AI_BUSY", "IA ocupada; reintentar más tarde.") from None
            raise
    except BaseException as error:
        if fd is not None:
            os.close(fd)
        if isinstance(error, OSError):
            raise StorageError("AI_LOCK", "No se pudo bloquear IA.") from None
        raise
    try:
        yield
    finally:
        os.close(fd)  # Mantener inode estable; no unlink.


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Clave duplicada")
        result[key] = value
    return result


def read_active(root: Path) -> ActiveGeneration:
    """Solo bajo index_lock; no seguir enlaces ni aceptar rutas arbitrarias."""
    try:
        fd = os.open(root / "ACTIVE", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise ValueError("ACTIVE no regular")
            raw = handle.read(MAX_ACTIVE_BYTES + 1)
        if not 0 < len(raw) <= MAX_ACTIVE_BYTES:
            raise ValueError("ACTIVE fuera de límite")
        json.loads(raw, object_pairs_hook=_unique)
        return ActiveGeneration.model_validate_json(raw)
    except FileNotFoundError:
        raise StorageError(
            "INDEX_MISSING", "No hay índice activo; ejecutar docvernia index."
        ) from None
    except (OSError, ValueError):
        raise StorageError("INDEX_ACTIVE", "ACTIVE inválido; reindexar sin borrar datos.") from None


@contextmanager
def open_active(root: Path, expected: IndexSpec) -> Iterator[IndexStore]:
    """Mantiene LOCK_SH durante toda la vida del store, incluida su clausura.

    expected debe venir de configuración/corpus/identidad ACTUALES del caller,
    nunca de copiar el manifest guardado. Sin catálogo, búsqueda ni sondeos aquí.
    """
    with index_lock(root):
        active = read_active(root)
        generations = root / "generations"
        _directory(generations)
        container = generations / active.generation
        _directory(container)
        with IndexStore.open(container / "index", expected) as store:
            if store.manifest.fingerprint != active.manifest_sha256 or store.count != active.chunks:
                raise StorageError(
                    "INDEX_ACTIVE", "Generación incompleta/inconsistente; reindexar."
                )
            yield store


def publish_active(root: Path, active: ActiveGeneration) -> bool:
    """Solo escritor con LOCK_EX. os.replace es el commit; no rollback después.

    Retorna aviso de fsync del directorio, no un fallo de indexación post-commit.
    Una interrupción alrededor de replace tiene resultado incierto: retener el
    candidato y comprobar ACTIVE, nunca asumir que la generación vieja sigue activa.
    No se promete durabilidad de la BD ante pérdida de alimentación.
    """
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    temp = None
    committed = False
    warning = False
    try:
        fd, name = tempfile.mkstemp(prefix=".ACTIVE-", dir=root)
        temp = Path(name)
        with os.fdopen(fd, "wb") as handle:
            handle.write(active.model_dump_json().encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, root / "ACTIVE")
        committed = True
        try:
            os.fsync(directory)
        except OSError:
            warning = True
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            os.close(directory)
        except OSError:
            if not committed:
                raise
            warning = True
    return warning
