"""Segmentación Markdown offline y pérdida cero sobre coordenadas originales.

El estimador usa bytes UTF-8, NO el tokenizer de un modelo. No hay normalización,
I/O, tokenizer implícito, LlamaIndex global, modelos ni ejecución de documentos.
"""

import hashlib
import json
import re
from array import array
from bisect import bisect_left, bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath

from docvernia.corpus import SourceDocument

CHUNKING_VERSION = "markdown-v1"
TOKEN_ESTIMATOR = "utf8-bytes-v1"
MAX_SECTIONS_PER_DOCUMENT = 10000
MAX_CHUNKS_PER_DOCUMENT = 10000
_PHYSICAL_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n|$)")
_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?)|[ \t]*)$")
_SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_CONTAINER = re.compile(r"^(?: {4}| {0,3}\t| {0,3}(?:>|[-+*][ \t]|[0-9]{1,9}[.)][ \t]))")
_THEMATIC = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _identity(parts: list[object]) -> str:
    return _sha(json.dumps(parts, ensure_ascii=False, separators=(",", ":")))


@dataclass(frozen=True)
class ChunkingConfig:
    target_tokens: int = 350
    max_tokens: int = 400
    overlap_tokens: int = 50

    def __post_init__(self) -> None:
        values = (self.target_tokens, self.max_tokens, self.overlap_tokens)
        if any(type(value) is not int for value in values):
            raise ValueError("Los presupuestos de chunking deben ser enteros")
        if not 4 <= self.target_tokens <= self.max_tokens:
            raise ValueError("Chunking requiere 4 <= target_tokens <= max_tokens")
        if not 0 <= self.overlap_tokens < self.target_tokens:
            raise ValueError("Chunking requiere 0 <= overlap_tokens < target_tokens")

    @property
    def fingerprint(self) -> str:
        return _identity(
            [
                CHUNKING_VERSION,
                TOKEN_ESTIMATOR,
                self.target_tokens,
                self.max_tokens,
                self.overlap_tokens,
            ]
        )


DEFAULT_CHUNKING_CONFIG = ChunkingConfig()


@dataclass(frozen=True)
class Section:
    index: int
    heading: str
    level: int
    start_offset: int
    end_offset: int
    start_line: int
    end_line: int


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    path: str
    heading: str
    section_index: int
    start_offset: int
    end_offset: int
    core_start_offset: int
    start_line: int
    end_line: int
    text: str
    content_hash: str
    estimated_tokens: int
    overlap_tokens: int


@dataclass(frozen=True)
class ChunkedDocument:
    document_id: str
    path: str
    title: str
    content_hash: str
    size_bytes: int
    chunking_fingerprint: str
    sections: tuple[Section, ...]
    chunks: tuple[Chunk, ...]


class _Source:
    def __init__(self, text: str) -> None:
        self.text = text
        self.lines = [0] + [
            match.end() for match in _PHYSICAL_LINE.finditer(text) if match.end() > match.start()
        ]
        self.byte_prefix = array("Q", [0])
        for char in text:
            self.byte_prefix.append(self.byte_prefix[-1] + len(char.encode("utf-8")))

    def size(self, start: int, end: int) -> int:
        return self.byte_prefix[end] - self.byte_prefix[start]

    def line(self, offset: int) -> int:
        return bisect_right(self.lines, offset)

    def line_text(self, index: int) -> str:
        raw = self.text[self.lines[index] : self.lines[index + 1]].rstrip("\r\n")
        return raw.removeprefix("\ufeff") if index == 0 else raw

    def crlf_boundary(self, offset: int) -> bool:
        return 0 < offset < len(self.text) and self.text[offset - 1 : offset + 1] == "\r\n"


def _atx_heading(raw: str) -> str:
    """Retirar hashes de cierre sin búsqueda/backtracking sobre espacios internos."""
    heading = raw.strip(" \t")
    prefix = heading.rstrip("#")
    if len(prefix) < len(heading) and (not prefix or prefix.endswith((" ", "\t"))):
        return prefix.rstrip(" \t")
    return heading


def _scan(source: _Source) -> tuple[tuple[Section, ...], dict[int, int]]:
    """Subset explícito: ATX, Setext de una línea y fences fuera de containers."""
    markers = [(0, "", 0)]
    fences: dict[int, int] = {}
    opened: tuple[str, int, int] | None = None
    index = 0
    while index < len(source.lines) - 1:
        line = source.line_text(index)
        start = source.lines[index]
        if opened is not None:
            char, count, fence_start = opened
            if re.fullmatch(r" {0,3}" + re.escape(char) + "{" + str(count) + r",}[ \t]*", line):
                fences[fence_start] = source.lines[index + 1]
                opened = None
            index += 1
            continue
        fence = _FENCE.fullmatch(line)
        if fence and not (fence[1][0] == "`" and "`" in fence[2]):
            opened = (fence[1][0], len(fence[1]), start)
            index += 1
            continue
        atx = _ATX.fullmatch(line)
        heading: str | None = None
        level = 0
        if atx:
            heading = _atx_heading(atx[2] or "")
            level = len(atx[1])
        elif (
            line.strip(" \t")
            and not _CONTAINER.match(line)
            and not _THEMATIC.fullmatch(line)
            and index + 2 < len(source.lines)
        ):
            underline = _SETEXT.fullmatch(source.line_text(index + 1))
            if underline:
                heading = line.strip(" \t")
                level = 1 if underline[1][0] == "=" else 2
                index += 1
        if heading is not None:
            if start == 0:
                markers[0] = (start, heading, level)
            else:
                if len(markers) >= MAX_SECTIONS_PER_DOCUMENT:
                    raise ValueError(
                        f"SECTION_LIMIT: máximo {MAX_SECTIONS_PER_DOCUMENT} por documento"
                    )
                markers.append((start, heading, level))
        index += 1
    if opened is not None:
        fences[opened[2]] = len(source.text)
    sections = []
    for occurrence, (start, heading, level) in enumerate(markers):
        end = markers[occurrence + 1][0] if occurrence + 1 < len(markers) else len(source.text)
        if start < end:
            sections.append(
                Section(
                    occurrence, heading, level, start, end, source.line(start), source.line(end - 1)
                )
            )
    return tuple(sections), fences


def _pieces(
    source: _Source, section: Section, fences: dict[int, int], config: ChunkingConfig
) -> Iterator[tuple[int, int]]:
    start = section.start_offset
    while start < section.end_offset:
        end = fences.get(start, start)
        if end == start or source.size(start, end) > config.max_tokens:
            end = source.lines[bisect_right(source.lines, start)]
            if source.size(start, end) > config.max_tokens:
                end = (
                    bisect_right(
                        source.byte_prefix,
                        source.byte_prefix[start] + config.target_tokens,
                        lo=start + 1,
                        hi=end + 1,
                    )
                    - 1
                )
                if source.crlf_boundary(end):
                    end -= 1
        yield start, end
        start = end


def _cores(
    source: _Source, pieces: Iterator[tuple[int, int]], config: ChunkingConfig
) -> Iterator[tuple[int, int]]:
    current: tuple[int, int] | None = None
    for start, end in pieces:
        if current is not None and source.size(current[0], end) <= config.target_tokens:
            current = (current[0], end)
        else:
            if current is not None:
                yield current
            current = (start, end)
    if current is not None:
        yield current


def _overlap_start(
    source: _Source,
    low: int,
    high: int,
    section: Section,
    previous_start: int,
    protected: dict[int, int],
    protected_starts: list[int],
    config: ChunkingConfig,
) -> int:
    budget = min(config.overlap_tokens, config.max_tokens - source.size(low, high))
    earliest = max(
        section.start_offset,
        previous_start + 1,
        bisect_left(source.byte_prefix, source.byte_prefix[low] - budget),
    )

    def allowed(offset: int) -> bool:
        index = bisect_right(protected_starts, offset) - 1
        if index >= 0 and offset < protected[protected_starts[index]]:
            return offset == protected_starts[index]
        return not source.crlf_boundary(offset)

    # Preferir líneas completas, sin empezar dentro de una fence protegida.
    for index in range(bisect_left(source.lines, earliest), bisect_left(source.lines, low)):
        candidate = source.lines[index]
        if allowed(candidate):
            return candidate
    # Si no cabe una línea completa, permitir prefijo parcial de prosa/fence
    # sobredimensionada, pero nunca cortar una fence protegida ni CRLF.
    if source.crlf_boundary(earliest):
        earliest += 1
    if earliest < low and allowed(earliest):
        return earliest
    return low


def chunk_document(
    document: SourceDocument, config: ChunkingConfig = DEFAULT_CHUNKING_CONFIG
) -> ChunkedDocument:
    """Transformar un SourceDocument ya leído; no vuelve a abrir archivos.

    Offsets de caracteres Python [start,end); líneas físicas 1-based inclusivas.
    Cada core particiona el original; overlap se antepone sin cruzar secciones.
    La entrada vacía produce cero chunks; blancos directos se conservan.
    """
    path = PurePosixPath(document.path)
    if (
        not path.parts
        or path.is_absolute()
        or path.as_posix() != document.path
        or ".." in path.parts
        or "\x00" in document.path
    ):
        raise ValueError("Se requiere ruta relativa POSIX canónica")
    try:
        raw = document.text.encode("utf-8", errors="strict")
        document.path.encode("utf-8", errors="strict")
    except UnicodeError:
        raise ValueError("SourceDocument debe contener UTF-8 válido") from None
    if (
        "\x00" in document.text
        or type(document.size_bytes) is not int
        or document.size_bytes != len(raw)
    ):
        raise ValueError("Contenido o tamaño de SourceDocument inválido")
    source = _Source(document.text)
    sections, fences = _scan(source)
    protected = {
        low: high for low, high in fences.items() if source.size(low, high) <= config.max_tokens
    }
    protected_starts = sorted(protected)
    document_id = "doc_" + _sha(document.path)
    fingerprint = config.fingerprint
    chunks = []
    for section in sections:
        # Calcular una vez: un heading muy largo no debe rehashearse por chunk.
        section_identity = _identity(
            [
                section.index,
                section.start_offset,
                section.heading,
                section.level,
            ]
        )
        previous_start = section.start_offset - 1
        for low, high in _cores(source, _pieces(source, section, fences, config), config):
            if len(chunks) >= MAX_CHUNKS_PER_DOCUMENT:
                raise ValueError(f"CHUNK_LIMIT: máximo {MAX_CHUNKS_PER_DOCUMENT} por documento")
            start = _overlap_start(
                source, low, high, section, previous_start, protected, protected_starts, config
            )
            text = document.text[start:high]
            content_hash = _sha(text)
            chunk_id = "chk_" + _identity(
                [
                    fingerprint,
                    document_id,
                    section_identity,
                    start,
                    high,
                    low,
                    content_hash,
                ]
            )
            chunks.append(
                Chunk(
                    chunk_id,
                    document_id,
                    document.path,
                    section.heading,
                    section.index,
                    start,
                    high,
                    low,
                    source.line(start),
                    source.line(high - 1),
                    text,
                    content_hash,
                    source.size(start, high),
                    source.size(start, low),
                )
            )
            previous_start = start
    title = next((section.heading for section in sections if section.heading), path.stem)
    return ChunkedDocument(
        document_id,
        document.path,
        title,
        hashlib.sha256(raw).hexdigest(),
        len(raw),
        fingerprint,
        sections,
        tuple(chunks),
    )
