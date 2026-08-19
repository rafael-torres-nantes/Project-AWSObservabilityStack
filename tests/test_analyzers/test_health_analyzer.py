"""Tests for the HealthAnalyzer module."""

import pandas as pd
import pytest

from src.analyzers.health_analyzer import HealthAnalyzer


@pytest.fixture
def analyzer():
    return HealthAnalyzer()


@pytest.fixture
def healthy_lambda_df():
    return pd.DataFrame([{
        "FunctionName": "healthy-fn",
        "ErrorRate_%": 0.1,
        "Health": "🟢 HEALTHY",
        "Invocations_Sum": 10000,
        "Errors_Sum": 10,
    }])


@pytest.fixture
def healthy_cost_trends():
    return {
        "status": "ok",
        "total_cost": 50.0,
        "monthly_trend": [
            {"Month": "2026-07", "Total_USD": 25.0, "MoM_Change_%": None},
            {"Month": "2026-08", "Total_USD": 25.0, "MoM_Change_%": 0.0},
        ],
    }


class TestHealthScore:
    def test_perfect_health_score(self, analyzer, healthy_lambda_df, healthy_cost_trends):
        result = analyzer.compute_health_score(
            lambda_df=healthy_lambda_df,
            cost_trends=healthy_cost_trends,
            bottlenecks=[],
            alarms_df=pd.DataFrame(),
        )
        assert result["total_score"] >= 90
        assert result["grade"] == "A"

    def test_bottlenecks_reduce_performance_score(self, analyzer, healthy_lambda_df, healthy_cost_trends):
        bottlenecks = [
            {"Severity": "CRITICAL", "Resource": "test", "Issue": "test", "Detail": "", "Source": "Lambda"},
            {"Severity": "HIGH", "Resource": "test2", "Issue": "test", "Detail": "", "Source": "Lambda"},
        ]
        result = analyzer.compute_health_score(
            lambda_df=healthy_lambda_df,
            cost_trends=healthy_cost_trends,
            bottlenecks=bottlenecks,
            alarms_df=pd.DataFrame(),
        )
        assert result["dimensions"]["Performance"] < 25

    def test_alarms_reduce_ops_score(self, analyzer, healthy_lambda_df, healthy_cost_trends):
        alarms = pd.DataFrame([
            {"AlarmName": "alarm-1", "State": "ALARM"},
            {"AlarmName": "alarm-2", "State": "ALARM"},
        ])
        result = analyzer.compute_health_score(
            lambda_df=healthy_lambda_df,
            cost_trends=healthy_cost_trends,
            bottlenecks=[],
            alarms_df=alarms,
        )
        assert result["dimensions"]["Operations"] < 25

    def test_grade_mapping(self, analyzer):
        assert analyzer._score_to_grade(95) == "A"
        assert analyzer._score_to_grade(80) == "B"
        assert analyzer._score_to_grade(65) == "C"
        assert analyzer._score_to_grade(45) == "D"
        assert analyzer._score_to_grade(30) == "F"
