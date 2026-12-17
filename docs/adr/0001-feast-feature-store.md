# ADR 0001: Feast for the feature store

## Status
Accepted

## Context
Training and serving must use the same features, or the model sees one distribution offline and another online (training/serving skew). Churn features are computed from event data with timestamps, so training must join features as they were at each label's time, not as they are now.

## Decision
Use Feast. Offline store is the file provider (parquet) for point-in-time joins; online store is sqlite locally, Redis in the cloud. One `FEATURES` list in `feature_repo/features.py` is imported by both the training pipeline and the serving service, so the column set can never drift between them.

## Consequences
- Point-in-time correctness is handled by `get_historical_features`, not hand-written joins.
- `feast materialize` pushes the latest feature values to the online store; serving reads by `customer_id` in one call.
- Adds a registry (`registry.db`) to keep in sync; small cost for a lab, worth it for the skew guarantee.
