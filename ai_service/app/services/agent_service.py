"""
Phase F: Controlled Multi-Tool Agent Workflow using LangGraph
Implements explicit state transitions, read-only analytical tools,
step/recursion bounds to prevent runaway loops, ambiguity clarification,
and human-approval gating for consequential specification export.
"""

from __future__ import annotations

import re
import time
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.schemas.rag_agent import AgentAnalyzeResponse, AgentTraceStep, RagCitation
from app.services.ml_service import ml_service
from app.services.rag_service import run_grounded_rag
from app.services.retrieval_service import retriever

OUTDATED_RULES = [
    {
        "pattern": r"\bIS\s*8112\b",
        "old_code": "IS 8112: 1989",
        "current_code": "IS 269: 2015",
        "reason": "IS 8112 (43 Grade OPC) was unified into the 6th Revision of IS 269: 2015.",
    },
    {
        "pattern": r"\bIS\s*12269\b",
        "old_code": "IS 12269: 1987",
        "current_code": "IS 269: 2015",
        "reason": "IS 12269 (53 Grade OPC) was unified into IS 269: 2015.",
    },
    {
        "pattern": r"\bIS\s*2147\b",
        "old_code": "IS 2147: 1962",
        "current_code": "IS/IEC 60529: 2001",
        "reason": "IS 2147 was superseded by harmonized IS/IEC 60529: 2001 (IP Codes).",
    },
    {
        "pattern": r"\bIS\s*4984\s*:\s*1995\b",
        "old_code": "IS 4984: 1995",
        "current_code": "IS 4984: 2016",
        "reason": "IS 4984: 2016 mandates PE-80/PE-100 HDPE grades.",
    },
]


class ProcurementAgentState(TypedDict, total=False):
    query: str
    human_approved_export: bool
    max_steps: int
    gemini_api_key: str | None
    step_count: int
    status: Literal["completed", "clarification_required", "abstained", "awaiting_human_approval"]
    clarification_questions: list[str]
    predicted_domain: str | None
    domain_probability: float | None
    is_underspecified_sparse: bool | None
    recommended_standards: list[dict[str, Any]]
    version_alerts: list[dict[str, Any]]
    missing_requirements: list[str]
    citations: list[RagCitation]
    rag_answer: str
    abstained: bool
    compliance_report: dict[str, Any] | None
    trace: list[AgentTraceStep]


def _append_trace(
    state: ProcurementAgentState,
    node: str,
    tool: str,
    status: str,
    summary: str,
    t0: float,
) -> tuple[int, list[AgentTraceStep]]:
    step = int(state.get("step_count", 0)) + 1
    trace = list(state.get("trace") or [])
    trace.append(
        AgentTraceStep(
            step=step,
            node=node,
            tool=tool,
            status=status,
            summary=summary,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
    )
    return step, trace


def node_classify_and_check_ambiguity(state: ProcurementAgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    query = state["query"]
    ml_out = ml_service.classify_and_audit(query)

    lower = query.lower()
    clarifications: list[str] = []

    # Trigger clarification only when input is structurally sparse AND lacks technical specificity
    if ml_out.anomaly_assessment.is_underspecified_sparse and len(query.split()) <= 10:
        if "pump" in lower and not any(w in lower for w in ("submersible", "centrifugal", "monoset", "monobloc", "8034", "8472", "9079")):
            clarifications = [
                "Specify pump type: Submersible (IS 8034), Surface Centrifugal (IS 8472), or Monoset (IS 9079).",
                "Specify motor power rating (e.g., 3 HP, 5 HP, 10 HP) and operating head/discharge.",
            ]
        elif ml_out.anomaly_assessment.features["is_ref_count"] == 0 and ml_out.anomaly_assessment.features["has_numeric_rating"] == 0:
            clarifications = [
                "Provide rated capacity, voltage, grade, or operating dimensions.",
                "Specify intended installation environment (indoor/outdoor) and required testing/certification.",
            ]

    if clarifications:
        step, trace = _append_trace(
            state,
            "classify_and_check_ambiguity",
            "classify_procurement_category()",
            "clarification_needed",
            f"Domain={ml_out.predicted_domain} ({ml_out.confidence_probability:.2f}); sparse input requires clarification.",
            t0,
        )
        return {
            "step_count": step,
            "trace": trace,
            "predicted_domain": ml_out.predicted_domain,
            "domain_probability": ml_out.confidence_probability,
            "is_underspecified_sparse": True,
            "clarification_questions": clarifications,
            "status": "clarification_required",
        }

    step, trace = _append_trace(
        state,
        "classify_and_check_ambiguity",
        "classify_procurement_category()",
        "ok",
        f"Domain={ml_out.predicted_domain} (p={ml_out.confidence_probability:.2f}), completeness={ml_out.anomaly_assessment.completeness_ratio}.",
        t0,
    )
    return {
        "step_count": step,
        "trace": trace,
        "predicted_domain": ml_out.predicted_domain,
        "domain_probability": ml_out.confidence_probability,
        "is_underspecified_sparse": ml_out.anomaly_assessment.is_underspecified_sparse,
        "clarification_questions": [],
    }


def node_retrieve_standards_and_evidence(state: ProcurementAgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    query = state["query"]
    rag_res = run_grounded_rag(
        query=query,
        top_k=4,
        chunk_top_k=3,
        gemini_api_key=state.get("gemini_api_key"),
    )

    if rag_res.abstained:
        step, trace = _append_trace(
            state,
            "retrieve_standards_and_evidence",
            "search_indian_standards() + retrieve_document_evidence()",
            "abstained",
            rag_res.abstention_reason or "Insufficient semantic similarity; abstained.",
            t0,
        )
        return {
            "step_count": step,
            "trace": trace,
            "abstained": True,
            "status": "abstained",
            "rag_answer": rag_res.answer,
            "citations": [],
            "missing_requirements": rag_res.missing_evidence,
            "recommended_standards": [],
        }

    ret = retriever.search(query=query, top_k=4, mode="hybrid", include_chunks=False)
    rec_stds = [
        {
            "standard_number": r.standard_number,
            "title": r.title,
            "category": r.category,
            "edition": r.edition,
            "status": r.status,
            "qco_mandatory": r.qco_mandatory,
            "semantic_score": r.semantic_score,
            "hybrid_score": r.hybrid_score,
        }
        for r in ret.results
        if r.semantic_score >= 0.25
    ]

    step, trace = _append_trace(
        state,
        "retrieve_standards_and_evidence",
        "search_indian_standards() + retrieve_document_evidence()",
        "ok",
        f"Retrieved {len(rec_stds)} standards and {len(rag_res.citations)} grounded citations (mode={rag_res.mode}).",
        t0,
    )
    return {
        "step_count": step,
        "trace": trace,
        "abstained": False,
        "recommended_standards": rec_stds,
        "citations": rag_res.citations,
        "rag_answer": rag_res.answer,
        "missing_requirements": list(rag_res.missing_evidence),
    }


def node_verify_versions_and_gaps(state: ProcurementAgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    query = state["query"]
    lower = query.lower()

    alerts = []
    for rule in OUTDATED_RULES:
        if re.search(rule["pattern"], query, flags=re.IGNORECASE) and rule["current_code"].lower() not in lower:
            alerts.append(
                {
                    "cited": rule["old_code"],
                    "recommended_replacement": rule["current_code"],
                    "reason": rule["reason"],
                }
            )

    gaps = list(state.get("missing_requirements") or [])
    if not any(k in lower for k in ("test", "nabl", "is 16107", "is 4031", "is 1608", "is 11346")):
        gaps.append("No explicit laboratory testing clause detected in procurement text.")
    if not any(k in lower for k in ("bis", "isi", "crs", "qco", "cml", "bee")):
        gaps.append("No mandatory BIS License (CML) or CRS Registration clause detected.")

    step, trace = _append_trace(
        state,
        "verify_versions_and_gaps",
        "compare_standard_versions() + detect_missing_requirements()",
        "warning" if (alerts or gaps) else "ok",
        f"Detected {len(alerts)} version alert(s) and {len(gaps)} missing requirement note(s).",
        t0,
    )
    return {
        "step_count": step,
        "trace": trace,
        "version_alerts": alerts,
        "missing_requirements": list(dict.fromkeys(gaps)),
    }


def node_compile_or_gate_report(state: ProcurementAgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    approved = bool(state.get("human_approved_export", False))

    report = {
        "predicted_domain": state.get("predicted_domain"),
        "recommended_standards_count": len(state.get("recommended_standards") or []),
        "version_alerts_count": len(state.get("version_alerts") or []),
        "missing_requirements_count": len(state.get("missing_requirements") or []),
        "export_ready": approved,
        "summary": state.get("rag_answer", ""),
    }

    if not approved:
        step, trace = _append_trace(
            state,
            "compile_or_gate_report",
            "generate_compliance_report()",
            "awaiting_approval",
            "Draft compliance dossier prepared; formal tender export requires explicit human_approved_export=true.",
            t0,
        )
        return {
            "step_count": step,
            "trace": trace,
            "compliance_report": report,
            "status": "awaiting_human_approval",
        }

    step, trace = _append_trace(
        state,
        "compile_or_gate_report",
        "generate_compliance_report()",
        "ok",
        "Compliance dossier finalized after explicit human approval.",
        t0,
    )
    return {
        "step_count": step,
        "trace": trace,
        "compliance_report": report,
        "status": "completed",
    }


def _route_after_ambiguity(state: ProcurementAgentState) -> str:
    if state.get("status") == "clarification_required":
        return "stop"
    if int(state.get("step_count", 0)) >= int(state.get("max_steps", 8)):
        return "stop"
    return "retrieve"


def _route_after_retrieve(state: ProcurementAgentState) -> str:
    if state.get("abstained"):
        return "stop"
    if int(state.get("step_count", 0)) >= int(state.get("max_steps", 8)):
        return "stop"
    return "verify"


def _build_graph():
    graph = StateGraph(ProcurementAgentState)
    graph.add_node("classify_and_check_ambiguity", node_classify_and_check_ambiguity)
    graph.add_node("retrieve_standards_and_evidence", node_retrieve_standards_and_evidence)
    graph.add_node("verify_versions_and_gaps", node_verify_versions_and_gaps)
    graph.add_node("compile_or_gate_report", node_compile_or_gate_report)

    graph.add_edge(START, "classify_and_check_ambiguity")
    graph.add_conditional_edges(
        "classify_and_check_ambiguity",
        _route_after_ambiguity,
        {"retrieve": "retrieve_standards_and_evidence", "stop": END},
    )
    graph.add_conditional_edges(
        "retrieve_standards_and_evidence",
        _route_after_retrieve,
        {"verify": "verify_versions_and_gaps", "stop": END},
    )
    graph.add_edge("verify_versions_and_gaps", "compile_or_gate_report")
    graph.add_edge("compile_or_gate_report", END)

    return graph.compile()


COMPILED_AGENT = _build_graph()


def run_procurement_agent(
    query: str,
    human_approved_export: bool = False,
    max_steps: int = 8,
    gemini_api_key: str | None = None,
) -> AgentAnalyzeResponse:
    t0 = time.perf_counter()
    initial_state: ProcurementAgentState = {
        "query": query.strip(),
        "human_approved_export": human_approved_export,
        "max_steps": max_steps,
        "gemini_api_key": gemini_api_key,
        "step_count": 0,
        "trace": [],
    }
    final_state = COMPILED_AGENT.invoke(initial_state, config={"recursion_limit": max_steps + 4})
    total_latency = round((time.perf_counter() - t0) * 1000.0, 2)

    return AgentAnalyzeResponse(
        success=True,
        query=query,
        status=final_state.get("status", "completed"),
        clarification_questions=final_state.get("clarification_questions") or [],
        predicted_domain=final_state.get("predicted_domain"),
        domain_probability=final_state.get("domain_probability"),
        is_underspecified_sparse=final_state.get("is_underspecified_sparse"),
        recommended_standards=final_state.get("recommended_standards") or [],
        version_alerts=final_state.get("version_alerts") or [],
        missing_requirements=final_state.get("missing_requirements") or [],
        citations=final_state.get("citations") or [],
        rag_answer=final_state.get("rag_answer") or "",
        compliance_report=final_state.get("compliance_report"),
        requires_human_approval=True,
        human_approved_export=human_approved_export,
        agent_trace=final_state.get("trace") or [],
        total_latency_ms=total_latency,
    )
