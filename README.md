# Anveshak — AI Procurement Standards Copilot (`SIH26108`)

An evidence-grounded Indian Standards (BIS) & public procurement compliance platform combining a **React + Vite** portal, a hardened **Node.js + Express** gateway, and a **Python 3.12 FastAPI AI/ML microservice** (`pypdf`, `pdfplumber`, `Sentence Transformers`, `FAISS`, `Scikit-learn`, `PyTorch` probe, `LangChain`, and `LangGraph`).

---

## 1. Problem Statement & Objectives

Public procurement officers drafting NITs/BOQs must map unstructured technical requirements to active Bureau of Indian Standards (IS) codes, companion testing/safety standards, Quality Control Orders (QCOs), and latest revisions. Keyword search misses paraphrased specs, hides normative dependencies, and risks citing superseded editions (e.g., `IS 12269:1987` → `IS 269:2015`).

**Core Objectives:**
1. Preserve exact source page numbers and verbatim excerpts during multi-page tender PDF extraction.
2. Retrieve applicable standards semantically across paraphrased engineering terminology (FAISS + TF-IDF hybrid search).
3. Classify procurement domains and flag underspecified specs using leak-free Scikit-learn ML pipelines.
4. Provide grounded RAG answers with explicit `[Standard / Page]` citations, missing-evidence detection, and similarity-threshold abstention.
5. Enforce bounded LangGraph agent tool execution with clarification loops and human approval before consequential report export.

---

## 2. System Architecture

```text
React + Vite Frontend (client/)
   ├─ Procurement Dashboards, Standards Explorer, Reports & PDF Export
   └─ AI & ML Evaluation Lab (/ai-lab)
          │ REST / Bearer JWT
          ▼
Node.js + Express Gateway (server/app.js)
   ├─ JWT Auth (env-enforced secret), bcrypt hashing, 4-role RBAC, rate limiting
   ├─ MongoDB Persistence (Users, Analyses, Standards, TenderDocuments) + In-Memory Fallback
   └─ aiClient.js HTTP Bridge (bounded timeouts + graceful deterministic JS fallback)
          │ Internal HTTP (AI_SERVICE_URL)
          ▼
Python 3.12 FastAPI Microservice (ai_service/)
   ├─ /extract       : pypdf per-page -> selective pdfplumber -> runtime-gated pytesseract OCR
   ├─ /retrieve      : Sentence Transformers (all-MiniLM-L6-v2) + FAISS IndexFlatIP + TF-IDF
   ├─ /ml/classify   : Scikit-learn TF-IDF + LogisticRegression + IsolationForest / completeness
   ├─ /rag/query     : LangChain grounded prompt + configurable Gemini / extractive fallback + abstention
   └─ /agent/analyze : LangGraph bounded StateGraph with human-approval gate
```

---

## 3. Technology Stack

* **Frontend**: React 19, Vite 8, Tailwind CSS, `jspdf`, `lucide-react`
* **API Gateway & Persistence**: Node.js 22, Express 4, Mongoose / MongoDB (with embedded fallback), `bcryptjs`, `jsonwebtoken`, `multer`, `pdf-parse`
* **Python AI/ML Service**: Python 3.12, FastAPI, Pydantic v2, `pypdf`, `pdfplumber`, `pytesseract` (verified with native `tesseract 5.5.5`), `numpy`, `pandas`, `scikit-learn`, `sentence-transformers`, `faiss-cpu`, `torch`, `langchain-core`, `langgraph`, `matplotlib`, `nbformat`
* **Testing & Deployment**: `pytest` (`20` tests), Node built-in test runner (`17` tests), `oxlint`, Docker & Docker Compose

---

## 4. Dataset Information & Limitations

* **Curated Standards (`23`)**: Exported from [standardsData.js](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/server/services/standardsData.js) across 12 categories (consolidated into 6 procurement domains for ML).
* **Specimen PDFs (`8` PDFs / `64` pages → `114` chunks)**: Located in [client/public/sample_tenders/](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/client/public/sample_tenders), now covering all 6 canonical procurement domains (including PPE and Solar PV).
* **Evaluation Queries (`30`)**: Manually curated direct & paraphrased query-to-standard ground truth in [experiments/data/retrieval_eval_queries.json](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/experiments/data/retrieval_eval_queries.json).
* **Explicit Limitations**: Small prototype corpus (not the full 21,000+ BIS catalog); RAG benchmark runs deterministic offline extraction when `GEMINI_API_KEY` is unset; synthetic demo records in `server/seed/demoData.js` are excluded from ML evaluation. See [experiments/DATASET_DOCUMENTATION.md](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/experiments/DATASET_DOCUMENTATION.md).

---

## 5. Measured Evaluation Results

All benchmark artifacts are reproducible via `experiments/` and [experiments/anveshak_experiments.ipynb](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/experiments/anveshak_experiments.ipynb):

| Benchmark | Key Results | Artifact |
| :--- | :--- | :--- |
| **Retrieval (30 queries)** | Hybrid (`0.65 Sem + 0.35 TF-IDF`): `P@1=1.000`, `Recall@5=1.000`, `MRR=1.000`, `NDCG@5=0.9945` (`6.64 ms`) vs Keyword (`NDCG@5=0.9731`, `8.86 ms`) | [retrieval_benchmark.json](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/experiments/results/retrieval_benchmark.json) |
| **Classification (153 CV / 30 Held-Out)** | `tfidf_linear_svc`: `0.7895` Group-CV Macro F1 / `0.9704` Held-Out Macro F1; `tfidf_logreg` *(deployed)*: `0.7459` CV / `0.9455` Held-Out; PyTorch MLP probe: `0.9426` Held-Out | [ml_evaluation.json](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/experiments/results/ml_evaluation.json) |
| **Grounded RAG (16 queries, extractive mode)** | `100%` citation correctness, `100%` evidence coverage, `0%` unsupported claims, `100%` out-of-domain abstention (`205.26 ms`) | [rag_evaluation.json](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/experiments/results/rag_evaluation.json) |

---

## 6. Installation & Running Locally

### Option A: Local Development (3 Terminals)
```bash
# Terminal 1: Python 3.12 FastAPI AI Service (Port 8001)
cd ai_service
./.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload

# Terminal 2: Node.js API Gateway (Port 5001)
cd server
AI_SERVICE_URL=http://127.0.0.1:8001 npm run dev

# Terminal 3: React Frontend (Port 5173/5174)
cd client
npm run dev
```

### Option B: Docker Compose (Includes Tesseract OCR)
```bash
docker compose up --build
```
*(Open `http://localhost:8080`. Note: Vercel serverless deploys the frontend + Node gateway only; deploy `ai_service/` on a container host and set `AI_SERVICE_URL`.)*

### Running Tests & Reproducing Experiments
```bash
# Python tests (20 tests)
cd ai_service && ./.venv/bin/pytest -v

# Node integration & contract tests (17 tests)
cd server && npm test

# Re-run experiments
./ai_service/.venv/bin/python experiments/prepare_corpus.py
./ai_service/.venv/bin/python experiments/run_retrieval_eval.py
./ai_service/.venv/bin/python experiments/prepare_ml_dataset.py
./ai_service/.venv/bin/python experiments/train_evaluate_ml.py
./ai_service/.venv/bin/python experiments/pytorch_probe_eval.py
./ai_service/.venv/bin/python experiments/run_rag_eval.py
```

---

## 7. API Summary

* **Node Gateway (`/api`)**: `/api/health`, `/api/auth/*`, `/api/analysis/*`, `/api/documents/*`, `/api/standards/search?mode=hybrid`, `/api/reports/*`, `/api/admin/*`, `/api/ai/capabilities`, `/api/ai/semantic-search`, `/api/ai/classify`, `/api/ai/rag`, `/api/ai/agent`, `/api/ai/experiments`.
* **FastAPI Service (`ai_service`)**: `GET /health`, `GET /capabilities`, `POST /extract`, `POST /retrieve`, `POST /ml/classify`, `GET /ml/metrics`, `POST /rag/query`, `POST /agent/analyze`.
* **Alignment & Readiness Docs**: [docs/IBM_ALIGNMENT_MATRIX.md](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/docs/IBM_ALIGNMENT_MATRIX.md) | [docs/IBM_PROJECT_READINESS_REPORT.md](file:///Users/shubhamkrgupta/mmmut%20programs/SIH%202026/docs/IBM_PROJECT_READINESS_REPORT.md)
