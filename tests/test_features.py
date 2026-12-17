"""The serving feature columns must match the Feast feature view, or training/serving skew."""

from feature_repo.features import FEATURES, customer_features


def test_serving_columns_match_feature_view():
    view_fields = {f.name for f in customer_features.schema}
    serve_cols = {f.split(":")[1] for f in FEATURES}
    assert serve_cols <= view_fields


def test_features_reference_the_view():
    assert all(f.startswith("customer_features:") for f in FEATURES)
