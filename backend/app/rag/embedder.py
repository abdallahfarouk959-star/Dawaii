"""Embedders. The default HashingEmbedder is deterministic and offline: for tests and local
development only. Production uses SentenceTransformerEmbedder("BAAI/bge-m3") (self-hosted,
so no data leaves the machine). The store records which embedder built the index."""

import zlib
from typing import Protocol

import numpy as np

from ..engines.text_norm import normalize


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> np.ndarray: ...


class HashingEmbedder:
    """Character n-gram feature hashing. Captures spelling/word overlap, NOT meaning."""

    def __init__(self, dim: int = 1024) -> None:
        self.dim = dim
        self.name = f"hash-{dim}"

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for tok in normalize(text).split():
                padded = f"^{tok}$"
                for n in (3, 4):
                    for i in range(max(1, len(padded) - n + 1)):
                        gram = padded[i : i + n].encode("utf-8")
                        h = zlib.crc32(gram)
                        out[row, h % self.dim] += 1.0 if (h >> 31) & 1 else -1.0
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.where(norms == 0, 1.0, norms)


class SentenceTransformerEmbedder:
    """pip install -r requirements-rag.txt  (downloads the model once)."""

    def __init__(self, model_name: str = "BAAI/bge-m3") -> None:
        from sentence_transformers import SentenceTransformer  # lazy: heavy dependency

        self._model = SentenceTransformer(model_name)
        self.name = model_name
        self.dim = int(self._model.get_sentence_embedding_dimension())

    def embed(self, texts: list[str]) -> np.ndarray:
        vecs = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vecs, dtype=np.float32)


def make_embedder(kind: str) -> Embedder:
    if kind == "hash":
        return HashingEmbedder()
    return SentenceTransformerEmbedder(kind if "/" in kind else "BAAI/bge-m3")
