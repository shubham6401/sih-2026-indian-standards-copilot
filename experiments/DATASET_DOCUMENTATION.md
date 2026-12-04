# Dataset Documentation & Limitations

## 1. Corpus Sources & Provenance

| Artifact | Origin | Count | Structure & Fields |
| :--- | :--- | :---: | :--- |
| `ai_service/data/standards_raw.json` | Exported directly from `server/services/standardsData.js` (`INDIAN_STANDARDS_DATABASE`) | **23** Indian Standards | `standardNumber`, `title`, `scope`, `category` (12 categories), `industry`, `edition`, `publicationYear`, `status`, `supersedes`, `amendments`, `normativeReferences`, `testingStandards`, `safetyStandards`, `installationStandards`, `certification`, `keywords` |
| `ai_service/data/standards_corpus.jsonl` | Generated deterministically by `experiments/prepare_corpus.py` via Pandas | **23** normalized documents | `doc_id`, `standard_number`, `title`, `scope`, `category`, `publication_year`, `status`, `qco_mandatory`, `search_text`, `word_count` |
| `ai_service/data/document_chunks.jsonl` | Extracted page-by-page (`pypdf`) from the 8 specimen PDFs in `client/public/sample_tenders/` | **8** PDFs (**64** pages, **114** chunks) | `chunk_id`, `source_doc`, `page_number`, `chunk_index`, `extraction_method`, `text` (120-word sliding windows with 25-word overlap), `word_count` |
| `experiments/data/retrieval_eval_queries.json` | Manually curated & traceable query-to-standard ground truth | **30** queries (`9` direct, `21` paraphrase) | `query_id`, `query_type`, `query`, `relevant_standards`, `source_rationale` |

---

## 2. Explicit Scope & Dataset Limitations

1. **Small Prototype Corpus**: Only 23 Bureau of Indian Standards entries are currently indexed alongside 8 specimen PDFs (8 pages each, now covering all 6 canonical ML domains including PPE and Solar). Results measure relative retrieval quality within this curated scope and must **not** be extrapolated to the full 21,000+ BIS catalog.
2. **Specimen PDFs**: The 8 PDFs in `client/public/sample_tenders/` are structured tender-analysis specimens rather than raw scanned third-party government NIT documents (real Tesseract OCR extraction is verified via rasterized-image PDF unit testing).
3. **Demo Data Excluded from ML Ground Truth**: The 128 synthetic analyses in `server/seed/demoData.js` are reserved strictly for UI role demonstrations and are **excluded** from retrieval/ML ground-truth metrics to avoid circular synthetic evaluation.
4. **Expansion Path**: Future scaling requires ingesting official public BIS catalog metadata and verified Gazette QCO notices (not scraping restricted full-text copyrighted standard PDFs).
