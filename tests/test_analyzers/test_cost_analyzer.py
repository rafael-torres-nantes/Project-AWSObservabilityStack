"""Tests for the CostAnalyzer module."""

import pandas as pd
import pytest

from src.analyzers.cost_analyzer import CostAnalyzer


@pytest.fixture
def analyzer():
    return CostAnalyzer()


@pytest.fixture
def sample_cost_df():
    """Create a sample cost DataFrame for testing."""
    return pd.DataFrame([
        {"Period": pd.Timestamp("2026-06-01"), "Service": "AWS Lambda", "Cost_USD": 15.50, "Usage": 1000},
        {"Period": pd.Timestamp("2026-06-01"), "Service": "Amazon DynamoDB", "Cost_USD": 8.20, "Usage": 500},
        {"Period": pd.Timestamp("2026-06-01"), "Service": "Amazon S3", "Cost_USD": 2.10, "Usage": 200},
        {"Period": pd.Timestamp("2026-07-01"), "Service": "AWS Lambda", "Cost_USD": 18.75, "Usage": 1200},
        {"Period": pd.Timestamp("2026-07-01"), "Service": "Amazon DynamoDB", "Cost_USD": 9.50, "Usage": 600},
        {"Period": pd.Timestamp("2026-07-01"), "Service": "Amazon S3", "Cost_USD": 2.30, "Usage": 220},
        {"Period": pd.Timestamp("2026-08-01"), "Service": "AWS Lambda", "Cost_USD": 45.00, "Usage": 3000},  # Anomaly
        {"Period": pd.Timestamp("2026-08-01"), "Service": "Amazon DynamoDB", "Cost_USD": 10.00, "Usage": 650},
        {"Period": pd.Timestamp("2026-08-01"), "Service": "Amazon S3", "Cost_USD": 2.50, "Usage": 240},
    ])


class TestAnalyzeTrends:
    def test_returns_no_data_for_empty_df(self, analyzer):
        result = analyzer.analyze_trends(pd.DataFrame())
        assert result["status"] == "no_data"

    def test_returns_ok_for_valid_data(self, analyzer, sample_cost_df):
        result = analyzer.analyze_trends(sample_cost_df)
        assert result["status"] == "ok"

    def test_calculates_total_cost(self, analyzer, sample_cost_df):
        result = analyzer.analyze_trends(sample_cost_df)
        expected_total = sample_cost_df["Cost_USD"].sum()
        assert result["total_cost"] == round(expected_total, 2)

    def test_identifies_top_services(self, analyzer, sample_cost_df):
        result = analyzer.analyze_trends(sample_cost_df)
        top_services = result["top_services"]
        assert len(top_services) > 0
        assert top_services[0]["Service"] == "AWS Lambda"  # Highest cost

    def test_calculates_monthly_trend(self, analyzer, sample_cost_df):
        result = analyzer.analyze_trends(sample_cost_df)
        monthly = result["monthly_trend"]
        assert len(monthly) == 3  # June, July, August


class TestDetectAnomalies:
    def test_returns_empty_for_empty_df(self, analyzer):
        result = analyzer.detect_anomalies(pd.DataFrame())
        assert result.empty

    def test_detects_spike_anomaly(self, analyzer, sample_cost_df):
        result = analyzer.detect_anomalies(sample_cost_df, threshold_std=1.5)
        # The August Lambda spike ($45 vs ~$15-18) should be detected
        assert not result.empty
        lambda_anomalies = result[result["Service"] == "AWS Lambda"]
        assert len(lambda_anomalies) > 0
        assert lambda_anomalies.iloc[0]["Type"] == "SPIKE"


class TestSavingsSuggestions:
    def test_returns_empty_for_empty_df(self, analyzer):
        result = analyzer.generate_savings_suggestions(pd.DataFrame())
        assert result == []

    def test_detects_unused_functions(self, analyzer):
        df = pd.DataFrame([{
            "FunctionName": "unused-fn",
            "MemorySize_MB": 256,
            "Architecture": "x86_64",
            "Invocations_Sum": 0,
        }])
        result = analyzer.generate_savings_suggestions(df)
        unused = [s for s in result if s["Type"] == "UNUSED_FUNCTION"]
        assert len(unused) == 1

    def test_suggests_arm_migration(self, analyzer):
        df = pd.DataFrame([{
            "FunctionName": "busy-fn",
            "MemorySize_MB": 512,
            "Architecture": "x86_64",
            "Invocations_Sum": 5000,
        }])
        result = analyzer.generate_savings_suggestions(df)
        arm = [s for s in result if s["Type"] == "ARCHITECTURE"]
        assert len(arm) == 1
