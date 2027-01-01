"""Local generations: cooperative Linux/WSL2 locks and the ACTIVE publication point."""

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
            raise ValueError("Non-integer version")
        return value


def _directory(path: Path) -> None:
    try:
        valid = path.is_absolute() and stat.S_ISDIR(path.lstat().st_mode)
    except OSError:
        valid = False
    if not valid:
        raise StorageError("INDEX_LAYOUT", "A local, absolute, non-symlink directory is required.")


@contextmanager
def index_lock(root: Path, *, exclusive: bool = False) -> Iterator[None]:
    """Do not wait. Never delete/replace .lock; keep it across generations.

    Readers must close their IndexStore BEFORE releasing LOCK_SH. It does not protect
    direct IndexStore consumers or processes that ignore this protocol.
    """
    fd = None
    try:
        if not root.is_absolute():
            raise StorageError("INDEX_LAYOUT", "INDEX_DIR must be absolute.")
        if exclusive:
            root.mkdir(parents=True, exist_ok=True)
        elif not root.exists():
            raise StorageError("INDEX_MISSING", "No index; run docvernia index.")
        _directory(root)
        flags = os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
        flags |= (os.O_RDWR | os.O_CREAT) if exclusive else os.O_RDONLY
        fd = os.open(root / ".lock", flags, 0o600)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise StorageError("INDEX_LAYOUT", "Lock is not a regular file; check INDEX_DIR.")
        try:
            fcntl.flock(fd, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in (errno.EAGAIN, errno.EACCES):
                raise StorageError(
                    "INDEX_BUSY", "Index busy; stop readers/API/MCP and retry."
                ) from None
            raise
    except FileNotFoundError:
        if fd is not None:
            os.close(fd)
        raise StorageError("INDEX_MISSING", "No active index; run docvernia index.") from None
    except BaseException as error:
        if fd is not None:
            os.close(fd)
        if isinstance(error, OSError):
            raise StorageError("INDEX_LOCK", "Could not lock INDEX_DIR.") from None
        raise
    try:
        yield
    finally:
        # close releases flock even on exceptions/cancellation; no unlink.
        os.close(fd)


@contextmanager
def ai_lock(root: Path) -> Iterator[None]:
    """Only inside index_lock: serialize cooperating AI work per INDEX_DIR.

    Order index → AI, never recursive. It does not protect external Ollama clients.
    API/ask/MCP must integrate it into their operations, not acquire it again when nesting.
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
            raise StorageError("AI_LOCK", "AI lock is not a regular file; check INDEX_DIR.")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in (errno.EAGAIN, errno.EACCES):
                raise StorageError("AI_BUSY", "AI busy; retry later.") from None
            raise
    except BaseException as error:
        if fd is not None:
            os.close(fd)
        if isinstance(error, OSError):
            raise StorageError("AI_LOCK", "Could not lock AI.") from None
        raise
    try:
        yield
    finally:
        os.close(fd)  # Keep the inode stable; no unlink.


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = value
    return result


def read_active(root: Path) -> ActiveGeneration:
    """Only under index_lock; do not follow links or accept arbitrary paths."""
    try:
        fd = os.open(root / "ACTIVE", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise ValueError("ACTIVE is not a regular file")
            raw = handle.read(MAX_ACTIVE_BYTES + 1)
        if not 0 < len(raw) <= MAX_ACTIVE_BYTES:
            raise ValueError("ACTIVE out of bounds")
        json.loads(raw, object_pairs_hook=_unique)
        return ActiveGeneration.model_validate_json(raw)
    except FileNotFoundError:
        raise StorageError("INDEX_MISSING", "No active index; run docvernia index.") from None
    except (OSError, ValueError):
        raise StorageError(
            "INDEX_ACTIVE", "Invalid ACTIVE; reindex without deleting data."
        ) from None


@contextmanager
def open_active(root: Path, expected: IndexSpec) -> Iterator[IndexStore]:
    """Holds LOCK_SH for the whole life of the store, including its closing.

    expected must come from the caller's CURRENT configuration/corpus/identity,
    never from copying the stored manifest. No catalog, search or probing here.
    """
    with index_lock(root):
        active = read_active(root)
        generations = root / "generations"
        _directory(generations)
        container = generations / active.generation
        _directory(container)
        with IndexStore.open(container / "index", expected) as store:
            if store.manifest.fingerprint != active.manifest_sha256 or store.count != active.chunks:
                raise StorageError("INDEX_ACTIVE", "Incomplete/inconsistent generation; reindex.")
            yield store


def publish_active(root: Path, active: ActiveGeneration) -> bool:
    """Writer with LOCK_EX only. os.replace is the commit; no rollback afterwards.

    Returns a directory-fsync warning, not a post-commit indexing failure.
    An interruption around replace has an uncertain outcome: keep the
    candidate and check ACTIVE, never assume the old generation is still active.
    DB durability on power loss is not promised.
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
