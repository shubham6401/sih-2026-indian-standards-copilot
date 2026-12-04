"""
Phase E: Evidence-Grounded RAG Pipeline (LangChain + FAISS + Abstention)
Retrieves hybrid-ranked BIS standards and page-indexed document passages,
validates evidence sufficiency, optionally synthesizes via Gemini API using
LangChain prompt templates, and falls back to grounded extractive synthesis.
"""

from __future__ import annotations

import time
from typing import Any

import httpx
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate

from app.config import settings
from app.schemas.rag_agent import RagCitation, RagQueryResponse
from app.services.retrieval_service import retriever

RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are an Indian Standards & Public Procurement compliance assistant. "
            "Answer ONLY from the provided retrieved context. Never invent BIS standard numbers, "
            "clause numbers, amendments, or QCO orders. Always cite exact sources in brackets, "
            "e.g. [IS 10322 (Part 5/Sec 3): 2012] or [sample_led_street_light_tender.pdf, Page 3]. "
            "If the context does not cover part of the question, explicitly state what evidence is missing.",
        ),
        (
            "human",
            "Procurement Query:\n{query}\n\nRetrieved Grounded Evidence:\n{context}\n\nProvide a concise, cited response:",
        ),
    ]
)


def _call_gemini(prompt_text: str, api_key: str) -> str | None:
    if not api_key:
        return None
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt_text}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 600},
    }
    try:
        with httpx.Client(timeout=10.0) as client:
            res = client.post(url, json=payload)
            if res.status_code != 200:
                return None
            data = res.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return None
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(str(p.get("text", "")) for p in parts).strip()
            return text or None
    except Exception:  # noqa: BLE001
        return None


def _build_extractive_answer(
    query: str,
    citations: list[RagCitation],
    std_rows: list[dict[str, Any]],
    missing_evidence: list[str],
) -> str:
    lines: list[str] = []
    if std_rows:
        top = std_rows[0]
        lines.append(
            f"Primary applicable standard identified: [{top['standard_number']}] — {top['title']} "
            f"(Category: {top['category']}, Edition: {top['edition']}, Status: {top['status']})."
        )
        if top.get("qco_mandatory"):
            lines.append(
                f"Statutory Certification: Mandatory under {top['certification_scheme']} "
                f"[{top['standard_number']}]."
            )
        if len(std_rows) > 1:
            others = ", ".join(f"[{r['standard_number']}]" for r in std_rows[1:3])
            lines.append(f"Related / companion standards retrieved: {others}.")

    chunk_cites = [c for c in citations if c.source_type == "tender_document_chunk"]
    if chunk_cites:
        c0 = chunk_cites[0]
        lines.append(
            f"Supporting tender document passage [{c0.source_id}, Page {c0.page_number}]: "
            f"\"{c0.excerpt[:220]}\""
        )

    if missing_evidence:
        lines.append("Missing or unverified evidence: " + "; ".join(missing_evidence))

    return "\n".join(lines).strip()


def run_grounded_rag(
    query: str,
    top_k: int = 4,
    chunk_top_k: int = 3,
    gemini_api_key: str | None = None,
    abstention_threshold: float | None = None,
) -> RagQueryResponse:
    t0 = time.perf_counter()
    threshold = (
        abstention_threshold
        if abstention_threshold is not None
        else settings.rag_abstention_threshold
    )

    ret = retriever.search(
        query=query,
        top_k=top_k,
        mode="hybrid",
        include_chunks=True,
        chunk_top_k=chunk_top_k,
    )

    max_sem_std = max((r.semantic_score for r in ret.results), default=0.0)
    max_sem_chunk = max((c.similarity_score for c in ret.evidence_chunks), default=0.0)
    max_semantic = round(max(max_sem_std, max_sem_chunk), 4)

    # Abstention Gate: refuse to fabricate standards when query is out-of-domain / unsupported
    if max_semantic < threshold:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return RagQueryResponse(
            success=True,
            query=query,
            mode="abstained",
            abstained=True,
            abstention_reason=(
                f"Maximum semantic similarity ({max_semantic:.4f}) is below the grounding threshold "
                f"({threshold:.2f}). Insufficient evidence in the indexed BIS standards and tender corpus."
            ),
            answer=(
                "Abstaining: No sufficiently relevant Indian Standard or tender evidence was found in the "
                "curated corpus for this query. Please provide more technical procurement specifications "
                "or verify directly on manakonline.in."
            ),
            citations=[],
            missing_evidence=[
                "No Indian Standard in the 23-standard corpus exceeded the semantic similarity threshold.",
                "No supporting tender PDF passage matched the query reliably.",
            ],
            max_semantic_score=max_semantic,
            abstention_threshold=threshold,
            llm_used=False,
            llm_provider=None,
            latency_ms=latency_ms,
        )

    # Filter citations to those with meaningful semantic relevance
    relevant_stds = [r for r in ret.results if r.semantic_score >= max(0.28, threshold * 0.8)]
    if not relevant_stds and ret.results:
        relevant_stds = ret.results[:1]

    relevant_chunks = [c for c in ret.evidence_chunks if c.similarity_score >= 0.30]

    lc_docs: list[Document] = []
    citations: list[RagCitation] = []
    std_dicts: list[dict[str, Any]] = []

    for r in relevant_stds:
        std_dicts.append(r.model_dump())
        lc_docs.append(
            Document(
                page_content=f"{r.standard_number} — {r.title}. Scope: {r.scope}",
                metadata={
                    "source_type": "indian_standard",
                    "source_id": r.standard_number,
                    "edition": r.edition,
                    "status": r.status,
                },
            )
        )
        citations.append(
            RagCitation(
                source_type="indian_standard",
                source_id=r.standard_number,
                standard_number=r.standard_number,
                edition=r.edition,
                page_number=None,
                excerpt=r.scope[:240],
                semantic_score=r.semantic_score,
                hybrid_score=r.hybrid_score,
            )
        )

    for ch in relevant_chunks:
        lc_docs.append(
            Document(
                page_content=ch.text,
                metadata={
                    "source_type": "tender_document_chunk",
                    "source_id": ch.source_doc,
                    "page_number": ch.page_number,
                },
            )
        )
        citations.append(
            RagCitation(
                source_type="tender_document_chunk",
                source_id=ch.source_doc,
                standard_number=None,
                edition=None,
                page_number=ch.page_number,
                excerpt=ch.text[:240],
                semantic_score=ch.similarity_score,
                hybrid_score=None,
            )
        )

    missing_evidence: list[str] = []
    if not relevant_chunks:
        missing_evidence.append("No matching page passage found in uploaded tender specimen PDFs.")
    if relevant_stds and not any(r.qco_mandatory for r in relevant_stds):
        missing_evidence.append("Top retrieved standard is a code/test specification rather than a mandatory QCO product mark.")

    context_blocks = []
    for doc in lc_docs:
        m = doc.metadata
        if m["source_type"] == "indian_standard":
            header = f"[Standard: {m['source_id']} | Edition: {m['edition']} | Status: {m['status']}]"
        else:
            header = f"[Document: {m['source_id']} | Page: {m['page_number']}]"
        context_blocks.append(f"{header}\n{doc.page_content}")
    context_str = "\n\n".join(context_blocks)

    api_key = (gemini_api_key or settings.gemini_api_key or "").strip()
    llm_answer = None
    llm_used = False
    llm_provider = None

    if api_key:
        formatted_messages = RAG_PROMPT.format_messages(query=query, context=context_str)
        prompt_text = "\n\n".join(str(m.content) for m in formatted_messages)
        candidate_answer = _call_gemini(prompt_text, api_key)
        # Grounding guard: verify answer actually references at least one retrieved source
        if candidate_answer and any(c.source_id.split(":")[0] in candidate_answer for c in citations):
            llm_answer = candidate_answer
            llm_used = True
            llm_provider = f"google-gemini ({settings.gemini_model})"

    if llm_answer:
        final_answer = llm_answer
        mode = "llm_grounded"
    else:
        final_answer = _build_extractive_answer(query, citations, std_dicts, missing_evidence)
        mode = "retrieval_extractive"

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return RagQueryResponse(
        success=True,
        query=query,
        mode=mode,
        abstained=False,
        abstention_reason=None,
        answer=final_answer,
        citations=citations,
        missing_evidence=missing_evidence,
        max_semantic_score=max_semantic,
        abstention_threshold=threshold,
        llm_used=llm_used,
        llm_provider=llm_provider,
        latency_ms=latency_ms,
    )
