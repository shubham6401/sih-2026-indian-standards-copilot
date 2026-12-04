from pydantic import BaseModel, Field


class MlClassifyRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=15000)


class ClassProbability(BaseModel):
    domain: str
    probability: float


class AnomalyAssessment(BaseModel):
    is_underspecified_sparse: bool
    is_distribution_outlier: bool
    completeness_ratio: float
    decision_score: float
    features: dict[str, int]
    interpretation: str


class MlClassifyResponse(BaseModel):
    success: bool = True
    model_name: str
    predicted_domain: str
    confidence_probability: float
    uncertain: bool
    uncertainty_threshold: float
    top_probabilities: list[ClassProbability] = Field(default_factory=list)
    anomaly_assessment: AnomalyAssessment
    prediction_disclaimer: str = (
        "Supervised ML prediction (Scikit-learn TF-IDF + LogisticRegression) trained on a small prototype corpus; "
        "probability reflects model calibration on 6 procurement domains, not statutory certainty."
    )
