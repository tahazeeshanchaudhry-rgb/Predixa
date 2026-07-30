"""
Unit tests for the pure business-logic functions in business_logic.py —
pricing, demand classification, elasticity, and reorder math. These don't
touch the ML models, so they run in milliseconds and can catch regressions
in the formulas without needing a trained ensemble.
"""

import numpy as np
import pandas as pd
import pytest

from business_logic import (
    classify_demand,
    estimate_elasticity,
    optimize_price,
    generate_recommendation,
    calculate_reorder,
)


class TestClassifyDemand:

    def test_defaults_without_series(self):
        assert classify_demand(5)  == "Low"
        assert classify_demand(20) == "Medium"
        assert classify_demand(35) == "High"

    def test_percentile_based_with_series(self):
        series = pd.Series(range(1, 101))  # 1..100
        assert classify_demand(90, series) == "High"    # > 75th percentile
        assert classify_demand(50, series) == "Medium"  # > 40th, < 75th
        assert classify_demand(5,  series) == "Low"      # < 40th


class TestEstimateElasticity:

    def test_falls_back_with_insufficient_data(self):
        assert estimate_elasticity([10, 11], [5, 4]) == -1.5

    def test_clamped_to_valid_range(self):
        prices = [1, 2, 4, 8, 16, 32]
        demand = [1000, 10, 0.1, 0.001, 0.00001, 0.0000001]
        e = estimate_elasticity(prices, demand)
        assert -3.0 <= e <= -0.1

    def test_known_elasticity_recovered_exactly(self):
        # Exact log-log relationship: demand = 100 * price^-2 -> elasticity == -2
        prices = np.array([1, 2, 4, 8, 16], dtype=float)
        demand = 100 * prices ** -2.0
        e = estimate_elasticity(prices, demand)
        assert e == pytest.approx(-2.0, abs=1e-6)


class TestOptimizePrice:

    def test_returns_price_within_search_band(self):
        price, profit = optimize_price(base_price=10, cost=4, predicted_demand=100, elasticity=-1.5)
        assert 8.0 <= price <= 12.0
        assert profit >= 0

    def test_inelastic_demand_favours_higher_price(self):
        # elasticity near 0 -> demand barely reacts -> profit rises with price
        price, _ = optimize_price(base_price=10, cost=2, predicted_demand=100, elasticity=-0.1)
        assert price > 10

    def test_elastic_demand_favours_lower_price(self):
        # very elastic demand -> raising price crushes volume -> profit favours a cut
        price, _ = optimize_price(base_price=10, cost=1, predicted_demand=100, elasticity=-3.0)
        assert price < 10


class TestGenerateRecommendation:

    def test_always_returns_at_least_one_recommendation(self):
        recs = generate_recommendation(profit=100, growth=5, demand="Medium", anomalies=0, confidence=0.8, margin=25)
        assert len(recs) >= 1

    def test_loss_making_product_flagged(self):
        recs = generate_recommendation(profit=-50, growth=0, demand="Medium", anomalies=0, confidence=0.8, margin=5)
        assert any("loss" in r.lower() for r in recs)

    def test_low_confidence_flagged(self):
        recs = generate_recommendation(profit=10, growth=0, demand="Medium", anomalies=0, confidence=0.1, margin=25)
        assert any("confidence" in r.lower() for r in recs)

    def test_strong_product_gets_expansion_recommendation(self):
        recs = generate_recommendation(profit=500, growth=15, demand="High", anomalies=0, confidence=0.9, margin=30)
        assert any("expand" in r.lower() for r in recs)


class TestCalculateReorder:

    def test_basic_math(self):
        result = calculate_reorder(predicted_demand=70, current_stock=0, lead_time_days=7, service_level=0.95)
        assert result["Daily_Demand"]     == pytest.approx(10.0)
        assert result["Lead_Time_Demand"] == pytest.approx(70.0)
        assert result["Safety_Stock"] > 0
        assert result["Reorder_Point"] == pytest.approx(
            result["Lead_Time_Demand"] + result["Safety_Stock"]
        )
        assert result["Recommended_Order"] == pytest.approx(result["Reorder_Point"])

    def test_current_stock_reduces_order_quantity(self):
        no_stock   = calculate_reorder(predicted_demand=70, current_stock=0)
        with_stock = calculate_reorder(predicted_demand=70, current_stock=50)
        assert with_stock["Recommended_Order"] < no_stock["Recommended_Order"]

    def test_order_quantity_never_negative(self):
        result = calculate_reorder(predicted_demand=7, current_stock=10_000)
        assert result["Recommended_Order"] == 0
