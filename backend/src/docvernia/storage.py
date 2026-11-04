"""Persistencia local de bajo nivel; NO rebuild, activación ni bloqueo entre procesos."""

import json
import math
import os
import stat
import struct
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Self

import chromadb
from chromadb.api import ClientAPI
from chromadb.api.models.Collection import Collection
from chromadb.config import Settings as ChromaSettings
from llama_index.core.schema import NodeRelationship, RelatedNodeInfo, TextNode
from llama_index.core.vector_stores.utils import metadata_dict_to_node
from llama_index.vector_stores.chroma import ChromaVectorStore

from docvernia.chunking import Chunk, ChunkedDocument, chunk_document
from docvernia.corpus import SourceDocument
from docvernia.embeddings import EmbeddingBatch, _validated_vectors
from docvernia.manifest import (
    CatalogSpec,
    IndexManifest,
    IndexSpec,
    StorageError,
    canonical_model,
    relative_path,
    sha256,
)

MAX_MANIFEST_BYTES = 65536


def _chunk_coordinates(chunk: Chunk) -> tuple[int, ...]:
    return (
        chunk.section_index,
        chunk.start_offset,
        chunk.end_offset,
        chunk.core_start_offset,
        chunk.start_line,
        chunk.end_line,
        chunk.estimated_tokens,
        chunk.overlap_tokens,
    )


def _float32_vectors(value: object, count: int, dimension: int) -> tuple[tuple[float, ...], ...]:
    """Validar la representación que Chroma realmente almacena/consulta."""
    vectors = _validated_vectors(value, count, dimension)
    return _validated_vectors(
        tuple(
            tuple(struct.unpack("!f", struct.pack("!f", number))[0] for number in vector)
            for vector in vectors
        ),
        count,
        dimension,
    )


def _settings() -> ChromaSettings:
    # Defaults tipados del SDK sin ejecutar BaseSettings/env/.env. Constantes propias;
    # nunca permitir que CHROMA_API_IMPL/OTEL/credenciales conviertan esto en HTTP.
    return ChromaSettings.model_construct(
        chroma_api_impl="chromadb.api.rust.RustBindingsAPI",
        anonymized_telemetry=False,
        chroma_otel_collection_endpoint="",
        chroma_otel_collection_headers={},
        chroma_otel_granularity=None,
        allow_reset=False,
    )


def _path(path: Path) -> Path:
    if not path.is_absolute() or path.is_symlink():
        raise StorageError("INDEX_PATH", "Usar directorio absoluto no symlink.")
    return path.resolve()


def _regular(path: Path) -> bool:
    try:
        return stat.S_ISREG(path.lstat().st_mode)
    except FileNotFoundError:
        return False


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Clave JSON duplicada")
        result[key] = value
    return result


def _read_manifest(path: Path) -> IndexManifest:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise ValueError("Manifest no regular")
            raw = handle.read(MAX_MANIFEST_BYTES + 1)
        if not 0 < len(raw) <= MAX_MANIFEST_BYTES:
            raise ValueError("Manifest fuera de límite")
        json.loads(raw, object_pairs_hook=_unique_object)
        return IndexManifest.model_validate_json(raw)
    except (OSError, ValueError):
        raise StorageError("INDEX_INVALID", "Manifest ausente o inválido; reindexar.") from None


class IndexStore:
    """Posee un PersistentClient; cerrar con `with`. Solo vectores precalculados.

    Append no es transacción de generación. Un fallo puede dejar datos parciales y
    envenena este handle. El futuro rebuild debe descartar su staging, nunca activar
    una generación incompleta. Directorio de confianza, sin garantía de sandbox/TOCTOU.
    """

    def __init__(self, manifest: IndexManifest, client: ClientAPI, collection: Collection) -> None:
        self._manifest = manifest
        self._client = client
        self._collection = collection
        self._vectors = ChromaVectorStore(chroma_collection=collection)
        self._closed = False
        self._failed = False
        self._catalog_only = False

    @classmethod
    def create(cls, path: Path, spec: IndexSpec) -> Self:
        """Crear SOLO directorio nuevo; jamás reemplazar ni borrar contenido previo."""
        spec.chunking.require_supported()
        path = _path(path)
        manifest = IndexManifest(created_at=datetime.now(UTC), spec=spec)
        client = None
        try:
            path.mkdir(parents=True, exist_ok=False)
            client = chromadb.PersistentClient(path=path / "chroma", settings=_settings())
            collection = client.create_collection(
                name=manifest.collection_name,
                embedding_function=None,
                metadata={"manifest_sha256": manifest.fingerprint},
                configuration={"hnsw": {"space": "cosine"}},
            )
            store = cls(manifest, client, collection)
            with (path / "manifest.json").open("xb") as handle:
                handle.write(manifest.canonical_bytes())
            return store
        except Exception:
            if client is not None:
                client.close()
            raise StorageError(
                "INDEX_CREATE", "No se pudo crear índice nuevo; revisar ruta."
            ) from None

    @classmethod
    def open(cls, path: Path, expected: IndexSpec) -> Self:
        """Validar antes de abrir Chroma: nunca crear una BD/colección al leer."""
        path = _path(path)
        manifest = _read_manifest(path / "manifest.json")
        manifest.require_compatible(expected)
        return cls._open_validated(path, manifest)

    @classmethod
    def open_catalog(cls, path: Path, expected: CatalogSpec) -> Self:
        """SOLO fuentes/metadatos offline; no certifica compatibilidad semántica.

        No omitir checks ni fabricar un IndexSpec con valores guardados. Digest y
        dimensión persistidos son históricos; open sigue exigiendo spec completo.
        """
        path = _path(path)
        manifest = _read_manifest(path / "manifest.json")
        manifest.require_catalog_compatible(expected)
        store = cls._open_validated(path, manifest)
        store._catalog_only = True
        return store

    @classmethod
    def _open_validated(cls, path: Path, manifest: IndexManifest) -> Self:
        chroma_path = path / "chroma"
        if chroma_path.is_symlink() or not _regular(chroma_path / "chroma.sqlite3"):
            raise StorageError("INDEX_INVALID", "Base de datos ausente o inválida; reindexar.")
        client = None
        try:
            client = chromadb.PersistentClient(path=chroma_path, settings=_settings())
            collection = client.get_collection(manifest.collection_name, embedding_function=None)
            if collection.metadata != {"manifest_sha256": manifest.fingerprint}:
                raise ValueError("Manifest y colección no corresponden")
            if collection.configuration["hnsw"]["space"] != manifest.spec.distance_metric:
                raise ValueError("Métrica incompatible")
            return cls(manifest, client, collection)
        except Exception:
            if client is not None:
                client.close()
            raise StorageError(
                "INDEX_INVALID", "Datos o colección incompatibles; reindexar."
            ) from None

    @property
    def manifest(self) -> IndexManifest:
        return self._manifest

    def _ready(self) -> None:
        if self._closed or self._failed:
            raise StorageError("INDEX_CLOSED", "Handle cerrado o fallido; descartar y cerrar.")

    @property
    def count(self) -> int:
        self._ready()
        try:
            return self._collection.count()
        except Exception:
            raise StorageError("INDEX_READ", "No se pudo leer el índice; reindexar.") from None

    def add(self, document: ChunkedDocument, batch: EmbeddingBatch) -> tuple[str, ...]:
        """Validar todo antes del primer write. Rechazar duplicados, nunca upsert."""
        self._ready()
        if self._catalog_only:
            raise StorageError("INDEX_READ_ONLY", "Apertura de catálogo no permite escrituras.")
        spec = self.manifest.spec
        try:
            relative_path(document.path)
            # Dataclass equality equipara True/1.0 con 1: no valida tipos. El
            # escritor exige los mismos enteros exactos que su lector, también
            # en la última pieza, antes de reconstruir o escribir cualquier nodo.
            if (
                type(document.size_bytes) is not int
                or any(
                    type(value) is not int
                    for chunk in document.chunks
                    for value in _chunk_coordinates(chunk)
                )
                or any(
                    type(value) is not int
                    for section in document.sections
                    for value in (
                        section.index,
                        section.level,
                        section.start_offset,
                        section.end_offset,
                        section.start_line,
                        section.end_line,
                    )
                )
            ):
                raise ValueError("Procedencia debe usar enteros exactos")
            original = "".join(
                c.text[c.core_start_offset - c.start_offset :] for c in document.chunks
            )
            source = SourceDocument(document.path, original, len(original.encode("utf-8")))
            if chunk_document(source, spec.chunking.config) != document:
                raise ValueError("Procedencia o chunking inválido")
            if canonical_model(batch.model_name) != spec.embedding_model:
                raise ValueError("Modelo incompatible")
            if type(batch.dimension) is not int or batch.dimension != spec.dimension:
                raise ValueError("Dimensión incompatible")
            # Mismo redondeo/validación float32 al escribir y al consultar.
            vectors = _float32_vectors(batch.vectors, len(document.chunks), spec.dimension)
            ids = [chunk.chunk_id for chunk in document.chunks]
            if len(set(ids)) != len(ids):
                raise ValueError("IDs repetidos")
            nodes = []
            for chunk, vector in zip(document.chunks, vectors, strict=True):
                metadata = asdict(chunk)
                del metadata["text"]
                metadata["chunking_fingerprint"] = document.chunking_fingerprint
                nodes.append(
                    TextNode(
                        id_=chunk.chunk_id,
                        text=chunk.text,
                        embedding=list(vector),
                        metadata=metadata,
                        relationships={
                            NodeRelationship.SOURCE: RelatedNodeInfo(node_id=document.document_id)
                        },
                    )
                )
        except Exception:
            raise StorageError(
                "INDEX_INPUT", "Documento o embeddings inválidos/incompatibles."
            ) from None
        if not nodes:
            return ()
        try:
            if self._collection.get(ids=ids, include=["metadatas"])["ids"]:
                raise StorageError("INDEX_DUPLICATE", "IDs ya existentes; usar generación nueva.")
            self._vectors.add(nodes)
        except StorageError:
            raise
        except Exception:
            self._failed = True
            raise StorageError(
                "INDEX_WRITE", "Escritura fallida; descartar generación parcial."
            ) from None
        return tuple(ids)

    def query(self, vector: Sequence[float], top_k: int) -> tuple[tuple[TextNode, float], ...]:
        """Coseno: score = 1 - distancia, mayor es más próximo, NO probabilidad.

        Solo vector precalculado y apertura completa. Evitar query del adaptador:
        contiene fallback legacy y logs de texto. Releer por get_nodes estricto.
        """
        self._ready()
        if self._catalog_only:
            raise StorageError("INDEX_READ_ONLY", "Catálogo no certifica búsqueda semántica.")
        if type(top_k) is not int or not 1 <= top_k <= 20:
            raise StorageError("INDEX_INPUT", "top_k debe ser entero entre 1 y 20.")
        try:
            checked = _float32_vectors((vector,), 1, self.manifest.spec.dimension)[0]
        except Exception:
            raise StorageError("INDEX_INPUT", "Vector inválido o incompatible.") from None
        limit = min(top_k, self.count)
        if limit == 0:
            return ()
        try:
            result = self._collection.query(
                query_embeddings=[list(checked)], n_results=limit, include=["distances"]
            )
            ids, distances = result["ids"], result["distances"]
            if not isinstance(ids, list) or not isinstance(distances, list):
                raise ValueError("Columnas inválidas")
            if len(ids) != 1 or len(distances) != 1:
                raise ValueError("Cantidad de consultas inválida")
            ids, distances = ids[0], distances[0]
            if (
                not isinstance(ids, list)
                or not isinstance(distances, list)
                or len(ids) != limit
                or len(distances) != limit
                or len(set(ids)) != limit
                or any(not isinstance(value, str) or not value for value in ids)
            ):
                raise ValueError("Cardinalidad o IDs inválidos")
            scores = []
            for distance in distances:
                if type(distance) not in (int, float) or not math.isfinite(distance):
                    raise ValueError("Distancia no finita/numérica")
                score = 1.0 - distance
                if not math.isfinite(score):
                    raise ValueError("Score no finito")
                scores.append(score)
            nodes = self.get_nodes(ids)
            return tuple(
                sorted(
                    zip(nodes, scores, strict=True), key=lambda pair: (-pair[1], pair[0].node_id)
                )
            )
        except Exception:
            raise StorageError(
                "INDEX_QUERY", "Consulta inválida o datos corruptos; reindexar."
            ) from None

    def get_nodes(self, ids: Sequence[str]) -> tuple[TextNode, ...]:
        """Recuperación estricta, sin fallback legacy ni consultas por similitud."""
        self._ready()
        if (
            not isinstance(ids, Sequence)
            or isinstance(ids, (str, bytes))
            or any(not isinstance(value, str) or not value for value in ids)
            or len(set(ids)) != len(ids)
        ):
            raise StorageError("INDEX_INPUT", "Se requieren IDs únicos no vacíos.")
        if not ids:
            return ()  # La integración interpretaría [] como recuperar TODO.
        try:
            result = self._collection.get(ids=list(ids), include=["documents", "metadatas"])
            if len(result["ids"]) != len(ids) or len(set(result["ids"])) != len(ids):
                raise ValueError("Cardinalidad o IDs repetidos")
            found = {}
            for node_id, text, metadata in zip(
                result["ids"], result["documents"], result["metadatas"], strict=True
            ):
                if metadata["_node_type"] != "TextNode":
                    raise ValueError("Tipo de nodo inválido")
                node = metadata_dict_to_node(metadata, text=text)
                public = node.metadata.copy()
                if public.pop("chunking_fingerprint") != self.manifest.spec.chunking.fingerprint:
                    raise ValueError("Chunking incompatible")
                chunk = Chunk(text=text, **public)
                numbers = _chunk_coordinates(chunk)
                if (
                    any(type(value) is not int for value in numbers)
                    or chunk.section_index < 0
                    or not 0 <= chunk.start_offset <= chunk.core_start_offset < chunk.end_offset
                    or chunk.end_offset - chunk.start_offset != len(text)
                    or not 1 <= chunk.start_line <= chunk.end_line
                    or chunk.estimated_tokens != len(text.encode("utf-8"))
                    or chunk.estimated_tokens > self.manifest.spec.chunking.max_tokens
                    or not 0 <= chunk.overlap_tokens <= self.manifest.spec.chunking.overlap_tokens
                    or chunk.overlap_tokens
                    != len(text[: chunk.core_start_offset - chunk.start_offset].encode("utf-8"))
                    or not isinstance(chunk.heading, str)
                ):
                    raise ValueError("Coordenadas inválidas")
                if (
                    type(node) is not TextNode
                    or node.node_id != node_id
                    or chunk.chunk_id != node_id
                    or chunk.document_id
                    != "doc_" + sha256(relative_path(chunk.path).encode("utf-8"))
                    or chunk.content_hash != sha256(text.encode("utf-8"))
                    or node.source_node is None
                    or node.source_node.node_id != chunk.document_id
                    or any(metadata.get(key) != value for key, value in node.metadata.items())
                ):
                    raise ValueError("Metadatos inconsistentes")
                found[node_id] = node
            if set(found) != set(ids):
                raise ValueError("IDs ausentes")
            return tuple(found[value] for value in ids)
        except Exception:
            raise StorageError("INDEX_RECORD", "Registro ausente o corrupto; reindexar.") from None

    def close(self) -> None:
        if not self._closed:
            self._client.close()
            self._closed = True

    def __enter__(self) -> Self:
        self._ready()
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
