"""Overall health score analyzer for AWS infrastructure."""

import pandas as pd

from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class HealthAnalyzer:
    """Computes an overall health score for the AWS environment."""

    def compute_health_score(
        self,
        lambda_df: pd.DataFrame,
        cost_trends: dict,
        bottlenecks: list[dict],
        alarms_df: pd.DataFrame,
    ) -> dict:
        """Compute a 0-100 health score based on multiple signals.
        
        Args:
            lambda_df: DataFrame with Lambda function report.
            cost_trends: Dictionary from CostAnalyzer.analyze_trends().
            bottlenecks: List from PerformanceAnalyzer.identify_bottlenecks().
            alarms_df: DataFrame from CloudWatchCollector.get_alarms_summary().
        
        Returns:
            Dictionary with overall score and per-dimension breakdown.
        """
        scores = {}

        # --- Reliability Score (0-25) ---
        reliability = 25
        if not lambda_df.empty:
            error_rate = lambda_df["ErrorRate_%"].mean()
            if error_rate > 10:
                reliability -= 20
            elif error_rate > 5:
                reliability -= 15
            elif error_rate > 1:
                reliability -= 5

            critical_count = lambda_df["Health"].str.contains("CRITICAL").sum()
            reliability -= min(critical_count * 5, 15)
        scores["Reliability"] = max(reliability, 0)

        # --- Performance Score (0-25) ---
        performance = 25
        critical_bottlenecks = len([b for b in bottlenecks if b["Severity"] == "CRITICAL"])
        high_bottlenecks = len([b for b in bottlenecks if b["Severity"] == "HIGH"])
        performance -= critical_bottlenecks * 8
        performance -= high_bottlenecks * 3
        scores["Performance"] = max(performance, 0)

        # --- Cost Health Score (0-25) ---
        cost_score = 25
        if cost_trends.get("status") == "ok":
            monthly_trend = cost_trends.get("monthly_trend", [])
            if len(monthly_trend) >= 2:
                last_change = monthly_trend[-1].get("MoM_Change_%", 0)
                if last_change and last_change > 30:
                    cost_score -= 15
                elif last_change and last_change > 15:
                    cost_score -= 8
                elif last_change and last_change > 5:
                    cost_score -= 3
        scores["Cost_Efficiency"] = max(cost_score, 0)

        # --- Operational Score (0-25) ---
        ops_score = 25
        if not alarms_df.empty:
            alarm_states = alarms_df["State"].value_counts()
            in_alarm = alarm_states.get("ALARM", 0)
            ops_score -= min(in_alarm * 5, 20)
        scores["Operations"] = max(ops_score, 0)

        # Total
        total = sum(scores.values())
        grade = self._score_to_grade(total)

        result = {
            "total_score": total,
            "max_score": 100,
            "grade": grade,
            "dimensions": scores,
            "summary": self._generate_summary(scores, total),
        }

        logger.info(f"Health Score: {total}/100 ({grade})")
        return result

    @staticmethod
    def _score_to_grade(score: int) -> str:
        """Convert numerical score to letter grade."""
        if score >= 90:
            return "A"
        elif score >= 75:
            return "B"
        elif score >= 60:
            return "C"
        elif score >= 40:
            return "D"
        return "F"

    @staticmethod
    def _generate_summary(scores: dict, total: int) -> str:
        """Generate a human-readable summary of the health assessment."""
        weakest = min(scores, key=scores.get)
        strongest = max(scores, key=scores.get)

        parts = [f"Overall health score: {total}/100."]
        parts.append(f"Strongest area: {strongest} ({scores[strongest]}/25).")
        
        if scores[weakest] < 15:
            parts.append(f"⚠️ Attention needed: {weakest} scored only {scores[weakest]}/25.")
        
        return " ".join(parts)
