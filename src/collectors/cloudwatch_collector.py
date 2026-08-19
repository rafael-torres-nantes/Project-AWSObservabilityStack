"""Collector for AWS CloudWatch metrics."""

from datetime import datetime
from typing import Any

import pandas as pd

from config.settings import settings
from src.utils.aws_session import get_aws_client
from src.utils.date_utils import DateRange
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class CloudWatchCollector:
    """Collects metrics from AWS CloudWatch for Lambda, API Gateway, and other services."""

    def __init__(self):
        self.client = get_aws_client("cloudwatch")

    def get_metric_data(
        self,
        namespace: str,
        metric_name: str,
        dimensions: list[dict[str, str]],
        date_range: DateRange,
        period: int | None = None,
        statistics: list[str] | None = None,
    ) -> pd.DataFrame:
        """Retrieve metric data from CloudWatch.
        
        Args:
            namespace: AWS namespace (e.g., 'AWS/Lambda', 'AWS/ApiGateway').
            metric_name: Name of the metric (e.g., 'Duration', 'Invocations').
            dimensions: List of dimension filters.
            date_range: Time range for the query.
            period: Aggregation period in seconds. Defaults to settings value.
            statistics: List of statistics to retrieve. Defaults to settings value.
        
        Returns:
            DataFrame with Timestamp and metric values.
        """
        period = period or settings.CLOUDWATCH_PERIOD
        statistics = statistics or settings.CLOUDWATCH_STATISTICS

        logger.info(f"Collecting {namespace}/{metric_name} for period {date_range.label}")

        try:
            response = self.client.get_metric_statistics(
                Namespace=namespace,
                MetricName=metric_name,
                Dimensions=[
                    {"Name": k, "Value": v} for dim in dimensions for k, v in dim.items()
                ],
                StartTime=date_range.start,
                EndTime=date_range.end,
                Period=period,
                Statistics=statistics,
            )

            datapoints = response.get("Datapoints", [])
            if not datapoints:
                logger.warning(f"No data found for {namespace}/{metric_name}")
                return pd.DataFrame()

            df = pd.DataFrame(datapoints)
            df["Timestamp"] = pd.to_datetime(df["Timestamp"])
            df = df.sort_values("Timestamp").reset_index(drop=True)
            
            logger.info(f"Collected {len(df)} datapoints for {metric_name}")
            return df

        except Exception as e:
            logger.error(f"Failed to collect {namespace}/{metric_name}: {e}")
            return pd.DataFrame()

    def list_metrics(self, namespace: str) -> list[dict[str, Any]]:
        """List available metrics for a given namespace.
        
        Args:
            namespace: AWS namespace to query.
        
        Returns:
            List of metric metadata dictionaries.
        """
        metrics = []
        paginator = self.client.get_paginator("list_metrics")
        
        for page in paginator.paginate(Namespace=namespace):
            metrics.extend(page.get("Metrics", []))
        
        logger.info(f"Found {len(metrics)} metrics in {namespace}")
        return metrics

    def get_alarms_summary(self) -> pd.DataFrame:
        """Get summary of all CloudWatch alarms and their current states.
        
        Returns:
            DataFrame with alarm names, states, and configurations.
        """
        alarms = []
        paginator = self.client.get_paginator("describe_alarms")
        
        for page in paginator.paginate():
            for alarm in page.get("MetricAlarms", []):
                alarms.append({
                    "AlarmName": alarm["AlarmName"],
                    "State": alarm["StateValue"],
                    "MetricName": alarm.get("MetricName", "N/A"),
                    "Namespace": alarm.get("Namespace", "N/A"),
                    "Threshold": alarm.get("Threshold", "N/A"),
                    "Period": alarm.get("Period", "N/A"),
                    "LastUpdated": alarm.get("StateUpdatedTimestamp", ""),
                })
        
        return pd.DataFrame(alarms)
