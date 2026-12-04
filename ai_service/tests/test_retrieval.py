from fastapi.testclient import TestClient

from app.main import app
from app.services.retrieval_service import retriever

client = TestClient(app)


def test_hybrid_semantic_retrieval_finds_paraphrased_standard():
    res = client.post(
        "/retrieve",
        json={
            "query": "transient overvoltage suppression and dust-water ingress sealing for outdoor roadway illumination",
            "top_k": 5,
            "mode": "hybrid",
            "include_chunks": True,
            "chunk_top_k": 3,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["faiss_enabled"] is True
    assert data["total_indexed_standards"] == 23
    assert data["total_indexed_chunks"] > 0
    assert len(data["results"]) == 5

    top_numbers = [r["standard_number"] for r in data["results"][:3]]
    assert any("10322" in s or "15885" in s or "60529" in s for s in top_numbers)
    assert len(data["evidence_chunks"]) >= 1
    for chunk in data["evidence_chunks"]:
        assert chunk["page_number"] >= 1
        assert chunk["source_doc"].endswith(".pdf")


def test_metadata_filters_qco_and_category():
    res = client.post(
        "/retrieve",
        json={
            "query": "industrial safety protection equipment",
            "top_k": 10,
            "mode": "semantic",
            "filters": {
                "category": "Personal Protective Equipment",
                "qco_only": True,
                "exclude_superseded": True,
            },
            "include_chunks": False,
        },
    )
    assert res.status_code == 200
    results = res.json()["results"]
    assert len(results) == 3
    for r in results:
        assert r["category"] == "Personal Protective Equipment"
        assert r["qco_mandatory"] is True
        assert r["status"] not in ("Superseded", "Withdrawn")


def test_capabilities_reports_semantic_retrieval_after_load():
    retriever.ensure_loaded()
    res = client.get("/capabilities")
    assert res.status_code == 200
    sem = res.json()["semantic_retrieval"]
    assert sem["initialized"] is True
    assert sem["faiss_available"] is True
    assert sem["indexed_standards_count"] == 23
