# ADR 0003: Prefect for pipeline orchestration

## Status
Accepted

## Context
The training pipeline has ordered steps (load features, train, promote) that need retries and a schedule, but the lab must also run the pipeline as a plain Python call without a server.

## Decision
Use Prefect flows/tasks, with a try/except fallback so `@flow`/`@task` degrade to plain functions when Prefect is absent. The drift monitor calls the same `train()` function directly to retrain.

## Consequences
- Same code runs under a Prefect worker (schedule, retries, UI) or standalone.
- No hard dependency on a running Prefect server for the core loop.
