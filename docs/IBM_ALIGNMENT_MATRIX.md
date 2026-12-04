# IBM Alignment & Capability Audit Matrix

**Project:** Indian Standards Copilot (`SIH26108`)  
**Target Role:** IBM Research – Research Software Intern (**Preferred Track:** Software Innovation Lab Intern – AI & Data, Job ID: 137471)  
**Audit Baseline:** Branch `feat/phase-b-python-ai-service` (`d773763`), building on Phase A (`4259d48`)  
**Audit Date:** 2026-12-04  

> **Strict Classification Rule:** A capability is marked **Implemented and verified** only when source code, runtime behavior, and automated tests exist in the repository. Dependencies alone, UI text descriptions, or unused hooks do not qualify.

---

## 1. Executive Repository State (Re-Verified)

| Component | Verified State | Evidence |
| :--- | :--- | :--- |
| **Phase A Security & Contracts** | Present (`4259d48`) | Unified `server/app.js` (reused by `server/server.js` and `api/index.js`), env-validated `getJwtSecret()`, bcrypt hashing in `authController.js` memory store, `securityMiddleware.js`, `validateMiddleware.js`, `TenderDocument` persistence, and 11/11 Node tests passing. |
| **Phase B Python FastAPI Service** | Present (`d773763`) | Isolated Python `3.12.13` venv (`ai_service/.venv`), FastAPI `0.119.1`, `GET /health`, `GET /capabilities`, `POST /extract`, page-indexed `pypdf`/`pdfplumber` extraction, grounded `structured_extractor.py`, Node HTTP bridge `server/services/aiClient.js` with timeouts + JS fallback, 11/11 `pytest` + 4/4 bridge tests passing. |
| **Indian Standards Corpus** | Small curated corpus (`23` standards) | `server/services/standardsData.js` across 12 categories (`LED Lighting` 4, `Pumps` 3, `PPE` 3, `Cement` 2, `Cables` 2, `Solar` 2, `Pipes` 2, `Testing` 1, `Construction` 1, `Steel` 1, `Electrical Equipment` 1, `Electrical Safety` 1). |
| **Sample Tender Documents** | `6` PDFs (8 pages each) | `client/public/sample_tenders/*.pdf` (~87–92 KB each, ~10.0k–10.5k extractable chars per document). Note: these 6 PDFs are formatted tender-report specimens generated for demo testing, not raw third-party government NIT PDFs. |
| **Synthetic Demo Analyses** | `128` demo analyses (4 roles × 32) | `server/seed/demoData.js` (14,577 lines) + `server/seed/*Topics.js`. Useful for UI role demos, **not** verified ground truth for ML training/evaluation without curation. |

---

## 2. Disconnected, Duplicated, or Misleading Components Found

1. **Unused Gemini LLM Integration**: `aiService.js` accepts `externalApiKey` and `analysisController.js` / `documentController.js` pass `customApiKey`, while `SettingsPage.jsx` saves `is_custom_gemini_key` to `localStorage` — yet no code calls the Gemini API (`GEMINI_API_KEY` is empty in `server/.env`, and `api.js` never forwards `is_custom_gemini_key`).
2. **Aspirational Stack Claims in UI Pages**: `client/src/pages/EvaluatorQuestionsPage.jsx` (line 64) mentions *"Pre-computed embeddings in Milvus/Qdrant combined with Neo4j graph relationships"* and `ArchitecturePage.jsx` mentions *"Gemini 1.5 Flash API"*, none of which exist in the backend.
3. **Simulated Standards Ingestion & Audit Logs**: `server/services/standardsIngestionService.js` simulates BIS Gazette updates (`IS 18500:2026`, `IS 17950:2026`), and `adminController.js` (`getAuditLogs`, `getSystemActivity`) returns static arrays.
4. **OCR Runtime Status**: `pytesseract` (`0.3.13`) and `pillow` (`11.3.0`) are installed in `ai_service/.venv`, but the `tesseract` system binary is missing on the host. `GET /capabilities` and `/api/health` honestly report `ocr.available: false`.
5. **Dual Fallback Paths**: `NewAnalysisPage.jsx` retains a client-side fallback block matching `water pump` / `led` / `cement` to `INITIAL_DEMO_HISTORY` if the Node API fails; this preserves offline demo resilience, but should be clearly labeled in UI if triggered.

---

## 3. IBM Requirement-to-Project Capability Matrix

### Track A: Software Innovation Lab Intern – AI & Data (Primary Target)

| IBM Requirement | Status | Evidence (Files, Behavior, Tests) | Gaps & Limitations |
| :--- | :--- | :--- | :--- |
| **Python programming** | **Implemented and verified** | `ai_service/app/main.py`, `config.py`, `schemas/document.py`, `routes/health.py`, `routes/documents.py`, `services/pdf_extractor.py`, `structured_extractor.py`, `ocr_service.py` running on Python `3.12.13` (`ai_service/.venv`). Verified by 11/11 `pytest` tests and Node↔Uvicorn bridge tests. | Covers document ingestion & regex/rule extraction only; retrieval/ML/RAG modules are not yet built. |
| **Pandas and NumPy** | **Missing** *(in project)* | Not yet installed or used inside `ai_service/` (`ai_service/requirements.txt` contains only Phase B PDF/FastAPI packages). *(Host Anaconda base has them globally, which does not count as project implementation.)* | Needs dedicated dataset preparation, feature engineering, corpus statistics, and reproducible evaluation scripts using Pandas & NumPy. |
| **Data Structures and Algorithms** | **Partially implemented** | Normative dependency traversal & deduplication in `server/services/aiService.js` (`Set`-based BFS-style relation lookup across `normativeReferences`, `testingStandards`, `safetyStandards`); sliding-window rate limiter in `server/middleware/securityMiddleware.js`; multi-pass page-indexed extraction & regex normalization in `pdf_extractor.py` and `structured_extractor.py`. | No vector index (FAISS), inverted/BM25 scoring, or heap/top-K ranking algorithms implemented yet. |
| **Linear algebra** | **Missing** | No vector embeddings, cosine similarity matrices, TF-IDF vector spaces, or SVD/projection operations in `ai_service/` or `server/`. | Will be addressed in Phase C (dense embeddings, L2-normalized cosine search in FAISS, TF-IDF/BM25 baselines). |
| **Probability and statistics** | **Missing** | Current `relevanceScore` and `procurementReadiness` in `server/services/aiService.js` are deterministic weighted sums/rules, not calibrated probabilities or statistical metrics. No retrieval/ML evaluation metrics (`P@K`, `MRR`, `NDCG@K`, `F1`, CV variance) exist. | Will be addressed in Phases C–D (`experiments/` benchmark suite + cross-validated metrics + uncertainty/abstention calibration). |
| **Machine Learning** | **Missing** | No trained ML models (`scikit-learn` is not in `ai_service/requirements.txt`). Current standard matching in `aiService.js` is purely keyword/rule heuristics. | Planned for Phase D using Scikit-learn only after building a traceable, leak-free labelled dataset and assessing data sufficiency. |
| **Supervised and unsupervised learning** | **Missing** | No supervised classifiers/rankers or unsupervised clustering/anomaly detectors exist in the codebase. | Planned for Phase D (e.g., tender clause/category classifier or anomaly check if dataset size justifies; otherwise clearly bounded). |
| **Classification and regression** | **Missing** | Category detection in `aiService.js` (`extractStructuredProcurementRequirements`) and `documentController.js` uses hardcoded `if/else` keyword checks. | Planned for Phase D with Logistic Regression / LinearSVC / Random Forest baselines compared against heuristics. |
| **Neural networks** | **Missing** | No PyTorch/neural network layers, training loops, or checkpoints exist. | Only to be introduced if a task has sufficient labelled data and clear justification over classical ML; otherwise documented honestly as future work. |
| **Clustering** | **Missing** | No unsupervised clustering (`KMeans`, `HDBSCAN`, agglomerative) over standards or tender clauses. | Candidate exploratory analysis in `experiments/` if useful for corpus/topic structure on 23+ standards. |
| **Working with large datasets** | **Missing** *(and corpus is small)* | Corpus is 23 curated standards + 6 sample PDFs (8 pages each). In-memory arrays (`memoryAnalyses`, `registryStandards`) and `demoData.js` (642 KB) are small. | Cannot honestly claim "large dataset" experience here; must expand curated metadata cleanly from verified public BIS sources where legally accessible and explicitly document corpus scale limits. |
| **TensorFlow or PyTorch** | **Missing** | Neither library is installed in `ai_service/.venv` or used in code. | Per Section 5E rules, PyTorch will only be added if classical ML is insufficient and dataset/eval methodology justify it; never added as resume padding. |
| **Deep Learning** | **Missing** | No fine-tuning or neural training pipelines exist. (Sentence Transformers inference in Phase C is *embedding retrieval*, not deep learning research.) | Same strict justification gate as PyTorch above. |
| **Foundation Models and LLMs** | **Missing** *(disconnected)* | `GEMINI_API_KEY` env var and `SettingsPage.jsx` input exist, but no LLM API call executes anywhere in Node or Python. | Planned for Phase E: evidence-grounded RAG with configurable LLM provider, strict page/source citations, abstention, and retrieval-only fallback. |
| **LangChain or CrewAI** | **Missing** | Not installed or used. | Planned for Phase E (LangChain only if it cleanly structures grounded RAG) and Phase F (LangGraph stateful tool workflow only after RAG works reliably). |
| **Processing structured and unstructured data** | **Implemented and verified** | Unstructured multi-page PDF text (`pypdf`, `pdfplumber` table/cell extraction, Node `pdf-parse`/stream fallback) transformed into structured Pydantic schemas (`PageExtraction`, `StructuredProcurementOutput`, `IndianStandardCitation`, `TechnicalSpecItem`, `QuantityItem`) and MongoDB/in-memory `TenderDocument` + `Analysis` schemas. Verified via `pytest` (11/11) and Node integration tests (4/4). | OCR on scanned image-only PDFs is verified unavailable on host (`tesseract` binary absent); structured extraction is deterministic regex/rules. |

### Track B: Additional Research Intern – AI Items (Secondary Context)

| Requirement | Status | Assessment & Relevance |
| :--- | :--- | :--- |
| **Transformers and NLP** | **Missing** | Current NLP is deterministic Hindi/Hinglish keyword expansion (`HINDI_KEYWORD_MAP`) and regex clause parsing (`structured_extractor.py`). Phase C will add pretrained Transformer embeddings (`sentence-transformers`) for semantic retrieval. |
| **Generative AI** | **Missing** | Spec drafting (`generateImprovedTenderSpecification`) is template string interpolation, not generative AI. Phase E will add grounded RAG generation. |
| **AI agents, tool use, reasoning & function calling** | **Missing** | No tool-calling loop exists yet. Phase F evaluates a controlled LangGraph workflow only after Phase E RAG is verified. |
| **Research-paper implementation & experimentation** | **Missing** | No `experiments/` directory or reproducible IR/ML benchmarks exist yet. Planned across Phases C–H (`P@K`, `R@K`, `MRR`, `NDCG@K`, classification & RAG evals). |
| **LoRA/PEFT** | **Not relevant to this project** *(currently)* | Corpus size (23 standards, 6 PDFs) is far too small for meaningful LoRA/PEFT fine-tuning without severe overfitting. |
| **Reinforcement Learning / RLHF** | **Not relevant to this project** | Procurement compliance & standards retrieval is an evidence-grounded IR/classification/RAG problem, not an RL/RLHF control domain. |

---

## 4. Reusable Existing Assets (Do Not Rewrite)

* **Node Auth, RBAC & Security Layer**: `server/app.js`, `server/middleware/authMiddleware.js`, `server/middleware/securityMiddleware.js`, `server/middleware/validateMiddleware.js`, `server/routes/adminRoutes.js`.
* **Persistence & Schemas**: `server/models/Analysis.js`, `Standard.js`, `TenderDocument.js` (already extended in Phase B with `pages[]`, `structuredExtraction`, `extractionEngine`), `SavedStandard.js`, `User.js`.
* **Python FastAPI Microservice**: `ai_service/` (`main.py`, `pdf_extractor.py`, `structured_extractor.py`, `ocr_service.py`) — ready to host Phase C semantic indexing/search endpoints and Phase D/E pipelines.
* **Node ↔ Python Bridge**: `server/services/aiClient.js` — clean timeout & JS fallback pattern ready to extend for semantic search / ML / RAG endpoints.
* **React UI & PDF Export**: `RecommendationResultPage.jsx` (7-tab layout), `StandardRelationshipGraph.jsx`, `TenderGapAnalysisCard.jsx`, `ProcurementReadinessScore.jsx`, `StandardsExplorerPage.jsx`, `generatePdfReport.js`.

---

## 5. Immediate Priorities for Next Phases (C → H)

1. **Phase C (Next)**: Add `sentence-transformers`, `faiss-cpu` (verify macOS arm64 + Python 3.12 wheel compatibility), `numpy`, `pandas`, and `scikit-learn` (for TF-IDF/BM25 keyword baseline) into `ai_service/`. Build `experiments/` with a manually verified query-to-standard evaluation dataset and measure `Precision@K`, `Recall@K`, `MRR`, `NDCG@K`, and latency comparing Keyword vs Semantic vs Hybrid (+ optional reranker).
2. **Phase D**: Assess labelled data sufficiency honestly; build reproducible Scikit-learn pipelines (e.g., procurement requirement/category classification & ranking) with strict train/test or stratified CV separation—no data leakage, no fabricated benchmarks.
3. **Phase E–F**: Implement grounded RAG with source/page citations and abstention (configurable Gemini + offline extractive fallback), then controlled tool-calling workflow if justified.
4. **Phase G–H**: Surface real semantic/ML/citation/uncertainty outputs in React UI (removing misleading `'Milvus/Qdrant/Neo4j'` copy in `EvaluatorQuestionsPage.jsx`), run full tests, and produce `docs/IBM_PROJECT_READINESS_REPORT.md`.
