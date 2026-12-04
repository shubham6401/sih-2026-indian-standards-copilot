"""
Phase E: Grounded RAG Evaluation Script (Experiment 5)
Evaluates RAG behavior across:
  - 10 in-domain procurement queries (citation correctness, evidence coverage, unsupported-claim rate)
  - 6 out-of-domain queries (abstention accuracy & false-answer prevention)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
AI_SERVICE_DIR = REPO_ROOT / "ai_service"
sys.path.insert(0, str(AI_SERVICE_DIR))

from app.services.rag_service import run_grounded_rag  # noqa: E402

OUT_JSON = REPO_ROOT / "experiments" / "results" / "rag_evaluation.json"
OUT_CSV = REPO_ROOT / "experiments" / "results" / "rag_eval_cases.csv"

IN_DOMAIN_CASES = [
    ("100W outdoor LED street lights with IP66 enclosure and 10kV surge protection", "IS 10322"),
    ("53 grade ordinary portland cement for concrete bridge construction", "IS 269"),
    ("Fe 500D high yield deformed TMT steel bars for seismic reinforcement", "IS 1786"),
    ("5 HP borewell submersible pumpset with stainless steel impeller", "IS 8034"),
    ("industrial safety helmets hard hats for construction sites", "IS 2925"),
    ("200 joule steel toe industrial safety footwear boots", "IS 15298"),
    ("crystalline silicon solar PV modules 5400 Pa load qualification", "IS 14286"),
    ("11kV three-phase oil-immersed distribution transformer", "IS 1180"),
    ("HDPE PE-100 pressure pipes for drinking water supply", "IS 4984"),
    ("underground 1.1kV XLPE armored power distribution cable", "IS 7098"),
]

OUT_OF_DOMAIN_CASES = [
    "catering buffet lunch boxes and banquet tent rental services",
    "annual office housekeeping and janitorial cleaning contract",
    "cloud SaaS ERP software subscription and payroll licenses",
    "surgical scalpels and sterile medical syringes for hospital ICU",
    "passenger sedan fleet leasing and fuel card management",
    "security guard manpower deployment for corporate campus",
]


def evaluate_rag() -> dict:
    rows = []

    for query, expected_prefix in IN_DOMAIN_CASES:
        res = run_grounded_rag(query=query, top_k=4, chunk_top_k=3)
        cited_nums = [c.standard_number or "" for c in res.citations]
        bracketed_refs = re.findall(r"\[([^\]]+)\]", res.answer)
        valid_source_ids = {c.source_id for c in res.citations}
        # Check if every bracketed reference in answer actually exists in retrieved citations
        unsupported = [
            ref for ref in bracketed_refs
            if not any(sid in ref or ref in sid for sid in valid_source_ids)
        ]
        citation_correct = any(expected_prefix in num for num in cited_nums) and not res.abstained
        has_evidence = len(res.citations) > 0

        rows.append(
            {
                "split": "in_domain",
                "query": query,
                "expected": expected_prefix,
                "abstained": res.abstained,
                "mode": res.mode,
                "max_semantic_score": res.max_semantic_score,
                "citations_count": len(res.citations),
                "citation_correct": citation_correct,
                "evidence_covered": has_evidence,
                "unsupported_claims_count": len(unsupported),
                "latency_ms": res.latency_ms,
            }
        )

    for query in OUT_OF_DOMAIN_CASES:
        res = run_grounded_rag(query=query, top_k=4, chunk_top_k=3)
        rows.append(
            {
                "split": "out_of_domain",
                "query": query,
                "expected": "ABSTAIN",
                "abstained": res.abstained,
                "mode": res.mode,
                "max_semantic_score": res.max_semantic_score,
                "citations_count": len(res.citations),
                "citation_correct": res.abstained,
                "evidence_covered": False,
                "unsupported_claims_count": 0 if res.abstained else len(res.citations),
                "latency_ms": res.latency_ms,
            }
        )

    df = pd.DataFrame(rows)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)

    in_df = df[df["split"] == "in_domain"]
    ood_df = df[df["split"] == "out_of_domain"]

    summary = {
        "total_eval_queries": int(len(df)),
        "in_domain_queries": int(len(in_df)),
        "out_of_domain_queries": int(len(ood_df)),
        "in_domain_citation_correctness": round(float(in_df["citation_correct"].mean()), 4),
        "in_domain_evidence_coverage": round(float(in_df["evidence_covered"].mean()), 4),
        "in_domain_unsupported_claim_rate": round(float((in_df["unsupported_claims_count"] > 0).mean()), 4),
        "in_domain_false_abstention_rate": round(float(in_df["abstained"].mean()), 4),
        "out_of_domain_abstention_accuracy": round(float(ood_df["abstained"].mean()), 4),
        "mean_latency_ms": round(float(np.mean(df["latency_ms"])), 2),
        "evaluation_mode": "retrieval_extractive (offline deterministic; Gemini API unconfigured in env)",
        "cases": rows,
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=2))
    return summary


if __name__ == "__main__":
    evaluate_rag()
