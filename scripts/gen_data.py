"""Generate a synthetic but realistic telco-style churn dataset, with a knob to inject drift for the
monitoring demo. Churn depends on tenure, monthly charge, contract type, support tickets and payment
failures, so a trained model finds real signal. Deterministic given the seed."""

from __future__ import annotations

import argparse
import datetime as dt

import numpy as np
import pandas as pd

CONTRACTS = ["month-to-month", "one-year", "two-year"]


def generate(n: int, seed: int, drift: float = 0.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    tenure = rng.integers(0, 72, n)
    # Drift shifts newer customers to higher charges and more month-to-month contracts.
    monthly = np.clip(rng.normal(70 + 25 * drift, 30, n), 15, 200).round(2)
    contract = rng.choice(CONTRACTS, n, p=[0.55 + 0.2 * drift, 0.25 - 0.1 * drift, 0.20 - 0.1 * drift] if drift else [0.55, 0.25, 0.20])
    support_tickets = rng.poisson(1.2 + 1.5 * drift, n)
    payment_failures = rng.poisson(0.3 + 0.8 * drift, n)
    autopay = rng.random(n) > (0.4 + 0.2 * drift)
    # Churn log-odds: short tenure, high charge, month-to-month, tickets and failures raise churn.
    z = (
        -1.5
        - 0.045 * tenure
        + 0.012 * monthly
        + np.where(contract == "month-to-month", 1.1, np.where(contract == "one-year", 0.1, -0.6))
        + 0.25 * support_tickets
        + 0.5 * payment_failures
        - 0.4 * autopay
        + rng.normal(0, 0.5, n)
    )
    churn = (1 / (1 + np.exp(-z)) > rng.random(n)).astype(int)
    now = dt.datetime.now(dt.UTC)
    return pd.DataFrame(
        {
            "customer_id": [f"c{seed}_{i}" for i in range(n)],
            "event_timestamp": [now - dt.timedelta(days=int(d)) for d in rng.integers(1, 30, n)],
            "tenure_months": tenure,
            "monthly_charge": monthly,
            "contract": contract,
            "contract_code": np.where(contract == "month-to-month", 0, np.where(contract == "one-year", 1, 2)).astype("int64"),
            "support_tickets": support_tickets,
            "payment_failures": payment_failures,
            "autopay": autopay.astype(int),
            "churn": churn,
        }
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=8000)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--drift", type=float, default=0.0, help="0 = reference distribution; >0 shifts it")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    df = generate(a.n, a.seed, a.drift)
    df.to_parquet(a.out, index=False)
    print(f"{a.out}: {len(df)} rows, churn rate {df.churn.mean():.3f}, drift {a.drift}")
