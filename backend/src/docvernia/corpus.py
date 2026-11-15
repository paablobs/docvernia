"""Markdown discovery/reading without network, normalization, chunks or persistence.

Linux/WSL2: descriptors anchor identities, not a transactional snapshot.
The operator must keep the corpus stable while it is read.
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
    """Safe error: code and relative path; never content or an OS exception."""

    def __init__(self, code: str, message: str, path: str = ".") -> None:
        self.code = code
        self.path = path
        super().__init__(f"{message} ({json.dumps(path, ensure_ascii=True)})")


def _io_error(error: OSError, path: str) -> CorpusError:
    if error.errno in (errno.ELOOP, errno.ENOTDIR):
        return CorpusError("UNSAFE_PATH", "The path changed or contains a disallowed link", path)
    return CorpusError("READ_ERROR", "Could not read the corpus; check access and stability", path)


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
        raise CorpusError("UNSAFE_PATH", "DOCS_DIR must be a resolved absolute path")
    # Do not open by pathname in one go: an ancestor can also be a symlink.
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
            "CORPUS_CHANGED", "The corpus changed during reading; retry with a stable corpus", path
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
                        "SCAN_LIMIT",
                        f"More than {MAX_SCAN_ENTRIES} entries in the corpus",
                        relative,
                    )
                name = entry.name
                if name in ("", ".", "..") or "/" in name or "\x00" in name:
                    raise CorpusError("UNSAFE_PATH", "Disallowed path component", relative)
                # Non-UTF-8 POSIX names cannot be published as Unicode paths.
                try:
                    name.encode("utf-8", errors="strict")
                except UnicodeError:
                    raise CorpusError("INVALID_PATH", "Non-UTF-8 file name", relative) from None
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
                            f"More than {MAX_DIRECTORY_DEPTH} directory levels",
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
            raise CorpusError("FILE_COUNT_LIMIT", "Too many Markdown files; check MAX_FILES", path)
        if info.st_nlink != 1:
            raise CorpusError(
                "UNSAFE_PATH", "Markdown files with multiple hardlinks are not supported", path
            )
        remaining = self.settings.max_total_bytes - self.total_bytes
        self.check_size(info.st_size, remaining, path)
        with _opened(name, _FILE_FLAGS, parent, path) as fd:
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode):
                raise CorpusError(
                    "UNSAFE_PATH", "The Markdown file stopped being a regular file", path
                )
            _check_unchanged(info, opened, path)
            raw = _read_bounded(fd, min(self.settings.max_file_bytes, remaining))
            self.check_size(len(raw), remaining, path)
            _check_unchanged(opened, os.fstat(fd), path)
            # Do not rely on timestamp granularity to detect replacements.
            _check_unchanged(opened, os.stat(name, dir_fd=parent, follow_symlinks=False), path)
            if len(raw) != opened.st_size:
                raise CorpusError("CORPUS_CHANGED", "The size read does not match the file", path)
        try:
            text = raw.decode("utf-8", errors="strict")
        except UnicodeError:
            raise CorpusError("INVALID_UTF8", "Markdown is not valid UTF-8", path) from None
        if "\x00" in text:
            raise CorpusError("INVALID_CONTENT", "Markdown contains a binary NUL", path)
        self.total_bytes += len(raw)
        if not text.removeprefix("\ufeff").strip():
            self.skipped.append(SkippedPath(path, "empty"))
        else:
            self.documents.append(SourceDocument(path, text, len(raw)))

    def check_size(self, size: int, remaining: int, path: str) -> None:
        if size > self.settings.max_file_bytes:
            raise CorpusError(
                "FILE_SIZE_LIMIT", "Markdown exceeds MAX_FILE_BYTES; not truncated", path
            )
        if size > remaining:
            raise CorpusError(
                "TOTAL_SIZE_LIMIT", "Corpus exceeds MAX_TOTAL_BYTES; not truncated", path
            )


def read_corpus(settings: Settings) -> CorpusRead:
    """Read everything or fail; a missing root is an error, an empty corpus is an empty result.

    Empty/blank Markdown files consume budget and are reported as skipped.
    Symlinks are never followed. It creates no paths and runs no document instructions.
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
