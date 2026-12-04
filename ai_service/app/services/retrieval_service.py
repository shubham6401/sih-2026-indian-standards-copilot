"""
Phase C: Hybrid Semantic & Lexical Retrieval Engine
Combines Scikit-learn TF-IDF, Sentence Transformers embeddings, and FAISS IndexFlatIP
with metadata/version filtering and passage-level evidence retrieval.
"""

from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path
from typing import Any

import faiss
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.schemas.retrieval import (
    ChunkEvidenceResult,
    RetrievalFilters,
    RetrievalResponse,
    StandardSearchResult,
)

AI_SERVICE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = AI_SERVICE_DIR / "data"
STANDARDS_CORPUS_PATH = DATA_DIR / "standards_corpus.jsonl"
CHUNKS_CORPUS_PATH = DATA_DIR / "document_chunks.jsonl"
FAISS_DIR = DATA_DIR / "faiss"

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class HybridStandardsRetriever:
    """Thread-safe hybrid retriever managing TF-IDF + FAISS dense indices."""

    def __init__(self, model_name: str = DEFAULT_EMBEDDING_MODEL) -> None:
        self.model_name = model_name
        self._lock = threading.Lock()
        self._initialized = False

        self.standards_df: pd.DataFrame = pd.DataFrame()
        self.chunks_df: pd.DataFrame = pd.DataFrame()

        self.tfidf_vectorizer: TfidfVectorizer | None = None
        self.standards_tfidf_matrix = None
        self.chunks_tfidf_matrix = None

        self.embedder: SentenceTransformer | None = None
        self.standards_faiss_index: faiss.IndexFlatIP | None = None
        self.chunks_faiss_index: faiss.IndexFlatIP | None = None
        self.standards_embeddings: np.ndarray | None = None
        self.chunks_embeddings: np.ndarray | None = None

    def ensure_loaded(self) -> None:
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return
            self._load_and_index()
            self._initialized = True

    def _load_and_index(self) -> None:
        if not STANDARDS_CORPUS_PATH.exists():
            raise FileNotFoundError(
                f"Standards corpus not found at {STANDARDS_CORPUS_PATH}. Run experiments/prepare_corpus.py first."
            )

        self.standards_df = pd.read_json(STANDARDS_CORPUS_PATH, lines=True)
        if CHUNKS_CORPUS_PATH.exists():
            self.chunks_df = pd.read_json(CHUNKS_CORPUS_PATH, lines=True)
        else:
            self.chunks_df = pd.DataFrame(
                columns=["chunk_id", "source_doc", "page_number", "extraction_method", "text", "word_count"]
            )

        # 1. Fit TF-IDF sparse index
        self.tfidf_vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            lowercase=True,
            sublinear_tf=True,
        )
        std_texts = self.standards_df["search_text"].fillna("").tolist()
        self.standards_tfidf_matrix = self.tfidf_vectorizer.fit_transform(std_texts)

        if not self.chunks_df.empty:
            chunk_texts = self.chunks_df["text"].fillna("").tolist()
            self.chunks_tfidf_matrix = self.tfidf_vectorizer.transform(chunk_texts)

        # 2. Load Sentence Transformer and build/load L2-normalized FAISS IndexFlatIP
        self.embedder = SentenceTransformer(self.model_name)
        std_embs = self.embedder.encode(
            std_texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).astype("float32")
        self.standards_embeddings = std_embs

        dim = std_embs.shape[1]
        self.standards_faiss_index = faiss.IndexFlatIP(dim)
        self.standards_faiss_index.add(std_embs)

        FAISS_DIR.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.standards_faiss_index, str(FAISS_DIR / "standards.index"))

        if not self.chunks_df.empty:
            chunk_texts = self.chunks_df["text"].fillna("").tolist()
            chunk_embs = self.embedder.encode(
                chunk_texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            ).astype("float32")
            self.chunks_embeddings = chunk_embs
            self.chunks_faiss_index = faiss.IndexFlatIP(dim)
            self.chunks_faiss_index.add(chunk_embs)
            faiss.write_index(self.chunks_faiss_index, str(FAISS_DIR / "chunks.index"))

    def get_status(self) -> dict[str, Any]:
        return {
            "initialized": self._initialized,
            "embedding_model": self.model_name,
            "faiss_available": True,
            "indexed_standards_count": int(len(self.standards_df)) if self._initialized else 0,
            "indexed_chunks_count": int(len(self.chunks_df)) if self._initialized else 0,
        }

    def _compute_keyword_scores(self, query: str) -> tuple[np.ndarray, list[list[str]]]:
        tokens = [t for t in re.split(r"[\s,.;:/()\-]+", query.lower()) if len(t) > 2]
        scores = np.zeros(len(self.standards_df), dtype="float32")
        matched_lists: list[list[str]] = []

        for idx, row in self.standards_df.iterrows():
            kws = [str(k).lower() for k in (row.get("keywords") or [])]
            std_blob = f"{row['standard_number']} {row['title']} {row['scope']} {row['category']}".lower()
            hits = 0.0
            matched: list[str] = []
            for tok in tokens:
                if any(tok in kw or kw in tok for kw in kws):
                    hits += 8.0
                    matched.append(tok)
                elif tok in std_blob:
                    hits += 4.0
                    matched.append(tok)
            scores[idx] = min(hits, 100.0) / 100.0
            matched_lists.append(list(dict.fromkeys(matched))[:8])
        return scores, matched_lists

    def _compute_tfidf_scores(self, query: str) -> np.ndarray:
        q_vec = self.tfidf_vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self.standards_tfidf_matrix).flatten()
        return np.clip(sims, 0.0, 1.0).astype("float32")

    def _compute_semantic_scores(self, query: str) -> np.ndarray:
        q_emb = self.embedder.encode(
            [query],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).astype("float32")
        # Use FAISS IndexFlatIP over full corpus so scores align per row index for fusion & filtering
        scores_arr, indices_arr = self.standards_faiss_index.search(q_emb, len(self.standards_df))
        out = np.zeros(len(self.standards_df), dtype="float32")
        for score, idx in zip(scores_arr[0], indices_arr[0]):
            if idx >= 0:
                out[idx] = float(max(0.0, score))
        return out

    @staticmethod
    def _minmax_normalize(arr: np.ndarray) -> np.ndarray:
        if arr.size == 0:
            return arr
        hi = float(arr.max())
        lo = float(arr.min())
        if hi - lo < 1e-8:
            return np.zeros_like(arr) if hi <= 0 else np.ones_like(arr)
        return (arr - lo) / (hi - lo)

    def _apply_filters(self, filters: RetrievalFilters | None) -> np.ndarray:
        mask = np.ones(len(self.standards_df), dtype=bool)
        if not filters:
            return mask

        if filters.category and filters.category.lower() != "all":
            cat_l = filters.category.lower()
            mask &= self.standards_df["category"].str.lower().str.contains(re.escape(cat_l), na=False).to_numpy()

        if filters.status and filters.status.lower() != "all":
            mask &= (self.standards_df["status"].str.lower() == filters.status.lower()).to_numpy()

        if filters.exclude_superseded:
            mask &= (~self.standards_df["status"].isin(["Superseded", "Withdrawn"])).to_numpy()

        if filters.qco_only:
            mask &= self.standards_df["qco_mandatory"].astype(bool).to_numpy()

        if filters.min_year is not None:
            mask &= (self.standards_df["publication_year"].astype(int) >= int(filters.min_year)).to_numpy()

        return mask

    def search_chunks(self, query: str, top_k: int = 3) -> list[ChunkEvidenceResult]:
        self.ensure_loaded()
        if self.chunks_faiss_index is None or self.chunks_df.empty:
            return []

        q_emb = self.embedder.encode(
            [query],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).astype("float32")
        k = min(top_k, len(self.chunks_df))
        scores, indices = self.chunks_faiss_index.search(q_emb, k)
        results: list[ChunkEvidenceResult] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            row = self.chunks_df.iloc[int(idx)]
            results.append(
                ChunkEvidenceResult(
                    chunk_id=str(row["chunk_id"]),
                    source_doc=str(row["source_doc"]),
                    page_number=int(row["page_number"]),
                    extraction_method=str(row["extraction_method"]),
                    text=str(row["text"]),
                    similarity_score=round(float(max(0.0, score)), 4),
                )
            )
        return results

    def search(
        self,
        query: str,
        top_k: int = 5,
        mode: str = "hybrid",
        alpha: float = 0.65,
        filters: RetrievalFilters | None = None,
        include_chunks: bool = True,
        chunk_top_k: int = 3,
    ) -> RetrievalResponse:
        t0 = time.perf_counter()
        self.ensure_loaded()

        kw_scores, matched_kws = self._compute_keyword_scores(query)
        tfidf_scores = self._compute_tfidf_scores(query)
        sem_scores = self._compute_semantic_scores(query)

        # Normalize sparse + semantic before fusion so neither scale dominates arbitrarily
        sem_norm = self._minmax_normalize(sem_scores)
        tfidf_norm = self._minmax_normalize(tfidf_scores)
        hybrid_scores = alpha * sem_norm + (1.0 - alpha) * tfidf_norm

        # Preserve raw cosine semantic signal when query matches strongly
        if mode == "keyword":
            primary_scores = kw_scores
        elif mode == "tfidf":
            primary_scores = tfidf_scores
        elif mode == "semantic":
            primary_scores = sem_scores
        else:
            primary_scores = hybrid_scores

        mask = self._apply_filters(filters)
        candidate_indices = np.where(mask)[0]
        sorted_indices = candidate_indices[np.argsort(-primary_scores[candidate_indices])]

        results: list[StandardSearchResult] = []
        for idx in sorted_indices[:top_k]:
            i = int(idx)
            row = self.standards_df.iloc[i]
            results.append(
                StandardSearchResult(
                    doc_id=str(row["doc_id"]),
                    standard_number=str(row["standard_number"]),
                    title=str(row["title"]),
                    scope=str(row["scope"]),
                    category=str(row["category"]),
                    industry=str(row["industry"]),
                    edition=str(row["edition"]),
                    publication_year=int(row["publication_year"]),
                    status=str(row["status"]),
                    supersedes=str(row["supersedes"]),
                    qco_mandatory=bool(row["qco_mandatory"]),
                    certification_scheme=str(row["certification_scheme"]),
                    score=round(float(primary_scores[i]), 4),
                    keyword_score=round(float(kw_scores[i]), 4),
                    tfidf_score=round(float(tfidf_scores[i]), 4),
                    semantic_score=round(float(sem_scores[i]), 4),
                    hybrid_score=round(float(hybrid_scores[i]), 4),
                    matched_keywords=matched_kws[i],
                    retrieval_method=mode,
                )
            )

        evidence_chunks = self.search_chunks(query, top_k=chunk_top_k) if include_chunks else []
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return RetrievalResponse(
            success=True,
            query=query,
            mode=mode,
            embedding_model=self.model_name,
            faiss_enabled=True,
            total_indexed_standards=int(len(self.standards_df)),
            total_indexed_chunks=int(len(self.chunks_df)),
            latency_ms=latency_ms,
            results=results,
            evidence_chunks=evidence_chunks,
        )


retriever = HybridStandardsRetriever()
