"""Drift monitor. Compares a batch of production data to the training reference with Evidently, and if too
many features have drifted, triggers a retraining run on the combined data: the closed MLOps loop. Writes a
drift summary (and an Evidently HTML report when the library supports it) so an operator can see what moved.

Run: python -m pipelines.drift data/current_drifted.parquet
"""

from __future__ import annotations

import json
import os
import sys

import pandas as pd

FEATURES = ["tenure_months", "monthly_charge", "support_tickets", "payment_failures", "autopay", "contract_code"]
DRIFT_SHARE_THRESHOLD = 0.4  # retrain when more than 40% of features drift


def population_stability_index(ref: pd.Series, cur: pd.Series, bins: int = 10) -> float:
    """PSI between two distributions; a standard drift measure. >0.2 is a meaningful shift."""
    import numpy as np

    quantiles = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(quantiles) < 3:
        return 0.0
    ref_pct = np.histogram(ref, quantiles)[0] / len(ref)
    cur_pct = np.histogram(cur, quantiles)[0] / len(cur)
    ref_pct = np.clip(ref_pct, 1e-4, None)
    cur_pct = np.clip(cur_pct, 1e-4, None)
    return float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))


def evidently_report(ref: pd.DataFrame, cur: pd.DataFrame, out_html: str) -> bool:
    """Best-effort Evidently HTML report; the PSI drift decision does not depend on it."""
    try:
        from evidently import DataDefinition, Dataset, Report
        from evidently.presets import DataDriftPreset

        cols = FEATURES
        schema = DataDefinition(numerical_columns=cols)
        rep = Report([DataDriftPreset()])
        snap = rep.run(Dataset.from_pandas(cur[cols], data_definition=schema), Dataset.from_pandas(ref[cols], data_definition=schema))
        snap.save_html(out_html)
        return True
    except Exception as e:
        print(f"evidently report skipped: {e}")
        return False


def monitor(current_path: str, reference_path: str = "data/reference.parquet") -> dict:
    ref = pd.read_parquet(reference_path)
    cur = pd.read_parquet(current_path)
    per_feature = {f: round(population_stability_index(ref[f].astype(float), cur[f].astype(float)), 4) for f in FEATURES}
    drifted = {f: psi for f, psi in per_feature.items() if psi > 0.2}
    drift_share = len(drifted) / len(FEATURES)
    os.makedirs("reports", exist_ok=True)
    html_ok = evidently_report(ref, cur, "reports/drift.html")
    summary = {
        "current": os.path.basename(current_path),
        "psi_per_feature": per_feature,
        "drifted_features": list(drifted),
        "drift_share": round(drift_share, 3),
        "threshold": DRIFT_SHARE_THRESHOLD,
        "retrain_triggered": drift_share > DRIFT_SHARE_THRESHOLD,
        "evidently_html": "reports/drift.html" if html_ok else None,
    }
    with open("reports/drift-summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({k: v for k, v in summary.items() if k != "psi_per_feature"}, indent=2))
    print("PSI per feature:", per_feature)

    if summary["retrain_triggered"]:
        print(f"\n[!] drift share {drift_share:.2f} > {DRIFT_SHARE_THRESHOLD}: retraining on reference + current")
        combined = "data/retrain_combined.parquet"
        pd.concat([ref, cur], ignore_index=True).to_parquet(combined, index=False)
        from pipelines.train import train

        result = train(combined)
        summary["retrain_result"] = result
        print(f"[+] retrain: {result}")
    return summary


if __name__ == "__main__":
    sys.exit(0 if monitor(sys.argv[1] if len(sys.argv) > 1 else "data/current_drifted.parquet") else 1)
