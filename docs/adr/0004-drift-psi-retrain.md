# ADR 0004: PSI drift detection drives retraining

## Status
Accepted

## Context
The model must retrain when production data moves away from the training distribution, not on a fixed timer. The signal must be explainable (which feature moved, how far).

## Decision
Compute Population Stability Index (PSI) per feature between the training reference and a production batch. A feature with PSI > 0.2 counts as drifted; when more than 40% of features drift, retrain on reference + current. Evidently produces an HTML report for the operator; the retrain decision uses PSI so it does not depend on Evidently's changing API.

## Consequences
- Clean batch: drift share 0.0, no retrain. Drifted batch: share 0.5 (monthly_charge, support_tickets, payment_failures), retrain fires.
- Thresholds (0.2, 0.4) are config, tuned per feature set.
- Retrain still goes through champion gating, so drift cannot push a worse model live.
