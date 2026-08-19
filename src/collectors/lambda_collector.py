"""Collector for AWS Lambda function metrics and configuration."""

import pandas as pd

from config.settings import settings
from src.utils.aws_session import get_aws_client
from src.utils.date_utils import DateRange
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class LambdaCollector:
    """Collects Lambda function inventory, metrics, and performance data."""

    def __init__(self):
        self.lambda_client = get_aws_client("lambda")
        self.cw_client = get_aws_client("cloudwatch")

    def list_functions(self) -> pd.DataFrame:
        """List all Lambda functions with their configurations.
        
        Returns:
            DataFrame with function names, runtimes, memory, timeout, and code size.
        """
        functions = []
        paginator = self.lambda_client.get_paginator("list_functions")

        for page in paginator.paginate():
            for fn in page.get("Functions", []):
                functions.append({
                    "FunctionName": fn["FunctionName"],
                    "Runtime": fn.get("Runtime", "N/A"),
                    "MemorySize_MB": fn.get("MemorySize", 0),
                    "Timeout_s": fn.get("Timeout", 0),
                    "CodeSize_KB": round(fn.get("CodeSize", 0) / 1024, 1),
                    "LastModified": fn.get("LastModified", ""),
                    "Handler": fn.get("Handler", "N/A"),
                    "Architecture": fn.get("Architectures", ["x86_64"])[0],
                })

        logger.info(f"Found {len(functions)} Lambda functions")
        return pd.DataFrame(functions)

    def get_function_metrics(
        self,
        function_name: str,
        date_range: DateRange,
    ) -> dict:
        """Get performance metrics for a specific Lambda function.
        
        Args:
            function_name: Name of the Lambda function.
            date_range: Time period for metrics collection.
        
        Returns:
            Dictionary with invocations, errors, duration, and throttle counts.
        """
        metrics = {}
        metric_configs = [
            ("Invocations", "Sum"),
            ("Errors", "Sum"),
            ("Duration", "Average"),
            ("Duration", "Maximum"),
            ("Throttles", "Sum"),
            ("ConcurrentExecutions", "Maximum"),
        ]

        for metric_name, stat in metric_configs:
            try:
                response = self.cw_client.get_metric_statistics(
                    Namespace="AWS/Lambda",
                    MetricName=metric_name,
                    Dimensions=[
                        {"Name": "FunctionName", "Value": function_name},
                    ],
                    StartTime=date_range.start,
                    EndTime=date_range.end,
                    Period=86400 * 30,  # Monthly aggregation
                    Statistics=[stat],
                )

                datapoints = response.get("Datapoints", [])
                if datapoints:
                    values = [dp[stat] for dp in datapoints]
                    key = f"{metric_name}_{stat}"
                    metrics[key] = round(sum(values) if stat == "Sum" else max(values), 2)
                else:
                    metrics[f"{metric_name}_{stat}"] = 0

            except Exception as e:
                logger.warning(f"Failed to get {metric_name} for {function_name}: {e}")
                metrics[f"{metric_name}_{stat}"] = 0

        # Calculate derived metrics
        invocations = metrics.get("Invocations_Sum", 0)
        errors = metrics.get("Errors_Sum", 0)
        metrics["ErrorRate_%"] = round((errors / invocations * 100) if invocations > 0 else 0, 2)
        
        return metrics

    def get_all_functions_report(
        self,
        date_range: DateRange,
    ) -> pd.DataFrame:
        """Generate a comprehensive report of all Lambda functions with their metrics.
        
        Args:
            date_range: Time period for metrics collection.
        
        Returns:
            DataFrame with function configs and performance metrics merged.
        """
        functions_df = self.list_functions()
        if functions_df.empty:
            return functions_df

        logger.info(f"Collecting metrics for {len(functions_df)} functions...")
        metrics_rows = []

        for _, row in functions_df.iterrows():
            fn_name = row["FunctionName"]
            logger.info(f"  → {fn_name}")
            metrics = self.get_function_metrics(fn_name, date_range)
            metrics["FunctionName"] = fn_name
            metrics_rows.append(metrics)

        metrics_df = pd.DataFrame(metrics_rows)
        result = functions_df.merge(metrics_df, on="FunctionName", how="left")

        # Add health indicators
        result["Health"] = result.apply(self._evaluate_health, axis=1)
        
        return result.sort_values("Invocations_Sum", ascending=False).reset_index(drop=True)

    @staticmethod
    def _evaluate_health(row) -> str:
        """Evaluate the health status of a Lambda function based on its metrics."""
        error_rate = row.get("ErrorRate_%", 0)
        avg_duration = row.get("Duration_Average", 0)
        throttles = row.get("Throttles_Sum", 0)
        timeout = row.get("Timeout_s", 30) * 1000  # Convert to ms

        if error_rate > settings.LAMBDA_ERROR_RATE_THRESHOLD * 100:
            return "🔴 CRITICAL"
        if throttles > settings.LAMBDA_THROTTLE_THRESHOLD:
            return "🟠 WARNING"
        if avg_duration > timeout * 0.8:
            return "🟡 AT RISK"
        if avg_duration > settings.LAMBDA_DURATION_THRESHOLD_MS:
            return "🟡 SLOW"
        return "🟢 HEALTHY"
