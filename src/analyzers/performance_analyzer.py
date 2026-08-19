"""Analyzer for Lambda and API performance metrics."""

import pandas as pd

from config.settings import settings
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class PerformanceAnalyzer:
    """Analyzes Lambda and API Gateway performance metrics."""

    def analyze_lambda_performance(self, lambda_df: pd.DataFrame) -> dict:
        """Analyze Lambda function performance across the fleet.
        
        Args:
            lambda_df: DataFrame from LambdaCollector.get_all_functions_report().
        
        Returns:
            Dictionary with fleet-wide performance summary.
        """
        if lambda_df.empty:
            return {"status": "no_data"}

        total_invocations = lambda_df["Invocations_Sum"].sum()
        total_errors = lambda_df["Errors_Sum"].sum()

        # Functions by health status
        health_counts = lambda_df["Health"].value_counts().to_dict()

        # Slowest functions
        slowest = (
            lambda_df.nlargest(5, "Duration_Average")[
                ["FunctionName", "Duration_Average", "Duration_Maximum", "Invocations_Sum"]
            ]
            .to_dict(orient="records")
        )

        # Most error-prone
        error_prone = (
            lambda_df[lambda_df["ErrorRate_%"] > 0]
            .nlargest(5, "ErrorRate_%")[
                ["FunctionName", "ErrorRate_%", "Errors_Sum", "Invocations_Sum"]
            ]
            .to_dict(orient="records")
        )

        # Most invoked
        most_invoked = (
            lambda_df.nlargest(5, "Invocations_Sum")[
                ["FunctionName", "Invocations_Sum", "Duration_Average", "ErrorRate_%"]
            ]
            .to_dict(orient="records")
        )

        return {
            "status": "ok",
            "total_functions": len(lambda_df),
            "total_invocations": int(total_invocations),
            "total_errors": int(total_errors),
            "overall_error_rate_%": round(
                (total_errors / max(total_invocations, 1)) * 100, 2
            ),
            "health_distribution": health_counts,
            "slowest_functions": slowest,
            "error_prone_functions": error_prone,
            "most_invoked_functions": most_invoked,
        }

    def identify_bottlenecks(
        self,
        lambda_df: pd.DataFrame,
        xray_services: list[dict],
    ) -> list[dict]:
        """Identify performance bottlenecks combining Lambda and X-Ray data.
        
        Args:
            lambda_df: DataFrame from LambdaCollector.
            xray_services: List from XRayCollector.get_service_graph().
        
        Returns:
            List of identified bottleneck dictionaries.
        """
        bottlenecks = []

        # Lambda bottlenecks
        for _, row in lambda_df.iterrows():
            timeout_ms = row.get("Timeout_s", 30) * 1000
            max_duration = row.get("Duration_Maximum", 0)

            if max_duration > timeout_ms * 0.9:
                bottlenecks.append({
                    "Source": "Lambda",
                    "Resource": row["FunctionName"],
                    "Issue": "NEAR_TIMEOUT",
                    "Detail": f"Max duration {max_duration:.0f}ms is {max_duration/timeout_ms*100:.0f}% of timeout ({timeout_ms}ms)",
                    "Severity": "HIGH",
                })

            throttles = row.get("Throttles_Sum", 0)
            if throttles > 0:
                bottlenecks.append({
                    "Source": "Lambda",
                    "Resource": row["FunctionName"],
                    "Issue": "THROTTLING",
                    "Detail": f"{int(throttles)} throttle events detected",
                    "Severity": "HIGH" if throttles > 100 else "MEDIUM",
                })

        # X-Ray service bottlenecks
        for svc in xray_services:
            if svc.get("FaultRate_%", 0) > 5:
                bottlenecks.append({
                    "Source": "X-Ray",
                    "Resource": svc["ServiceName"],
                    "Issue": "HIGH_FAULT_RATE",
                    "Detail": f"Fault rate is {svc['FaultRate_%']}% across {svc['TotalRequests']} requests",
                    "Severity": "CRITICAL" if svc["FaultRate_%"] > 10 else "HIGH",
                })

            if svc.get("AvgResponseTime_s", 0) > 5:
                bottlenecks.append({
                    "Source": "X-Ray",
                    "Resource": svc["ServiceName"],
                    "Issue": "SLOW_RESPONSE",
                    "Detail": f"Average response time is {svc['AvgResponseTime_s']}s",
                    "Severity": "MEDIUM",
                })

        logger.info(f"Identified {len(bottlenecks)} performance bottlenecks")
        return bottlenecks
