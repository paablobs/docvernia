"""Descubrimiento/lectura Markdown sin red, normalización, chunks ni persistencia.

Linux/WSL2: los descriptores anclan identidades, no una instantánea transaccional.
El operador debe mantener estable el corpus mientras se lee.
"""

import errno
import json
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from docvernia.config import Settings

MAX_SCAN_ENTRIES = 10000
MAX_DIRECTORY_DEPTH = 64
EXCLUDED_DIRECTORIES = frozenset({".git", "node_modules", ".venv", "index", "indexes", ".chroma"})
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC


@dataclass(frozen=True)
class SourceDocument:
    path: str
    text: str
    size_bytes: int


@dataclass(frozen=True)
class SkippedPath:
    path: str
    reason: str


@dataclass(frozen=True)
class CorpusRead:
    documents: tuple[SourceDocument, ...]
    skipped: tuple[SkippedPath, ...]
    files_seen: int
    total_bytes: int


class CorpusError(Exception):
    """Error seguro: código y ruta relativa; nunca contenido o excepción de SO."""

    def __init__(self, code: str, message: str, path: str = ".") -> None:
        self.code = code
        self.path = path
        super().__init__(f"{message} ({json.dumps(path, ensure_ascii=True)})")


def _io_error(error: OSError, path: str) -> CorpusError:
    if error.errno in (errno.ELOOP, errno.ENOTDIR):
        return CorpusError("UNSAFE_PATH", "La ruta cambió o contiene un enlace no permitido", path)
    return CorpusError(
        "READ_ERROR", "No se pudo leer el corpus; revisar acceso y estabilidad", path
    )


@contextmanager
def _opened(name: str, flags: int, parent: int | None, path: str) -> Iterator[int]:
    try:
        fd = os.open(name, flags, dir_fd=parent)
    except OSError as error:
        raise _io_error(error, path) from None
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def _root_fd(root: Path) -> Iterator[int]:
    if not root.is_absolute() or any(part in (".", "..") for part in root.parts[1:]):
        raise CorpusError("UNSAFE_PATH", "DOCS_DIR debe ser una ruta absoluta resuelta")
    # No abrir de golpe por pathname: un ancestro también puede ser un symlink.
    fd = os.open("/", _DIRECTORY_FLAGS)
    try:
        for part in root.parts[1:]:
            new_fd = os.open(part, _DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = new_fd
        yield fd
    finally:
        os.close(fd)


def _signature(info: os.stat_result) -> tuple[int, ...]:
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_nlink,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def _check_unchanged(before: os.stat_result, after: os.stat_result, path: str) -> None:
    if _signature(before) != _signature(after):
        raise CorpusError(
            "CORPUS_CHANGED", "El corpus cambió durante la lectura; reintentar estable", path
        )


def _read_bounded(fd: int, limit: int) -> bytes:
    parts: list[bytes] = []
    remaining = limit + 1
    while remaining:
        part = os.read(fd, min(65536, remaining))
        if not part:
            break
        parts.append(part)
        remaining -= len(part)
    return b"".join(parts)


class _Reader:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.documents: list[SourceDocument] = []
        self.skipped: list[SkippedPath] = []
        self.entries_seen = 0
        self.files_seen = 0
        self.total_bytes = 0

    def names(self, fd: int, relative: str) -> list[str]:
        names = []
        with os.scandir(fd) as entries:
            for entry in entries:
                self.entries_seen += 1
                if self.entries_seen > MAX_SCAN_ENTRIES:
                    raise CorpusError(
                        "SCAN_LIMIT", f"Más de {MAX_SCAN_ENTRIES} entradas en el corpus", relative
                    )
                name = entry.name
                if name in ("", ".", "..") or "/" in name or "\x00" in name:
                    raise CorpusError("UNSAFE_PATH", "Componente de ruta no permitido", relative)
                # Los nombres POSIX no UTF-8 no son publicables como paths Unicode.
                try:
                    name.encode("utf-8", errors="strict")
                except UnicodeError:
                    raise CorpusError(
                        "INVALID_PATH", "Nombre de archivo no UTF-8", relative
                    ) from None
                names.append(name)
        return sorted(names)

    def walk(self, fd: int, relative: str = "", depth: int = 0) -> None:
        before = os.fstat(fd)
        try:
            names = self.names(fd, relative or ".")
        except OSError as error:
            raise _io_error(error, relative or ".") from None
        for name in names:
            path = f"{relative}/{name}" if relative else name
            try:
                info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):
                    self.skipped.append(SkippedPath(path, "symlink"))
                elif stat.S_ISDIR(info.st_mode):
                    if name in EXCLUDED_DIRECTORIES:
                        self.skipped.append(SkippedPath(path, "excluded_directory"))
                        continue
                    if depth >= MAX_DIRECTORY_DEPTH:
                        raise CorpusError(
                            "DEPTH_LIMIT",
                            f"Más de {MAX_DIRECTORY_DEPTH} niveles de directorios",
                            path,
                        )
                    with _opened(name, _DIRECTORY_FLAGS, fd, path) as child:
                        _check_unchanged(info, os.fstat(child), path)
                        self.walk(child, path, depth + 1)
                        _check_unchanged(
                            info, os.stat(name, dir_fd=fd, follow_symlinks=False), path
                        )
                elif not stat.S_ISREG(info.st_mode):
                    self.skipped.append(SkippedPath(path, "not_regular"))
                elif Path(name).suffix.lower() != ".md":
                    self.skipped.append(SkippedPath(path, "not_markdown"))
                else:
                    self.read_file(fd, name, path, info)
            except OSError as error:
                raise _io_error(error, path) from None
        _check_unchanged(before, os.fstat(fd), relative or ".")

    def read_file(self, parent: int, name: str, path: str, info: os.stat_result) -> None:
        self.files_seen += 1
        if self.files_seen > self.settings.max_files:
            raise CorpusError(
                "FILE_COUNT_LIMIT", "Demasiados archivos Markdown; revisar MAX_FILES", path
            )
        if info.st_nlink != 1:
            raise CorpusError("UNSAFE_PATH", "No se admiten Markdown con hardlinks múltiples", path)
        remaining = self.settings.max_total_bytes - self.total_bytes
        self.check_size(info.st_size, remaining, path)
        with _opened(name, _FILE_FLAGS, parent, path) as fd:
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode):
                raise CorpusError("UNSAFE_PATH", "El Markdown dejó de ser un archivo regular", path)
            _check_unchanged(info, opened, path)
            raw = _read_bounded(fd, min(self.settings.max_file_bytes, remaining))
            self.check_size(len(raw), remaining, path)
            _check_unchanged(opened, os.fstat(fd), path)
            # No depender de la granularidad de timestamps para detectar reemplazos.
            _check_unchanged(opened, os.stat(name, dir_fd=parent, follow_symlinks=False), path)
            if len(raw) != opened.st_size:
                raise CorpusError(
                    "CORPUS_CHANGED", "El tamaño leído no coincide con el archivo", path
                )
        try:
            text = raw.decode("utf-8", errors="strict")
        except UnicodeError:
            raise CorpusError("INVALID_UTF8", "Markdown no es UTF-8 válido", path) from None
        if "\x00" in text:
            raise CorpusError("INVALID_CONTENT", "Markdown contiene NUL binario", path)
        self.total_bytes += len(raw)
        if not text.removeprefix("\ufeff").strip():
            self.skipped.append(SkippedPath(path, "empty"))
        else:
            self.documents.append(SourceDocument(path, text, len(raw)))

    def check_size(self, size: int, remaining: int, path: str) -> None:
        if size > self.settings.max_file_bytes:
            raise CorpusError(
                "FILE_SIZE_LIMIT", "Markdown excede MAX_FILE_BYTES; no se trunca", path
            )
        if size > remaining:
            raise CorpusError(
                "TOTAL_SIZE_LIMIT", "Corpus excede MAX_TOTAL_BYTES; no se trunca", path
            )


def read_corpus(settings: Settings) -> CorpusRead:
    """Leer todo o fallar; raíz ausente es error, corpus vacío es resultado vacío.

    Markdown vacíos/blancos consumen presupuesto y se informan como omitidos.
    Nunca se siguen symlinks. No crea rutas ni ejecuta instrucciones de documentos.
    """
    reader = _Reader(settings)
    try:
        with _root_fd(settings.docs_dir) as fd:
            reader.walk(fd)
    except OSError as error:
        raise _io_error(error, ".") from None
    return CorpusRead(
        tuple(sorted(reader.documents, key=lambda item: item.path)),
        tuple(sorted(reader.skipped, key=lambda item: item.path)),
        reader.files_seen,
        reader.total_bytes,
    )
