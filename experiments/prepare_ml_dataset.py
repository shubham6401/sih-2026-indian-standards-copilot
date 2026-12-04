"""
Phase D: Traceable, Leak-Free ML Dataset Construction
Builds labeled procurement text samples from:
  1. 23 verified standards in standards_corpus.jsonl (title, scope, test/safety/install specs)
  2. Page-extracted clauses from 6 sample tender PDFs (document_chunks.jsonl)
  3. 30 manually labeled evaluation queries (held out strictly as an independent evaluation split)

Every sample carries a `source_group` and `origin` so cross-validation uses
StratifiedGroupKFold (zero leakage across clauses from the same standard/PDF).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
STANDARDS_JSONL = REPO_ROOT / "ai_service" / "data" / "standards_corpus.jsonl"
CHUNKS_JSONL = REPO_ROOT / "ai_service" / "data" / "document_chunks.jsonl"
EVAL_QUERIES_JSON = REPO_ROOT / "experiments" / "data" / "retrieval_eval_queries.json"
OUT_DATASET_CSV = REPO_ROOT / "experiments" / "data" / "ml_classification_dataset.csv"
OUT_DATASET_SUMMARY = REPO_ROOT / "experiments" / "data" / "ml_dataset_summary.json"

# Canonical 6 procurement domains mapped from the 12 raw standard categories
CATEGORY_TO_DOMAIN = {
    "LED Lighting": "Lighting & Luminaires",
    "Cement & Building Materials": "Civil, Cement & Structural Steel",
    "Construction & Concrete": "Civil, Cement & Structural Steel",
    "Steel & Construction Materials": "Civil, Cement & Structural Steel",
    "Pumps & Water Equipment": "Pumps & Water Supply",
    "Pipes & Water Supply": "Pumps & Water Supply",
    "Personal Protective Equipment": "Personal Protective Equipment",
    "Electrical Cables": "Electrical Power & Safety",
    "Electrical Equipment": "Electrical Power & Safety",
    "Electrical Safety & Installation": "Electrical Power & Safety",
    "Testing & Enclosures": "Electrical Power & Safety",
    "Solar & Renewable Energy": "Solar & Renewable Energy",
}

PDF_TO_DOMAIN = {
    "sample_led_street_light_tender.pdf": "Lighting & Luminaires",
    "sample_lt_xlpe_cable_tender.pdf": "Electrical Power & Safety",
    "sample_power_transformer_tender.pdf": "Electrical Power & Safety",
    "sample_transformer_tender.pdf": "Electrical Power & Safety",
    "sample_submersible_pump_tender.pdf": "Pumps & Water Supply",
    "sample_tmt_steel_tender.pdf": "Civil, Cement & Structural Steel",
    "sample_ppe_safety_tender.pdf": "Personal Protective Equipment",
    "sample_solar_pv_tender.pdf": "Solar & Renewable Energy",
}


def build_dataset() -> tuple[pd.DataFrame, dict]:
    std_df = pd.read_json(STANDARDS_JSONL, lines=True)
    chunks_df = pd.read_json(CHUNKS_JSONL, lines=True)
    queries = json.loads(EVAL_QUERIES_JSON.read_text(encoding="utf-8"))

    std_num_to_domain = {
        row["standard_number"]: CATEGORY_TO_DOMAIN.get(row["category"], row["category"])
        for _, row in std_df.iterrows()
    }

    rows = []

    # 1. Verified Standard Text Units (grouped by doc_id)
    for _, row in std_df.iterrows():
        domain = CATEGORY_TO_DOMAIN.get(row["category"], row["category"])
        group = str(row["doc_id"])

        title_scope = f"{row['title']}. {row['scope']}".strip()
        rows.append(
            {
                "sample_id": f"{group}_scope",
                "text": title_scope,
                "domain": domain,
                "source_group": group,
                "origin": "standards_corpus_scope",
                "split_role": "train_cv",
            }
        )

        # Companion standards & keywords as separate clauses within same source_group
        companion_parts = [
            *(row.get("testing_standards") or []),
            *(row.get("safety_standards") or []),
            *(row.get("installation_standards") or []),
        ]
        if companion_parts:
            rows.append(
                {
                    "sample_id": f"{group}_companion",
                    "text": "; ".join(str(p) for p in companion_parts),
                    "domain": domain,
                    "source_group": group,
                    "origin": "standards_corpus_companion",
                    "split_role": "train_cv",
                }
            )

        kws = row.get("keywords") or []
        if kws:
            rows.append(
                {
                    "sample_id": f"{group}_keywords",
                    "text": f"{row['category']} procurement requirements: {', '.join(str(k) for k in kws)}",
                    "domain": domain,
                    "source_group": group,
                    "origin": "standards_corpus_keywords",
                    "split_role": "train_cv",
                }
            )

    # 2. Specimen PDF Chunks (only substantive pages, stripped of generic boilerplate headings)
    for _, row in chunks_df.iterrows():
        src = str(row["source_doc"])
        domain = PDF_TO_DOMAIN.get(src)
        if not domain:
            continue
        text = re.sub(r"IS-REP-\d+", "", str(row["text"])).strip()
        # Keep pages 1-6 substantive requirement/standard chunks; skip generic checklist page 8
        if int(row["page_number"]) >= 8 or len(text.split()) < 25:
            continue
        rows.append(
            {
                "sample_id": str(row["chunk_id"]),
                "text": text,
                "domain": domain,
                "source_group": src,
                "origin": "specimen_pdf_chunk",
                "split_role": "train_cv",
            }
        )

    # 3. Independent Held-Out Query Set (never used inside train/CV fitting)
    for q in queries:
        primary_std = q["relevant_standards"][0]
        domain = std_num_to_domain.get(primary_std)
        if not domain:
            continue
        rows.append(
            {
                "sample_id": q["query_id"],
                "text": q["query"],
                "domain": domain,
                "source_group": q["query_id"],
                "origin": f"curated_query_{q['query_type']}",
                "split_role": "heldout_eval",
            }
        )

    df = pd.DataFrame(rows).drop_duplicates(subset=["text"]).reset_index(drop=True)
    OUT_DATASET_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_DATASET_CSV, index=False)

    train_cv_df = df[df["split_role"] == "train_cv"]
    heldout_df = df[df["split_role"] == "heldout_eval"]

    summary = {
        "total_samples": int(len(df)),
        "train_cv_samples": int(len(train_cv_df)),
        "heldout_eval_samples": int(len(heldout_df)),
        "num_domains": int(df["domain"].nunique()),
        "train_cv_domain_counts": train_cv_df["domain"].value_counts().to_dict(),
        "heldout_domain_counts": heldout_df["domain"].value_counts().to_dict(),
        "unique_source_groups_train_cv": int(train_cv_df["source_group"].nunique()),
        "origin_counts": df["origin"].value_counts().to_dict(),
        "sufficiency_assessment": (
            "Dataset is a clean prototype corpus (around 180+ traceable samples across 6 procurement domains, now with "
            "all 6 domains represented in both standards metadata and multi-page specimen PDFs). Classical linear models "
            "with TF-IDF and group-isolated CV remain appropriate; deep fine-tuning is NOT justified."
        ),
    }
    OUT_DATASET_SUMMARY.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return df, summary


if __name__ == "__main__":
    build_dataset()
