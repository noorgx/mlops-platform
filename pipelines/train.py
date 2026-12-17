"""Training pipeline (Prefect flow). Pulls point-in-time-correct features from Feast, trains a LightGBM
churn model, logs everything to MLflow, registers the model, and promotes it to the `champion` alias only
if it beats the current champion on AUC. Training and serving read the exact same Feast features.

Run: python -m pipelines.train            (or triggered by the drift monitor on retraining)
"""

from __future__ import annotations

import os
import sys

import lightgbm as lgb
import mlflow
import pandas as pd
from mlflow.tracking import MlflowClient
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split

try:
    from prefect import flow, task
except ImportError:  # the flow still runs as plain functions without Prefect installed
    def flow(fn=None, **_):  # type: ignore
        return fn if fn else (lambda f: f)

    def task(fn=None, **_):  # type: ignore
        return fn if fn else (lambda f: f)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from feature_repo.features import FEATURES

MODEL_NAME = "churn-model"
FEATURE_COLS = [f.split(":")[1] for f in FEATURES]


@task
def load_training_frame(reference: str) -> pd.DataFrame:
    """Entity dataframe + labels joined to Feast historical features (point-in-time correct)."""
    from feast import FeatureStore

    df = pd.read_parquet(reference)
    entity_df = df[["customer_id", "event_timestamp"]].copy()
    store = FeatureStore(repo_path="feature_repo")
    feat = store.get_historical_features(entity_df=entity_df, features=FEATURES).to_df()
    merged = feat.merge(df[["customer_id", "event_timestamp", "churn"]], on=["customer_id", "event_timestamp"])
    return merged


@task
def train_and_log(df: pd.DataFrame, reference: str) -> tuple[str, float]:
    x = df[FEATURE_COLS]
    y = df["churn"]
    x_tr, x_te, y_tr, y_te = train_test_split(x, y, test_size=0.2, stratify=y, random_state=7)
    model = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=31, subsample=0.8, random_state=7, verbose=-1)
    model.fit(x_tr, y_tr)
    proba = model.predict_proba(x_te)[:, 1]
    preds = (proba >= 0.5).astype(int)
    metrics = {
        "auc": float(roc_auc_score(y_te, proba)),
        "accuracy": float(accuracy_score(y_te, preds)),
        "f1": float(f1_score(y_te, preds)),
        "churn_rate": float(y.mean()),
        "rows": len(df),
    }
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    mlflow.set_experiment("churn")
    with mlflow.start_run() as run:
        mlflow.log_params({"n_estimators": 300, "learning_rate": 0.05, "features": ",".join(FEATURE_COLS), "reference": os.path.basename(reference)})
        mlflow.log_metrics(metrics)
        mlflow.lightgbm.log_model(model, name="model", registered_model_name=MODEL_NAME, input_example=x_te.head(3))
        run_id = run.info.run_id
    print(f"run {run_id}: AUC {metrics['auc']:.4f}, accuracy {metrics['accuracy']:.4f}, f1 {metrics['f1']:.4f}")
    return run_id, metrics["auc"]


@task
def promote_if_better(run_id: str, auc: float) -> bool:
    """Promote the new version to `champion` only if it beats the current champion's AUC."""
    client = MlflowClient()
    new_version = next(v.version for v in client.search_model_versions(f"name='{MODEL_NAME}'") if v.run_id == run_id)
    try:
        champ = client.get_model_version_by_alias(MODEL_NAME, "champion")
        champ_auc = client.get_run(champ.run_id).data.metrics.get("auc", 0.0)
    except Exception:
        champ_auc = -1.0
    if auc > champ_auc:
        client.set_registered_model_alias(MODEL_NAME, "champion", new_version)
        print(f"promoted version {new_version} to champion (AUC {auc:.4f} > {champ_auc:.4f})")
        return True
    print(f"kept current champion (new AUC {auc:.4f} <= champion {champ_auc:.4f})")
    return False


@flow(name="train-churn")
def train(reference: str = "data/reference.parquet") -> dict:
    df = load_training_frame(reference)
    run_id, auc = train_and_log(df, reference)
    promoted = promote_if_better(run_id, auc)
    return {"run_id": run_id, "auc": auc, "promoted": promoted}


if __name__ == "__main__":
    ref = sys.argv[1] if len(sys.argv) > 1 else "data/reference.parquet"
    print(train(ref))
