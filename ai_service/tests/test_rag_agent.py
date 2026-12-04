from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_rag_query_returns_grounded_citations_in_domain():
    res = client.post(
        "/rag/query",
        json={
            "query": "100W outdoor LED street lights with IP66 waterproof enclosure and 10kV surge protection",
            "top_k": 4,
            "chunk_top_k": 3,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["abstained"] is False
    assert data["mode"] in ("retrieval_extractive", "llm_grounded")
    assert len(data["citations"]) >= 1
    assert any("10322" in (c.get("standard_number") or "") for c in data["citations"])
    assert "[IS 10322" in data["answer"]


def test_rag_query_abstains_on_out_of_domain_query():
    res = client.post(
        "/rag/query",
        json={
            "query": "catering buffet lunch boxes and banquet event tent rental services",
            "top_k": 4,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["abstained"] is True
    assert data["mode"] == "abstained"
    assert data["citations"] == []
    assert "abstaining" in data["answer"].lower()


def test_langgraph_agent_clarification_path_and_approval_gate():
    # 1. Underspecified query triggers clarification without guessing
    clarify_res = client.post(
        "/agent/analyze",
        json={"query": "We need a water pump"},
    )
    assert clarify_res.status_code == 200
    c_data = clarify_res.json()
    assert c_data["status"] == "clarification_required"
    assert len(c_data["clarification_questions"]) >= 1
    assert len(c_data["agent_trace"]) == 1

    # 2. Outdated cement citation without human_approved_export stops at human approval gate
    gate_res = client.post(
        "/agent/analyze",
        json={
            "query": "Supply 53 grade ordinary portland cement per IS 12269:1987 for concrete bridge construction.",
            "human_approved_export": False,
        },
    )
    assert gate_res.status_code == 200
    g_data = gate_res.json()
    assert g_data["status"] == "awaiting_human_approval"
    assert g_data["compliance_report"]["export_ready"] is False
    assert any(a["recommended_replacement"] == "IS 269: 2015" for a in g_data["version_alerts"])
    assert len(g_data["agent_trace"]) == 4

    # 3. With explicit human approval, report completes
    ok_res = client.post(
        "/agent/analyze",
        json={
            "query": "Supply 53 grade ordinary portland cement per IS 269: 2015 with IS 4031 compressive testing and valid BIS ISI license.",
            "human_approved_export": True,
        },
    )
    assert ok_res.status_code == 200
    o_data = ok_res.json()
    assert o_data["status"] == "completed"
    assert o_data["compliance_report"]["export_ready"] is True
