"""
In-process vector store using TF-IDF + cosine similarity.

This is a REAL, working retrieval index (not a mock) -- it just uses TF-IDF
vectors instead of neural embeddings, because this sandbox has no internet
access to download an embedding model or run a Qdrant server. The interface
(`add`, `search`) is intentionally identical to what a Qdrant/pgvector-backed
store would expose, so swapping in a real embedding model is a drop-in change:

    from sentence_transformers import SentenceTransformer
    from qdrant_client import QdrantClient
    # replace TfidfVectorizer with model.encode(...), replace this class's
    # internals with client.upsert(...) / client.search(...) -- same call sites.
"""
from dataclasses import dataclass
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

from .pdf_ingest import Chunk


@dataclass
class SearchResult:
    chunk: Chunk
    score: float


class VectorStore:
    def __init__(self):
        self.chunks: list[Chunk] = []
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix = None

    def add(self, chunks: list[Chunk]):
        self.chunks.extend(chunks)
        self._reindex()

    def remove_doc(self, doc_id: str):
        self.chunks = [c for c in self.chunks if c.doc_id != doc_id]
        self._reindex()

    def _reindex(self):
        if not self.chunks:
            self.vectorizer = None
            self.matrix = None
            return
        self.vectorizer = TfidfVectorizer(stop_words="english", max_features=20000)
        self.matrix = self.vectorizer.fit_transform([c.text for c in self.chunks])

    def search(self, query: str, top_k: int = 5) -> list[SearchResult]:
        if not self.chunks or self.vectorizer is None:
            return []
        q_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self.matrix)[0]
        top_idx = np.argsort(sims)[::-1][:top_k]
        return [
            SearchResult(chunk=self.chunks[i], score=float(sims[i]))
            for i in top_idx
            if sims[i] > 0.02
        ]

    def stats(self):
        doc_ids = {c.doc_id for c in self.chunks}
        return {"documents": len(doc_ids), "chunks": len(self.chunks)}


# module-level singleton store shared across requests
store = VectorStore()
