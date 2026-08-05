from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import chromadb

from src.models import Chunk, RetrievalResult


DEFAULT_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_COLLECTION_NAME = "pandora_knowledge"
DEFAULT_PERSIST_DIRECTORY = "chroma_db"


class TextEmbedder(Protocol):
    """Interface used by the vector store."""

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        ...

    def embed_query(self, text: str) -> list[float]:
        ...


class MiniLMEmbedder:
    """Generate normalized embeddings using all-MiniLM-L6-v2."""

    def __init__(self, model_name: str = DEFAULT_MODEL_NAME) -> None:
        # Lazy import avoids loading PyTorch when only running lightweight tests.
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self._model = SentenceTransformer(model_name)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []

        encoder = getattr(
            self._model,
            "encode_document",
            self._model.encode,
        )

        embeddings = encoder(
            list(texts),
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )

        return embeddings.tolist()

    def embed_query(self, text: str) -> list[float]:
        if not text.strip():
            raise ValueError("Query text cannot be empty")

        encoder = getattr(
            self._model,
            "encode_query",
            self._model.encode,
        )

        embedding = encoder(
            text,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )

        return embedding.tolist()


class ChromaVectorStore:
    """Persistent ChromaDB storage for Pandora chunks."""

    def __init__(
        self,
        persist_directory: str | Path = DEFAULT_PERSIST_DIRECTORY,
        collection_name: str = DEFAULT_COLLECTION_NAME,
        embedder: TextEmbedder | None = None,
    ) -> None:
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        self.collection_name = collection_name
        self.embedder = embedder or MiniLMEmbedder()

        self.client = chromadb.PersistentClient(
            path=str(self.persist_directory)
        )

        self.collection = self._get_or_create_collection()

    def _get_or_create_collection(self):
        return self.client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=None,
            configuration={
                "hnsw": {
                    "space": "cosine",
                }
            },
            metadata={
                "description": "Pandora Knowledge Guardian document chunks",
                "embedding_model": getattr(
                    self.embedder,
                    "model_name",
                    "custom",
                ),
            },
        )

    def add_chunks(
        self,
        chunks: Sequence[Chunk],
        batch_size: int = 100,
    ) -> int:
        """Embed and upsert chunks into ChromaDB."""
        if batch_size <= 0:
            raise ValueError("batch_size must be greater than zero")

        if not chunks:
            return 0

        total_added = 0

        for start in range(0, len(chunks), batch_size):
            batch = list(chunks[start : start + batch_size])
            texts = [chunk.text for chunk in batch]
            embeddings = self.embedder.embed_documents(texts)

            if len(embeddings) != len(batch):
                raise ValueError(
                    "Embedding count does not match chunk count"
                )

            metadatas: list[dict[str, str]] = []

            for chunk in batch:
                metadata = {
                    str(key): str(value)
                    for key, value in chunk.metadata.items()
                    if value is not None
                }

                metadata["document_id"] = chunk.document_id
                metadatas.append(metadata)

            # Upsert makes indexing repeatable: existing chunk IDs are updated
            # rather than duplicated.
            self.collection.upsert(
                ids=[chunk.id for chunk in batch],
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
            )

            total_added += len(batch)

        return total_added
    
    def index(self, chunks: Sequence[Chunk]) -> None:
        """Replace the collection with the supplied chunks."""
        self.clear()
        self.add_chunks(chunks)

    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        """Return the most semantically relevant chunks."""
        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")

        collection_count = self.collection.count()

        if collection_count == 0:
            return []

        query_embedding = self.embedder.embed_query(query)

        raw_results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, collection_count),
            include=["documents", "metadatas", "distances"],
        )

        ids = (raw_results.get("ids") or [[]])[0]
        documents = (raw_results.get("documents") or [[]])[0]
        metadatas = (raw_results.get("metadatas") or [[]])[0]
        distances = (raw_results.get("distances") or [[]])[0]

        results: list[RetrievalResult] = []

        for chunk_id, text, raw_metadata, distance in zip(
            ids,
            documents,
            metadatas,
            distances,
        ):
            if text is None:
                continue

            metadata = {
                str(key): str(value)
                for key, value in (raw_metadata or {}).items()
            }

            document_id = metadata.get(
                "document_id",
                metadata.get("document_name", "unknown"),
            )

            chunk = Chunk(
                id=str(chunk_id),
                document_id=document_id,
                text=text,
                metadata=metadata,
            )

            # For cosine distance:
            # similarity = 1 - distance.
            score = max(
                0.0,
                min(1.0, 1.0 - float(distance)),
            )

            results.append(
                RetrievalResult(
                    chunk=chunk,
                    score=score,
                )
            )

        return results

    def count(self) -> int:
        return self.collection.count()

    def clear(self) -> None:
        """Delete and recreate this collection."""
        self.client.delete_collection(self.collection_name)
        self.collection = self._get_or_create_collection()

class InMemoryVectorStore:
    """
    Legacy in-memory store retained for compatibility with the original
    HybridRetriever and its tests.

    The competition pipeline should use ChromaVectorStore.
    """

    def __init__(self) -> None:
        self._chunks: dict[str, Chunk] = {}

    @staticmethod
    def _tokenize(text: str) -> Counter[str]:
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        return Counter(tokens)

    @staticmethod
    def _cosine_similarity(
        first: Counter[str],
        second: Counter[str],
    ) -> float:
        if not first or not second:
            return 0.0

        shared_terms = set(first) & set(second)

        dot_product = sum(
            first[term] * second[term]
            for term in shared_terms
        )

        first_norm = math.sqrt(
            sum(value * value for value in first.values())
        )
        second_norm = math.sqrt(
            sum(value * value for value in second.values())
        )

        if first_norm == 0 or second_norm == 0:
            return 0.0

        return dot_product / (first_norm * second_norm)

    def add_chunks(self, chunks: Sequence[Chunk]) -> int:
        """Store chunks by ID, replacing existing chunks."""
        for chunk in chunks:
            self._chunks[chunk.id] = chunk

        return len(chunks)

    def add(self, chunks: Sequence[Chunk]) -> int:
        """Compatibility alias used by older scaffold code."""
        return self.add_chunks(chunks)

    def index(self, chunks: Sequence[Chunk]) -> None:
        """Replace the legacy in-memory index with supplied chunks."""
        self._chunks = {
            chunk.id: chunk
            for chunk in chunks
        }

    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")

        query_tokens = self._tokenize(query)
        results: list[RetrievalResult] = []

        for chunk in self._chunks.values():
            score = self._cosine_similarity(
                query_tokens,
                self._tokenize(chunk.text),
            )

            results.append(
                RetrievalResult(
                    chunk=chunk,
                    score=score,
                )
            )

        results.sort(key=lambda result: result.score, reverse=True)
        return results[:top_k]

    def count(self) -> int:
        return len(self._chunks)

    def clear(self) -> None:
        self._chunks.clear()