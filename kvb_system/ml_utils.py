"""
ml_utils.py
-----------
Loads the trained FFNN (data/model.pkl) and exposes predict_eligibility()
used by the Flask routes. If the model file is missing (e.g. first run
before scripts/train_model.py has been executed), predictions gracefully
fall back to "N/A" and only the rule-based verdict is shown.
"""
import os
import joblib
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(HERE, "data", "model.pkl")

_model_bundle = None


def _load():
    global _model_bundle
    if _model_bundle is None and os.path.exists(MODEL_PATH):
        _model_bundle = joblib.load(MODEL_PATH)
    return _model_bundle


def model_available() -> bool:
    return os.path.exists(MODEL_PATH)


def predict_eligibility(applicant: dict):
    """
    applicant needs: Gender, English Grade, Kiswahili Grade, Biology Grade,
    Chemistry Grade, Mathematics Grade, Physics Grade, Agriculture Grade,
    Qualification Level, Institution Approved, KCSE Year

    Returns (predicted_label: str, confidence: float) or (None, None) if
    the model isn't trained yet.
    """
    bundle = _load()
    if bundle is None:
        return None, None

    pipeline = bundle["pipeline"]
    label_encoder = bundle["label_encoder"]
    cat_feats = bundle["categorical_features"]
    num_feats = bundle["numeric_features"]

    row = {}
    for c in cat_feats:
        row[c] = str(applicant.get(c, ""))
    for c in num_feats:
        row[c] = applicant.get(c, 0)

    X = pd.DataFrame([row])
    proba = pipeline.predict_proba(X)[0]
    pred_idx = proba.argmax()
    label = label_encoder.inverse_transform([pred_idx])[0]
    confidence = float(proba[pred_idx])
    return label, round(confidence, 4)
