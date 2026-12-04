# IBM Project Readiness Report — Indian Standards Copilot (`SIH26108`)

**Target Track:** IBM Research – Software Innovation Lab Intern (AI & Data, Job ID: `137471`)  
**Repository Branch:** `feat/phase-gh-integration-docs`  
**Audit & Verification Date:** 2026-12-05  

---

## 1. Final Architecture

```text
React + Vite + Tailwind Frontend (client/)
   ├─ Existing Procurement, Standards Explorer, Reports, RBAC Dashboards
   └─ AI & ML Evaluation Lab (/ai-lab) — Live Semantic/ML/RAG/Agent + Verified Benchmarks
          │ REST / Bearer JWT
          ▼
Node.js + Express Gateway (server/app.js)
   ├─ Auth (bcrypt + env-enforced JWT), 4-Role RBAC, Rate Limiting, Input Validation
   ├─ MongoDB Persistence (Users, Analyses, Standards, TenderDocuments) + In-Memory Fallback
   ├─ /api/documents/upload & /api/ai/* Proxy (server/services/aiClient.js, bounded timeouts)
   └─ Deterministic JS Heuristic Fallback (remains operational if Python service is offline)
          │ Internal HTTP (AI_SERVICE_URL)
          ▼
Python 3.12 FastAPI Microservice (ai_service/)
   ├─ PDF & Unstructured Extraction: pypdf (per-page) + selective pdfplumber + binary-gated pytesseract
   ├─ Hybrid Retrieval: Sentence Transformers (all-MiniLM-L6-v2) + FAISS IndexFlatIP + TF-IDF
   ├─ Classical ML: Scikit-learn TF-IDF + LogisticRegression & IsolationForest + completeness checks
   ├─ Grounded RAG: LangChain Core prompts + FAISS citations + similarity-threshold abstention
   └─ Controlled Agent: LangGraph StateGraph with recursion limits & human-approval export gate
```

---

## 2. Features Genuinely Implemented

1. **Security & Contract Hardening (Phase A)**: Unified Express initialization (`server/app.js`), removed static fallback JWT secrets (`getJwtSecret()`), bcrypt memory password hashing, sliding-window rate limiting, input validation, `TenderDocument` persistence, and honest telemetry.
2. **Page-Indexed Document Intelligence (Phase B)**: FastAPI `/extract` preserving strict `page_number` boundaries, corrupt/encrypted/empty/size/page-limit handling, runtime `tesseract` binary verification (`/capabilities`), and page-grounded regex/rule extraction (`structured_extractor.py`).
3. **Hybrid Semantic Retrieval (Phase C)**: Pandas/NumPy corpus pipeline (`experiments/prepare_corpus.py`), L2-normalized `all-MiniLM-L6-v2` embeddings in `FAISS IndexFlatIP` over 23 BIS standards and 114 PDF chunks across 8 specimen PDFs, TF-IDF fusion (`alpha=0.65`), metadata/version filters, and `POST /retrieve`.
4. **Classical ML & Controlled PyTorch Assessment (Phase D)**: Leak-free `StratifiedGroupKFold` evaluation, persisted `LogisticRegression` domain classifier (`POST /ml/classify`), `IsolationForest` + directional completeness audit, and reproducible `DomainMLP` PyTorch probe (`experiments/pytorch_probe_eval.py`).
5. **Evidence-Grounded RAG (Phase E)**: `LangChain Core` document/prompt pipeline (`POST /rag/query`) with `[Standard / Page]` citations, configurable Gemini API support, offline extractive fallback, missing-evidence detection, and similarity-threshold abstention.
6. **Controlled LangGraph Agent (Phase F)**: Bounded `StateGraph` (`POST /agent/analyze`) orchestrating classification, ambiguity clarification, hybrid retrieval, version currency checks, gap detection, and explicit `human_approved_export` gating.
7. **Full-Stack Integration & Containerization (Phase G–H)**: `/api/ai/*` gateway routes, `/ai-lab` frontend dashboard serving real experiment JSONs, and Dockerfiles + `docker-compose.yml`.

---

## 3. IBM Requirement-to-Project Mapping (Post-Implementation)

| IBM SIL (AI & Data) Requirement | Updated Status | Verified Evidence |
| :--- | :--- | :--- |
| **Python programming** | **Implemented and verified** | `ai_service/app/` (FastAPI, Pydantic v2, modular services, `20/20` `pytest` passing, including real Tesseract 5.5.5 image-only PDF OCR extraction). |
| **Pandas & NumPy** | **Implemented and verified** | `experiments/prepare_corpus.py`, `prepare_ml_dataset.py`, `train_evaluate_ml.py`, `run_retrieval_eval.py`, `run_rag_eval.py`, `anveshak_experiments.ipynb`. |
| **Data Structures & Algorithms** | **Implemented and verified** | `FAISS IndexFlatIP` inner-product vector search, sliding-window chunking & rate limiting, normalized hybrid score fusion, LangGraph DAG routing. |
| **Linear algebra, Probability & Statistics** | **Implemented and verified** | L2-normalized 384-d cosine similarity, TF-IDF weighting, `P@K`, `Recall@K`, `MRR`, `NDCG@5`, macro/weighted `F1`, confusion matrices, calibrated classifier probabilities. |
| **Machine Learning (Supervised & Unsupervised)** | **Implemented and verified** | `DummyClassifier`, `LogisticRegression`, `LinearSVC`, `RandomForestClassifier`, `IsolationForest` evaluated via `StratifiedGroupKFold` and held-out split. |
| **PyTorch & Neural Networks** | **Evaluated via controlled probe** | Compact `DomainMLP (384 -> 64 -> 6)` tested against classical baselines (`experiments/pytorch_probe_eval.py`); honestly documented why linear ML is preferred on `n=153`. |
| **Foundation Models, LLMs & LangChain** | **Implemented and verified** | `langchain-core` grounded RAG (`rag_service.py`) with Gemini API hook, offline extractive fallback, citations, and abstention (`1.0` OOD abstention accuracy). |
| **AI Agents & Safe Deployment** | **Implemented and verified** | `langgraph` `StateGraph` (`agent_service.py`) with `max_steps`/recursion limit, read-only tools, clarification stop, and human approval gate. |
| **Processing unstructured data** | **Implemented and verified** | Page-indexed PDF extraction (`pypdf` + `pdfplumber`) + structured JSON outputs + chunk indexing. |
| **Working with large datasets** | **Small balanced prototype corpus** | `23` BIS standards, `8` specimen PDFs (`114` chunks), `183` classification rows across all 6 procurement domains (PPE & Solar now included in PDFs). Not a web-scale dataset; honestly documented. |

---

## 4. Python Libraries Actually Used and Where

* `fastapi 0.119.1`, `uvicorn 0.35.0`, `pydantic 2.14.4` — HTTP service, schemas, OpenAPI (`ai_service/app/`).
* `pypdf 5.9.0`, `pdfplumber 0.11.9`, `pytesseract 0.3.13`, `pillow 11.3.0` — Page-indexed PDF extraction & runtime OCR binary detection (`pdf_extractor.py`, `ocr_service.py`).
* `numpy 2.5.5`, `pandas 3.1.2` — Corpus preparation, chunking, statistical summaries, metric computation (`experiments/`, `retrieval_service.py`, `ml_service.py`).
* `scikit-learn 1.9.1`, `joblib 1.6.0` — TF-IDF, `LogisticRegression`, `LinearSVC`, `RandomForestClassifier`, `IsolationForest`, `StratifiedGroupKFold`, persisted artifacts (`ai_service/models/*.joblib`).
* `sentence-transformers 6.3.0`, `faiss-cpu 1.16.0` — `all-MiniLM-L6-v2` embeddings and `IndexFlatIP` vector search (`retrieval_service.py`).
* `torch 2.15.0` — Embedding runtime & controlled `DomainMLP` probe (`experiments/pytorch_probe_eval.py`).
* `langchain-core 1.9.0`, `langgraph 1.2.25` — Prompt/Document abstractions (`rag_service.py`) & bounded `StateGraph` (`agent_service.py`).
* `matplotlib 3.11.2`, `nbformat 5.11.1`, `pytest 8.4.2`, `httpx 0.28.1` — Benchmark plots, notebook generation, and test suite.

---

## 5. ML Models Actually Trained and Evaluated

* **Deployed Domain Classifier:** `TfidfVectorizer(ngram_range=(1, 2)) + LogisticRegression(class_weight="balanced")` (`ai_service/models/domain_classifier.joblib`) across 6 procurement domains.
* **Baselines Compared:** `DummyClassifier`, `LinearSVC`, `RandomForestClassifier`, `MiniLM + LogisticRegression`, and PyTorch `DomainMLP (384 -> 64 -> 6)` (`ai_service/models/pytorch_domain_probe.pt`).
* **Anomaly / Distribution Check:** `IsolationForest(contamination=0.05)` (`ai_service/models/spec_anomaly_detector.joblib`) paired with directional `completeness_ratio`.

---

## 6. Dataset Size and Provenance

* **Standards Corpus:** `23` curated BIS standards from `server/services/standardsData.js` (`12` raw categories → `6` ML domains).
* **Document Chunks:** `114` page-indexed chunks from `8` tender specimen PDFs (`64` total pages across all 6 domains).
* **Retrieval Eval Queries:** `30` manually curated queries (`9` direct, `21` paraphrase) with traceable rationale (`experiments/data/retrieval_eval_queries.json`).
* **ML Dataset:** `183` total samples (`153` train/CV across `31` source groups + `30` unseen held-out queries). Synthetic demo records (`server/seed/demoData.js`) were **excluded**.

---

## 7. Experimental Methodology

* **Retrieval (`experiments/run_retrieval_eval.py`):** Apples-to-apples comparison on 30 queries computing `Precision@K`, `Recall@K`, `MRR`, `NDCG@5`, paraphrase subset `MRR`, and latency.
* **Classification (`experiments/train_evaluate_ml.py`):** 5-fold `StratifiedGroupKFold` grouped by `source_group` to prevent intra-document leakage, plus evaluation on 30 completely unseen held-out queries.
* **PyTorch Probe (`experiments/pytorch_probe_eval.py`):** Group-isolated validation split for early stopping (`80` epochs, `AdamW`), evaluated on identical 30 held-out queries.
* **RAG (`experiments/run_rag_eval.py`):** Evaluates 10 in-domain queries (citation correctness, evidence coverage, unsupported claims) + 6 out-of-domain queries (abstention accuracy).

---

## 8. Actual Evaluation Results

### Retrieval Benchmark (30 Queries, 23 Standards)
| Mode | P@1 | Recall@3 | Recall@5 | MRR | NDCG@5 | Paraphrase MRR | Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Keyword Overlap | 0.9667 | 0.9722 | 0.9889 | 0.9833 | 0.9731 | 0.9762 | 8.86 |
| TF-IDF | 0.9667 | 0.9889 | 0.9889 | 0.9778 | 0.9728 | 0.9683 | 6.60 |
| Dense Semantic (FAISS) | 1.0000 | 0.9778 | 1.0000 | 1.0000 | 0.9917 | 1.0000 | 6.65 |
| **Hybrid (0.65 Sem + 0.35 TF-IDF)** | **1.0000** | 0.9778 | **1.0000** | **1.0000** | **0.9945** | **1.0000** | **6.64** |

### ML Classification & PyTorch Probe (153 Group-CV / 30 Held-Out)
| Model | Group-CV Acc | Group-CV Macro F1 | Held-Out Acc | Held-Out Macro F1 |
| :--- | :---: | :---: | :---: | :---: |
| `dummy_majority` | 0.3072 | 0.0783 | 0.2000 | 0.0556 |
| `tfidf_random_forest` | 0.5817 | 0.6480 | 0.8000 | 0.8320 |
| `tfidf_logreg` *(deployed)* | 0.6928 | 0.7459 | 0.9333 | 0.9455 |
| `tfidf_linear_svc` | **0.7451** | **0.7895** | **0.9667** | 0.9704 |
| `minilm_embeddings_logreg` | 0.6536 | 0.6790 | **0.9667** | **0.9737** |
| `pytorch_domain_mlp` *(probe)* | — | *(val_loss=1.7599)* | 0.9333 | 0.9426 |

*Error analysis:* Both errors in `tfidf_logreg` (`Q02`, `Q23`) misclassified lighting/IP enclosure queries containing `"water"` into `Pumps & Water Supply`.  
*Anomaly finding:* Undirected `IsolationForest` scored `0.0` on directional completeness probes because high-density 30-word specs appear as outliers relative to 120-word PDF chunks; therefore production pairs `IsolationForest` (`is_distribution_outlier`) with directional `completeness_ratio`.

### Grounded RAG Evaluation (16 Queries, Offline Extractive Mode)
* **In-Domain Citation Correctness (`n=10`):** `100%` (`1.0`)
* **In-Domain Evidence Coverage (`n=10`):** `100%` (`1.0`)
* **Unsupported-Claim Rate:** `0%` (`0.0`)
* **Out-of-Domain Abstention Accuracy (`n=6`):** `100%` (`1.0`)
* **Mean Latency:** `205.26 ms`

---

## 9. Honest Limitations

1. **Small Prototype Dataset:** `23` standards and `183` classification samples (across 8 PDFs and all 6 procurement domains) form a curated prototype benchmark and cannot support claims of full 21,000+ BIS catalog coverage or deep neural fine-tuning.
2. **Docker Daemon Absent on Host:** Local Tesseract (`tesseract 5.5.5`) OCR is installed and verified end-to-end on rasterized PDFs; Docker Desktop/Engine is absent on the host macOS machine, so container orchestration is verified via YAML/Dockerfiles rather than a live `docker compose up` run here.
3. **LLM Evaluation Mode:** `GEMINI_API_KEY` is unset locally, so `run_rag_eval.py` measured the offline `retrieval_extractive` path rather than live Gemini generation.
4. **Vercel Serverless Split:** `ai_service/` (FAISS/PyTorch/Transformers) must be deployed as a separate container/service (`AI_SERVICE_URL`); Vercel hosts only the React client and Node gateway (with automatic JS fallback).

---

## 10. Deployment Instructions

```bash
# Containerized full stack (includes tesseract-ocr in ai_service)
docker compose up --build

# Or local 3-terminal run:
# 1) cd ai_service && ./.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001
# 2) cd server && AI_SERVICE_URL=http://127.0.0.1:8001 npm run dev
# 3) cd client && npm run dev
```

---

## 11. Verified Resume-Ready Bullets (Strictly Evidence-Backed)

> **Anveshak (Indian Standards Copilot) — AI & Data Compliance Engine** *(Python 3.12, FastAPI, Pandas, NumPy, Sentence Transformers, FAISS, Scikit-learn, PyTorch, LangChain, LangGraph, Node.js, React, Docker)*
> * Engineered a decoupled Python FastAPI AI microservice and Node.js gateway (with bounded-timeout HTTP bridge and deterministic JS fallback) for page-indexed PDF extraction (`pypdf`, `pdfplumber`) and real Tesseract OCR (`pytesseract`).
> * Built a Pandas/NumPy corpus pipeline and hybrid retriever (`all-MiniLM-L6-v2` + `FAISS IndexFlatIP` + `TF-IDF`) across 23 BIS standards and 114 PDF chunks, improving `NDCG@5` from `0.9731` (keyword) to `0.9945` (`6.64 ms` mean latency) across 30 curated queries.
> * Trained Scikit-learn domain classifiers and evaluated them alongside a PyTorch MLP probe via `StratifiedGroupKFold` (`n=153`, `31` groups across all 6 domains) and an unseen held-out split (`n=30`, `0.9455`–`0.9737` macro F1), documenting small-corpus variance and `IsolationForest` directional limitations.
> * Implemented a `LangChain` grounded RAG pipeline (`100%` citation correctness, `100%` out-of-domain abstention on 16 test queries) and a bounded `LangGraph` tool workflow with clarification stops and explicit human-approval export gating.
