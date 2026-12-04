from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ml_classify_predicts_domain_and_flags_sparse_anomaly():
    detailed = client.post(
        "/ml/classify",
        json={
            "text": "Supply of 100W Outdoor LED Street Light luminaire per IS 10322 (Part 5/Sec 3): 2012, IP66 enclosure, 10kV surge protection, NABL type test per IS 16107, and valid BIS CRS certificate."
        },
    )
    assert detailed.status_code == 200
    d_data = detailed.json()
    assert d_data["predicted_domain"] == "Lighting & Luminaires"
    assert 0.0 <= d_data["confidence_probability"] <= 1.0
    assert d_data["anomaly_assessment"]["is_underspecified_sparse"] is False
    assert d_data["anomaly_assessment"]["completeness_ratio"] == 1.0

    sparse = client.post("/ml/classify", json={"text": "We need water pump."})
    assert sparse.status_code == 200
    s_data = sparse.json()
    assert s_data["predicted_domain"] == "Pumps & Water Supply"
    assert s_data["anomaly_assessment"]["is_underspecified_sparse"] is True
    assert s_data["anomaly_assessment"]["completeness_ratio"] < 0.5


def test_ml_metrics_serves_real_evaluated_experiments():
    res = client.get("/ml/metrics")
    assert res.status_code == 200
    payload = res.json()
    assert payload["success"] is True
    assert "classification_and_anomaly" in payload["experiments"]
    assert "retrieval" in payload["experiments"]
    cls_eval = payload["experiments"]["classification_and_anomaly"]
    assert len(cls_eval["model_comparison"]) >= 4
    assert cls_eval["dataset"]["heldout_eval_samples"] == 30
