"""Configurable embedding providers with E5 query/passage prefix handling."""

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Any, Literal, Protocol

from fastapi import status

from business_agent.config import Settings
from business_agent.core.errors import AppError

EmbeddingRole = Literal["query", "passage"]
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class EmbeddingProvider(Protocol):
    """Protocol implemented by local, mock, and future hosted embedding providers."""

    dimension: int

    def embed(self, texts: Sequence[str], *, role: EmbeddingRole) -> list[list[float]]: ...


def format_e5_input(text: str, role: EmbeddingRole, model_name: str) -> str:
    """Apply E5 recommended query/passage prefixes when using an E5 model."""
    if "e5" in model_name.lower():
        prefix = "query: " if role == "query" else "passage: "
        if not text.startswith(prefix):
            return f"{prefix}{text}"
    return text


class SentenceTransformerEmbeddingProvider:
    """Local sentence-transformers embedding provider (lazy-loaded)."""

    def __init__(self, *, model_name: str, dimension: int) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self._model: Any = None

    def _get_model(self) -> Any:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]
            except ImportError as exc:
                raise AppError(
                    code="embedding_dependency_missing",
                    message=(
                        "sentence-transformers is not installed. "
                        "Install optional extra 'embeddings' or set EMBEDDING_PROVIDER=mock."
                    ),
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                ) from exc
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, texts: Sequence[str], *, role: EmbeddingRole) -> list[list[float]]:
        """Encode texts into normalized float vectors."""
        if not texts:
            return []
        formatted = [format_e5_input(t, role, self.model_name) for t in texts]
        model = self._get_model()
        vectors = model.encode(formatted, normalize_embeddings=True)
        return [[float(x) for x in vec] for vec in vectors]


class DeterministicHashEmbeddingProvider:
    """Offline deterministic n-gram/token hashing embedder for unit/integration tests."""

    def __init__(
        self, *, model_name: str = "intfloat/multilingual-e5-base", dimension: int = 768
    ) -> None:
        self.model_name = model_name
        self.dimension = dimension

    def embed(self, texts: Sequence[str], *, role: EmbeddingRole) -> list[list[float]]:
        """Return unit-normalized deterministic vectors preserving lexical similarity."""
        results: list[list[float]] = []
        for raw_text in texts:
            prepared = format_e5_input(raw_text, role, self.model_name)
            vec = [0.0] * self.dimension
            tokens = _TOKEN_RE.findall(prepared.lower())
            # Ignore the synthetic prefix token so query/passage align in hash space
            content_tokens = [t for t in tokens if t not in {"query", "passage"}] or tokens
            for tok in content_tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                bucket = int.from_bytes(digest[:4], "big") % self.dimension
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[bucket] += sign

            norm = math.sqrt(sum(v * v for v in vec))
            if norm > 0.0:
                vec = [v / norm for v in vec]
            results.append(vec)
        return results


def create_embedding_provider(settings: Settings) -> EmbeddingProvider:
    """Instantiate the configured embedding provider."""
    if settings.EMBEDDING_PROVIDER == "local":
        return SentenceTransformerEmbeddingProvider(
            model_name=settings.EMBEDDING_MODEL,
            dimension=settings.EMBEDDING_DIMENSION,
        )
    if settings.EMBEDDING_PROVIDER == "mock":
        return DeterministicHashEmbeddingProvider(
            model_name=settings.EMBEDDING_MODEL,
            dimension=settings.EMBEDDING_DIMENSION,
        )
    raise AppError(
        code="embedding_provider_not_implemented",
        message=f"Embedding provider '{settings.EMBEDDING_PROVIDER}' is not implemented yet",
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
    )
