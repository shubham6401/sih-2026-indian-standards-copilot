# Anveshak Python AI Document Intelligence Service (`ai_service`)

Phase B microservice providing **page-indexed PDF text extraction**, **runtime-verified optional OCR**, and **deterministic page-grounded structured procurement extraction** over FastAPI.

---

## 1. Python Environment & Dependency Setup

This service uses an isolated **Python 3.12** environment inside `ai_service/.venv` so the global Python interpreter is never modified.

```bash
# From repository root (using conda if Python 3.12 is not installed system-wide)
conda create -p "./ai_service/.venv" python=3.12 -y

# Install Phase B dependencies into the isolated environment
"./ai_service/.venv/bin/pip" install -r ai_service/requirements.txt
```

### Dependencies (`requirements.txt`)
* `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `python-multipart` — HTTP API, typed schemas, multipart PDF upload
* `pypdf` — Primary per-page PDF text extraction (`page_number` boundaries preserved)
* `pdfplumber` — Selective fallback for sparse/tabular PDF pages
* `pytesseract`, `pillow` — Optional OCR wrapper (only active when system `tesseract` binary is present)
* `pytest`, `httpx` — Automated API & extraction test suite

---

## 2. Running FastAPI Locally

```bash
cd ai_service
cp .env.example .env   # Optional: customize port, limits, or internal key
./.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8001/docs`.

---

## 3. Node.js ↔ FastAPI Connection & Environment Variables

Configure the Node.js backend (`server/.env`) to connect to the FastAPI service:

```env
AI_SERVICE_URL=http://127.0.0.1:8001
AI_SERVICE_CONNECT_TIMEOUT_MS=2500
AI_SERVICE_REQUEST_TIMEOUT_MS=15000
AI_SERVICE_INTERNAL_API_KEY=
```

* `server/services/aiClient.js` sends uploaded tender PDFs to `POST ${AI_SERVICE_URL}/extract` with explicit `AbortSignal.timeout` limits.
* If `AI_SERVICE_URL` is unset, unreachable, or times out, Node.js automatically falls back to `server/services/documentParser.js` (`node-js-fallback`) so existing uploads and workflows continue functioning without exposing internal service details or stack traces to the frontend.
* Structural PDF errors from Python (400/413: corrupt header, encrypted PDF, empty file, oversized file) are returned cleanly to the user.

---

## 4. API Endpoints & Examples

### `GET /health`
```json
{
  "status": "online",
  "service": "Anveshak AI Document Intelligence Service",
  "version": "0.2.0-phase-b",
  "python_version": "3.12.13",
  "timestamp": "2026-12-04T17:52:00+00:00"
}
```

### `GET /capabilities`
Reports actual runtime-verified capabilities (never claims OCR is available if `tesseract` is missing):
```json
{
  "pdf_extraction": {
    "available": true,
    "primary_engine": "pypdf",
    "fallback_engine": "pdfplumber",
    "page_indexed": true
  },
  "ocr": {
    "available": false,
    "pytesseract_installed": true,
    "tesseract_binary_found": false,
    "tesseract_version": null,
    "pillow_installed": true,
    "reason": "Tesseract binary ('tesseract') not found on system PATH; OCR is unavailable."
  }
}
```

### `POST /extract`
Multipart form fields: `document` (`.pdf`), optional `tender_title` (string).

Returns per-page extractions (`pages[]`) plus deterministic `structured_extraction` where every item includes `source_page` and verbatim `supporting_text`.

---

## 5. OCR Prerequisites

To enable OCR on scanned image-only PDFs, install the system **Tesseract OCR** binary (e.g., `brew install tesseract` on macOS or `apt-get install tesseract-ocr` on Debian/Ubuntu). When `tesseract` is absent, `/capabilities` reports `ocr.available: false` and scanned pages emit explicit warnings rather than fabricated text.

---

## 6. Known Limitations

* Scanned image-only PDFs without an embedded text layer require the system `tesseract` binary; without it, those pages return `status: "scanned_unreadable"` or `"empty"` with an explicit warning.
* Structured extraction in Phase B uses deterministic rules/regex grounded in extracted page text; semantic retrieval (FAISS/Sentence Transformers) and ML/LLM reasoning are deferred to Phases C–E.
* Synchronous upload limits default to `20 MB` and `150` pages.
