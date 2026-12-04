"""
Reproducible Corpus Preparation & Feature Summary Pipeline (Phase C)
Reads verified standards metadata (ai_service/data/standards_raw.json) and
page-indexed tender specimen PDFs (client/public/sample_tenders/*.pdf),
normalizes text using Pandas & NumPy, builds chunked passage records,
and writes clean JSONL artifacts + statistical summary.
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

from app.services.pdf_extractor import extract_pdf_pages  # noqa: E402

RAW_STANDARDS_PATH = AI_SERVICE_DIR / "data" / "standards_raw.json"
SAMPLE_TENDERS_DIR = REPO_ROOT / "client" / "public" / "sample_tenders"

OUT_STANDARDS_JSONL = AI_SERVICE_DIR / "data" / "standards_corpus.jsonl"
OUT_CHUNKS_JSONL = AI_SERVICE_DIR / "data" / "document_chunks.jsonl"
OUT_STATS_JSON = REPO_ROOT / "experiments" / "data" / "corpus_stats.json"


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def build_standards_dataframe(raw_path: Path = RAW_STANDARDS_PATH) -> pd.DataFrame:
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    rows = []
    for idx, item in enumerate(raw):
        cert = item.get("certification") or {}
        amendments = item.get("amendments") or []
        norm_refs = item.get("normativeReferences") or []
        testing = item.get("testingStandards") or []
        safety = item.get("safetyStandards") or []
        install = item.get("installationStandards") or []
        keywords = item.get("keywords") or []

        amendment_text = " ".join(
            f"{a.get('amendmentNumber', '')} {a.get('description', '')}" for a in amendments
        )
        rich_text = " ".join(
            filter(
                None,
                [
                    item.get("standardNumber", ""),
                    item.get("title", ""),
                    item.get("category", ""),
                    item.get("industry", ""),
                    item.get("scope", ""),
                    " ".join(keywords),
                    " ".join(testing),
                    " ".join(safety),
                    " ".join(install),
                    " ".join(norm_refs),
                    amendment_text,
                    cert.get("orderName", ""),
                ],
            )
        )
        rows.append(
            {
                "doc_id": f"std_{idx + 1:03d}",
                "standard_number": item.get("standardNumber", ""),
                "title": item.get("title", ""),
                "scope": item.get("scope", ""),
                "category": item.get("category", "General"),
                "industry": item.get("industry", "General"),
                "edition": item.get("edition", "Current"),
                "publication_year": int(item.get("publicationYear") or 0),
                "status": item.get("status", "Current"),
                "supersedes": item.get("supersedes", "None"),
                "qco_mandatory": bool(cert.get("isMandatory", False)),
                "certification_scheme": cert.get("scheme", ""),
                "notifying_ministry": cert.get("notifyingMinistry", ""),
                "keywords": keywords,
                "testing_standards": testing,
                "safety_standards": safety,
                "installation_standards": install,
                "normative_references": norm_refs,
                "related_standards": item.get("relatedStandards") or [],
                "amendments_count": len(amendments),
                "search_text": _clean_text(rich_text),
                "word_count": len(_clean_text(rich_text).split()),
            }
        )

    df = pd.DataFrame(rows)
    return df


def chunk_page_text(text: str, max_words: int = 120, overlap_words: int = 25) -> list[str]:
    words = text.split()
    if not words:
        return []
    if len(words) <= max_words:
        return [" ".join(words)]

    chunks: list[str] = []
    step = max(1, max_words - overlap_words)
    for start in range(0, len(words), step):
        slice_words = words[start : start + max_words]
        if len(slice_words) < 15 and chunks:
            break
        chunks.append(" ".join(slice_words))
        if start + max_words >= len(words):
            break
    return chunks


def build_document_chunks_dataframe(tenders_dir: Path = SAMPLE_TENDERS_DIR) -> pd.DataFrame:
    chunk_rows = []
    for pdf_path in sorted(tenders_dir.glob("*.pdf")):
        pdf_bytes = pdf_path.read_bytes()
        bundle = extract_pdf_pages(pdf_bytes, pdf_path.name)
        for page in bundle.pages:
            if page.status != "extracted" or not page.text:
                continue
            page_chunks = chunk_page_text(page.text, max_words=120, overlap_words=25)
            for c_idx, chunk_text in enumerate(page_chunks):
                chunk_rows.append(
                    {
                        "chunk_id": f"{pdf_path.stem}_p{page.page_number}_c{c_idx + 1}",
                        "source_doc": pdf_path.name,
                        "page_number": int(page.page_number),
                        "chunk_index": c_idx + 1,
                        "extraction_method": page.extraction_method,
                        "text": _clean_text(chunk_text),
                        "word_count": len(chunk_text.split()),
                    }
                )
    return pd.DataFrame(chunk_rows)


def main() -> None:
    std_df = build_standards_dataframe()
    chunks_df = build_document_chunks_dataframe()

    OUT_STANDARDS_JSONL.parent.mkdir(parents=True, exist_ok=True)
    OUT_STATS_JSON.parent.mkdir(parents=True, exist_ok=True)

    std_df.to_json(OUT_STANDARDS_JSONL, orient="records", lines=True, force_ascii=False)
    chunks_df.to_json(OUT_CHUNKS_JSONL, orient="records", lines=True, force_ascii=False)

    stats = {
        "standards_count": int(len(std_df)),
        "categories_count": int(std_df["category"].nunique()),
        "category_distribution": std_df["category"].value_counts().to_dict(),
        "qco_mandatory_count": int(std_df["qco_mandatory"].sum()),
        "standards_word_count": {
            "mean": float(np.round(std_df["word_count"].mean(), 2)),
            "median": float(np.median(std_df["word_count"])),
            "min": int(std_df["word_count"].min()),
            "max": int(std_df["word_count"].max()),
        },
        "tender_pdfs_count": int(chunks_df["source_doc"].nunique()) if not chunks_df.empty else 0,
        "document_chunks_count": int(len(chunks_df)),
        "chunk_word_count": {
            "mean": float(np.round(chunks_df["word_count"].mean(), 2)) if not chunks_df.empty else 0.0,
            "median": float(np.median(chunks_df["word_count"])) if not chunks_df.empty else 0.0,
            "min": int(chunks_df["word_count"].min()) if not chunks_df.empty else 0,
            "max": int(chunks_df["word_count"].max()) if not chunks_df.empty else 0,
        },
    }
    OUT_STATS_JSON.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
