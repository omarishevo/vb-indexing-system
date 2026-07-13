"""
train_model.py
---------------
Trains a Feed Forward Neural Network (MLPClassifier) on the extended
dataset to predict Eligibility, using: Gender, KCSE Year, the seven subject
grades, Qualification Level, and Institution Approved as features.

The FFNN is a SECONDARY / supporting signal in this system -- the
rule-based engine (rules.py) is always run first and is authoritative.
The FFNN's predicted probability is surfaced to admins as an extra
"model confidence" indicator alongside the rule-based verdict.

Run:
    python scripts/train_model.py
Outputs:
    data/model.pkl   (dict containing the trained pipeline + label encoder + feature list)
"""
import os
import sys
import joblib
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler, LabelEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import classification_report, accuracy_score

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_CSV = os.path.join(HERE, "data", "extended_dataset.csv")
MODEL_PATH = os.path.join(HERE, "data", "model.pkl")

CATEGORICAL_FEATURES = [
    "Gender", "English Grade", "Kiswahili Grade", "Biology Grade",
    "Chemistry Grade", "Mathematics Grade", "Physics Grade",
    "Agriculture Grade", "Qualification Level", "Institution Approved",
]
NUMERIC_FEATURES = ["KCSE Year"]
TARGET = "Eligibility"


def main():
    if not os.path.exists(DATA_CSV):
        print("Extended dataset not found. Run scripts/extend_dataset.py first.")
        sys.exit(1)

    df = pd.read_csv(DATA_CSV)
    df = df.dropna(subset=[TARGET])

    X = df[CATEGORICAL_FEATURES + NUMERIC_FEATURES].copy()
    for c in CATEGORICAL_FEATURES:
        X[c] = X[c].astype(str)
    y = df[TARGET]

    label_encoder = LabelEncoder()
    y_enc = label_encoder.fit_transform(y)

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
            ("num", StandardScaler(), NUMERIC_FEATURES),
        ]
    )

    ffnn = MLPClassifier(
        hidden_layer_sizes=(64, 32),
        activation="relu",
        solver="adam",
        alpha=1e-4,
        max_iter=500,
        random_state=42,
    )

    pipeline = Pipeline(steps=[("preprocess", preprocessor), ("ffnn", ffnn)])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc, test_size=0.2, random_state=42, stratify=y_enc
    )

    print("Training Feed Forward Neural Network ...")
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"Test accuracy: {acc:.4f}")
    print(classification_report(y_test, y_pred, target_names=label_encoder.classes_))

    joblib.dump(
        {
            "pipeline": pipeline,
            "label_encoder": label_encoder,
            "categorical_features": CATEGORICAL_FEATURES,
            "numeric_features": NUMERIC_FEATURES,
        },
        MODEL_PATH,
    )
    print(f"Saved trained model -> {MODEL_PATH}")


if __name__ == "__main__":
    main()
