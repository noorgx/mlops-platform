# ADR 0002: MLflow registry with a champion alias

## Status
Accepted

## Context
Retraining runs often. Something must decide which model version serving uses, and that decision must be auditable (which run, which metrics, when).

## Decision
Every training run logs to MLflow and registers a new version of `churn-model`. A version becomes `champion` only if its AUC beats the current champion (`promote_if_better`). Serving loads `models:/churn-model@champion`, so a promotion changes production without a code deploy, and a worse model never reaches production.

## Consequences
- Governance is explicit: the drift-triggered retrain on worse data did not promote (AUC 0.7397 <= 0.7400), so the better model stayed live.
- Rollback is moving the alias back to a prior version.
- MLflow backend is Postgres; artifacts go to a local dir (S3 in the cloud).
