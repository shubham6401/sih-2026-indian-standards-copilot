"""
Phase C Reproducible Retrieval Evaluation (Experiment 1 & 2)
Compares:
  1. Keyword Overlap (mirrors legacy Node heuristic)
  2. TF-IDF Cosine (Scikit-learn sparse baseline)
  3. Dense Semantic (Sentence Transformers + FAISS IndexFlatIP)
  4. Hybrid Fusion (Normalized Semantic + TF-IDF)
Reports Precision@1, Precision@3, Recall@3, Recall@5, MRR, NDCG@5, and Latency (ms)
overall and segmented by query_type (direct vs paraphrase).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
AI_SERVICE_DIR = REPO_ROOT / "ai_service"
sys.path.insert(0, str(AI_SERVICE_DIR))

from app.services.retrieval_service import retriever  # noqa: E402

QUERIES_PATH = REPO_ROOT / "experiments" / "data" / "retrieval_eval_queries.json"
OUT_JSON = REPO_ROOT / "experiments" / "results" / "retrieval_benchmark.json"
OUT_CSV = REPO_ROOT / "experiments" / "results" / "retrieval_benchmark.csv"
OUT_PER_QUERY_CSV = REPO_ROOT / "experiments" / "results" / "retrieval_per_query.csv"
OUT_PNG = REPO_ROOT / "experiments" / "results" / "retrieval_comparison.png"


def precision_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    top = ranked[:k]
    if not top:
        return 0.0
    return sum(1 for item in top if item in relevant) / len(top)


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    top = ranked[:k]
    return sum(1 for item in top if item in relevant) / len(relevant)


def mrr_score(ranked: list[str], relevant: set[str]) -> float:
    for idx, item in enumerate(ranked, start=1):
        if item in relevant:
            return 1.0 / idx
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    dcg = 0.0
    for idx, item in enumerate(ranked[:k], start=1):
        if item in relevant:
            dcg += 1.0 / math.log2(idx + 1)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return (dcg / idcg) if idcg > 0 else 0.0


def evaluate() -> dict:
    retriever.ensure_loaded()
    queries = json.loads(QUERIES_PATH.read_text(encoding="utf-8"))
    modes = ["keyword", "tfidf", "semantic", "hybrid"]

    per_query_rows = []
    for mode in modes:
        for q in queries:
            res = retriever.search(
                query=q["query"],
                top_k=10,
                mode=mode,
                include_chunks=False,
            )
            ranked = [r.standard_number for r in res.results]
            rel_set = set(q["relevant_standards"])

            per_query_rows.append(
                {
                    "mode": mode,
                    "query_id": q["query_id"],
                    "query_type": q["query_type"],
                    "top1_pred": ranked[0] if ranked else None,
                    "expected": "; ".join(q["relevant_standards"]),
                    "p_at_1": precision_at_k(ranked, rel_set, 1),
                    "p_at_3": precision_at_k(ranked, rel_set, 3),
                    "recall_at_3": recall_at_k(ranked, rel_set, 3),
                    "recall_at_5": recall_at_k(ranked, rel_set, 5),
                    "mrr": mrr_score(ranked, rel_set),
                    "ndcg_at_5": ndcg_at_k(ranked, rel_set, 5),
                    "latency_ms": res.latency_ms,
                }
            )

    df = pd.DataFrame(per_query_rows)
    OUT_PER_QUERY_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_PER_QUERY_CSV, index=False)

    summary_rows = []
    for mode in modes:
        sub = df[df["mode"] == mode]
        sub_paraphrase = sub[sub["query_type"] == "paraphrase"]
        sub_direct = sub[sub["query_type"] == "direct"]
        summary_rows.append(
            {
                "mode": mode,
                "num_queries": int(len(sub)),
                "precision_at_1": float(np.round(sub["p_at_1"].mean(), 4)),
                "precision_at_3": float(np.round(sub["p_at_3"].mean(), 4)),
                "recall_at_3": float(np.round(sub["recall_at_3"].mean(), 4)),
                "recall_at_5": float(np.round(sub["recall_at_5"].mean(), 4)),
                "mrr": float(np.round(sub["mrr"].mean(), 4)),
                "ndcg_at_5": float(np.round(sub["ndcg_at_5"].mean(), 4)),
                "paraphrase_mrr": float(np.round(sub_paraphrase["mrr"].mean(), 4)),
                "direct_mrr": float(np.round(sub_direct["mrr"].mean(), 4)),
                "mean_latency_ms": float(np.round(sub["latency_ms"].mean(), 2)),
            }
        )

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(OUT_CSV, index=False)

    payload = {
        "dataset": {
            "corpus_standards": int(len(retriever.standards_df)),
            "document_chunks": int(len(retriever.chunks_df)),
            "eval_queries": int(len(queries)),
            "direct_queries": int(sum(1 for q in queries if q["query_type"] == "direct")),
            "paraphrase_queries": int(sum(1 for q in queries if q["query_type"] == "paraphrase")),
            "embedding_model": retriever.model_name,
            "hybrid_alpha": 0.65,
        },
        "results": summary_rows,
        "limitations": [
            "Evaluation corpus contains 23 curated BIS standards and 24 manually labeled queries; metrics reflect relative retrieval behavior on this small prototype corpus rather than national BIS-wide generalization.",
            "No cross-encoder reranker was run in this script to keep CPU inference latency sub-50ms."
        ],
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Plot comparison chart
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = np.arange(len(summary_rows))
    width = 0.22
    ax.bar(x - width, [r["precision_at_1"] for r in summary_rows], width, label="Precision@1", color="#1e3a8a")
    ax.bar(x, [r["mrr"] for r in summary_rows], width, label="MRR", color="#059669")
    ax.bar(x + width, [r["ndcg_at_5"] for r in summary_rows], width, label="NDCG@5", color="#d97706")
    ax.bar(x + 2 * width, [r["paraphrase_mrr"] for r in summary_rows], width, label="Paraphrase MRR", color="#7c3aed")

    ax.set_xticks(x + width / 2)
    ax.set_xticklabels([r["mode"].upper() for r in summary_rows], fontsize=10, fontweight="bold")
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Score (0.0 – 1.0)")
    ax.set_title("Indian Standards Retrieval Benchmark (24 Queries, 23 Curated BIS Standards)")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(loc="lower right", frameon=True)
    plt.tight_layout()
    plt.savefig(OUT_PNG, dpi=160)
    plt.close(fig)

    print(summary_df.to_string(index=False))
    return payload


if __name__ == "__main__":
    evaluate()
