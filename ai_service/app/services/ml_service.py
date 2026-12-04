"""
Phase D: Runtime Scikit-learn ML Classification & Specification Anomaly Service
Loads persisted domain_classifier.joblib and spec_anomaly_detector.joblib artifacts
plus measured evaluation metrics from experiments/results/ml_evaluation.json.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.schemas.ml import (
    AnomalyAssessment,
    ClassProbability,
    MlClassifyResponse,
)

AI_SERVICE_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = AI_SERVICE_DIR.parent
MODELS_DIR = AI_SERVICE_DIR / "models"
CLASSIFIER_PATH = MODELS_DIR / "domain_classifier.joblib"
ANOMALY_PATH = MODELS_DIR / "spec_anomaly_detector.joblib"
ML_EVAL_PATH = REPO_ROOT / "experiments" / "results" / "ml_evaluation.json"
PYTORCH_EVAL_PATH = REPO_ROOT / "experiments" / "results" / "pytorch_probe_experiment.json"
RETRIEVAL_EVAL_PATH = REPO_ROOT / "experiments" / "results" / "retrieval_benchmark.json"
RAG_EVAL_PATH = REPO_ROOT / "experiments" / "results" / "rag_evaluation.json"

UNCERTAINTY_THRESHOLD = 0.45


def extract_structural_features_single(text: str) -> dict[str, int]:
    s = str(text or "")
    lower = s.lower()
    words = s.split()
    is_refs = re.findall(r"\bIS(?:/IEC)?\s+\d+", s, flags=re.IGNORECASE)
    return {
        "word_count": len(words),
        "char_count": len(s),
        "is_ref_count": len(is_refs),
        "has_testing_clause": int(any(k in lower for k in ("test", "nabl", "compressive", "hydrostatic", "tensile", "type test"))),
        "has_cert_clause": int(any(k in lower for k in ("bis", "isi", "crs", "qco", "bee", "cml"))),
        "has_numeric_rating": int(bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:w|kw|mw|hp|kv|kva|mva|mpa|v|mm|hz)\b", lower))),
    }


class MlPredictionService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loaded = False
        self.classifier = None
        self.anomaly_detector = None

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            if not CLASSIFIER_PATH.exists() or not ANOMALY_PATH.exists():
                raise FileNotFoundError(
                    "Trained ML models not found. Run experiments/prepare_ml_dataset.py and experiments/train_evaluate_ml.py first."
                )
            self.classifier = joblib.load(CLASSIFIER_PATH)
            self.anomaly_detector = joblib.load(ANOMALY_PATH)
            self._loaded = True

    def get_status(self) -> dict[str, Any]:
        return {
            "available": CLASSIFIER_PATH.exists() and ANOMALY_PATH.exists(),
            "loaded": self._loaded,
            "classifier_artifact": CLASSIFIER_PATH.name if CLASSIFIER_PATH.exists() else None,
            "anomaly_artifact": ANOMALY_PATH.name if ANOMALY_PATH.exists() else None,
            "uncertainty_threshold": UNCERTAINTY_THRESHOLD,
        }

    def classify_and_audit(self, text: str) -> MlClassifyResponse:
        self.ensure_loaded()
        clean_text = text.strip()

        probs = self.classifier.predict_proba([clean_text])[0]
        classes = list(self.classifier.classes_)
        paired = sorted(
            zip(classes, probs),
            key=lambda x: float(x[1]),
            reverse=True,
        )
        top_domain, top_prob = str(paired[0][0]), float(paired[0][1])

        feats = extract_structural_features_single(clean_text)
        feat_df = pd.DataFrame([feats])
        iso_pred = int(self.anomaly_detector.predict(feat_df)[0])
        iso_score = float(self.anomaly_detector.decision_function(feat_df)[0])
        is_outlier = iso_pred == -1

        completeness_checks = [
            feats["is_ref_count"] > 0,
            feats["has_testing_clause"] > 0,
            feats["has_cert_clause"] > 0,
            feats["has_numeric_rating"] > 0 or feats["word_count"] >= 20,
        ]
        completeness_ratio = round(sum(1 for c in completeness_checks if c) / len(completeness_checks), 2)
        is_sparse = feats["word_count"] < 12 or completeness_ratio < 0.5

        missing_hints = []
        if feats["word_count"] < 12:
            missing_hints.append("very short specification")
        if feats["is_ref_count"] == 0:
            missing_hints.append("no IS code cited")
        if feats["has_testing_clause"] == 0:
            missing_hints.append("no testing clause")
        if feats["has_cert_clause"] == 0:
            missing_hints.append("no BIS/QCO clause")

        if is_sparse:
            interp = (
                "Underspecified procurement input detected"
                + (f" ({', '.join(missing_hints)})." if missing_hints else ".")
            )
        elif is_outlier:
            interp = "Passes directional completeness checks; differs statistically in length/density from the 120-word PDF training chunks (IsolationForest outlier)."
        else:
            interp = "Meets directional completeness checks and falls within the normal structural distribution."

        return MlClassifyResponse(
            success=True,
            model_name="tfidf_logreg",
            predicted_domain=top_domain,
            confidence_probability=round(top_prob, 4),
            uncertain=top_prob < UNCERTAINTY_THRESHOLD,
            uncertainty_threshold=UNCERTAINTY_THRESHOLD,
            top_probabilities=[
                ClassProbability(domain=str(d), probability=round(float(p), 4))
                for d, p in paired[:4]
            ],
            anomaly_assessment=AnomalyAssessment(
                is_underspecified_sparse=is_sparse,
                is_distribution_outlier=is_outlier,
                completeness_ratio=completeness_ratio,
                decision_score=round(iso_score, 4),
                features=feats,
                interpretation=interp,
            ),
        )

    def get_experiment_reports(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if RETRIEVAL_EVAL_PATH.exists():
            out["retrieval"] = json.loads(RETRIEVAL_EVAL_PATH.read_text(encoding="utf-8"))
        if ML_EVAL_PATH.exists():
            out["classification_and_anomaly"] = json.loads(ML_EVAL_PATH.read_text(encoding="utf-8"))
        if PYTORCH_EVAL_PATH.exists():
            out["pytorch_probe"] = json.loads(PYTORCH_EVAL_PATH.read_text(encoding="utf-8"))
        if RAG_EVAL_PATH.exists():
            out["rag"] = json.loads(RAG_EVAL_PATH.read_text(encoding="utf-8"))
        return out


ml_service = MlPredictionService()
