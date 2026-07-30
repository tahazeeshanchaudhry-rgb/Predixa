"""
Unit tests for the accuracy-metric math in accuracy.py. Backtesting
(run_backtest / run_rolling_accuracy) needs a trained ensemble and real
data so it isn't unit-tested here — this covers the pure metric
computation and grading functions that everything else builds on.
"""

import numpy as np
import pytest

from accuracy import compute_accuracy_metrics, get_accuracy_grade


class TestComputeAccuracyMetrics:

    def test_perfect_predictions(self):
        actual    = [10, 20, 30, 40]
        predicted = [10, 20, 30, 40]
        m = compute_accuracy_metrics(actual, predicted)
        assert m["MAE"]    == 0
        assert m["RMSE"]   == 0
        assert m["MAPE_%"]  == 0
        assert m["SMAPE_%"] == 0
        assert m["R2"]     == 1.0
        assert m["WAPE_%"]  == 0

    def test_known_mae(self):
        actual    = [10, 20, 30]
        predicted = [12, 18, 33]
        m = compute_accuracy_metrics(actual, predicted)
        assert m["MAE"] == pytest.approx(7 / 3, abs=1e-2)  # |2|+|2|+|3| / 3

    def test_zero_actuals_do_not_crash_mape(self):
        actual    = [0, 10, 20]
        predicted = [1, 11, 19]
        m = compute_accuracy_metrics(actual, predicted)
        assert np.isfinite(m["MAPE_%"])
        assert np.isfinite(m["SMAPE_%"])
        assert np.isfinite(m["WAPE_%"])

    def test_wape_zero_when_all_actuals_zero(self):
        m = compute_accuracy_metrics([0, 0, 0], [1, 2, 3])
        assert m["WAPE_%"] == 0.0


class TestGetAccuracyGrade:

    @pytest.mark.parametrize("wape,expected_grade", [
        (2,  "A+"),
        (8,  "A"),
        (12, "B"),
        (18, "C"),
        (30, "D"),
        (50, "F"),
    ])
    def test_grade_thresholds_by_wape(self, wape, expected_grade):
        # mape is deliberately set to something that would give a
        # different grade, to prove WAPE takes priority when both are given
        grade, _ = get_accuracy_grade(mape=999, wape=wape)
        assert grade == expected_grade

    def test_falls_back_to_mape_when_wape_missing(self):
        grade, _ = get_accuracy_grade(mape=3, wape=None)
        assert grade == "A+"

    def test_falls_back_to_mape_when_wape_zero(self):
        # wape == 0 is treated as "not available" (score = wape if wape > 0 else mape)
        grade, _ = get_accuracy_grade(mape=40, wape=0)
        assert grade == "F"
