"""BentoML service for churn scoring. Loads the champion model from the MLflow registry at startup and
reads the customer's current features from the Feast online store at request time, so serving uses the
exact features the model was trained on. A caller passes only a customer_id; the platform owns the
features.
"""

from __future__ import annotations

import os
import sys

import bentoml
import mlflow
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from feature_repo.features import FEATURES

FEATURE_COLS = [f.split(":")[1] for f in FEATURES]
MLFLOW_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
REPO = os.environ.get("FEAST_REPO", "feature_repo")


@bentoml.service(name="churn-scorer", resources={"cpu": "1"}, traffic={"timeout": 10})
class ChurnScorer:
    def __init__(self) -> None:
        mlflow.set_tracking_uri(MLFLOW_URI)
        # The champion alias means serving follows promotions without a redeploy of the code. Load the
        # native LightGBM model so we can return a calibrated probability (predict_proba), not just a class.
        self.model = mlflow.lightgbm.load_model("models:/churn-model@champion")
        self.model_version = mlflow.MlflowClient().get_model_version_by_alias("churn-model", "champion").version
        from feast import FeatureStore

        self.store = FeatureStore(repo_path=REPO)

    @bentoml.api
    def predict(self, customer_id: str) -> dict:
        rows = self.store.get_online_features(features=FEATURES, entity_rows=[{"customer_id": customer_id}]).to_dict()
        if rows.get(FEATURE_COLS[0], [None])[0] is None:
            return {"customer_id": customer_id, "error": "unknown customer (no online features)"}
        x = pd.DataFrame({c: [rows[c][0]] for c in FEATURE_COLS})
        churn_proba = float(self.model.predict_proba(x)[0][1])
        return {
            "customer_id": customer_id,
            "churn_probability": round(churn_proba, 4),
            "decision": "retain-offer" if churn_proba >= 0.5 else "monitor",
            "model_version": self.model_version,
            "features": {c: rows[c][0] for c in FEATURE_COLS},
        }

    @bentoml.api
    def health(self) -> dict:
        return {"status": "ok", "model_version": self.model_version}
