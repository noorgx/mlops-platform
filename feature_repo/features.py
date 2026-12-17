"""Feature definitions for the churn model. One entity (customer) and one feature view sourced from the
reference dataset. The same definitions serve training (historical, point-in-time correct) and serving
(online, low latency), so training and serving use the exact same features."""

from datetime import timedelta

from feast import Entity, FeatureView, Field, FileSource
from feast.types import Float32, Int64

customer = Entity(name="customer", join_keys=["customer_id"])

source = FileSource(
    path="../data/reference.parquet",
    timestamp_field="event_timestamp",
)

customer_features = FeatureView(
    name="customer_features",
    entities=[customer],
    ttl=timedelta(days=90),
    schema=[
        Field(name="tenure_months", dtype=Int64),
        Field(name="monthly_charge", dtype=Float32),
        Field(name="support_tickets", dtype=Int64),
        Field(name="payment_failures", dtype=Int64),
        Field(name="autopay", dtype=Int64),
        Field(name="contract_code", dtype=Int64),
    ],
    source=source,
    online=True,
)

# The feature order the model is trained and served with (single source of truth).
FEATURES = [
    "customer_features:tenure_months",
    "customer_features:monthly_charge",
    "customer_features:support_tickets",
    "customer_features:payment_failures",
    "customer_features:autopay",
    "customer_features:contract_code",
]
