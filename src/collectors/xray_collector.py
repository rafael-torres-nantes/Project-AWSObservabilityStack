"""Collector for AWS X-Ray distributed traces."""

from datetime import datetime

import pandas as pd

from src.utils.aws_session import get_aws_client
from src.utils.date_utils import DateRange
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class XRayCollector:
    """Collects distributed trace data from AWS X-Ray."""

    def __init__(self):
        self.client = get_aws_client("xray")

    def get_trace_summaries(
        self,
        date_range: DateRange,
        filter_expression: str | None = None,
    ) -> pd.DataFrame:
        """Retrieve trace summaries from X-Ray.
        
        Args:
            date_range: Time period for trace retrieval.
            filter_expression: Optional X-Ray filter expression
                (e.g., 'service("my-api") AND responsetime > 5').
        
        Returns:
            DataFrame with trace ID, duration, response time, status, and annotations.
        """
        logger.info(f"Collecting X-Ray traces for {date_range.label}")

        try:
            kwargs = {
                "StartTime": date_range.start,
                "EndTime": date_range.end,
            }
            if filter_expression:
                kwargs["FilterExpression"] = filter_expression

            traces = []
            paginator = self.client.get_paginator("get_trace_summaries")
            for page in paginator.paginate(**kwargs):
                for summary in page.get("TraceSummaries", []):
                    traces.append({
                        "TraceId": summary["Id"],
                        "Duration_s": round(summary.get("Duration", 0), 3),
                        "ResponseTime_s": round(summary.get("ResponseTime", 0), 3),
                        "HasFault": summary.get("HasFault", False),
                        "HasError": summary.get("HasError", False),
                        "HasThrottle": summary.get("HasThrottle", False),
                        "Http_Status": summary.get("Http", {}).get("HttpStatus", None),
                        "Http_Method": summary.get("Http", {}).get("HttpMethod", None),
                        "Http_URL": summary.get("Http", {}).get("HttpURL", None),
                        "Users": len(summary.get("Users", [])),
                    })

            df = pd.DataFrame(traces)
            if not df.empty:
                logger.info(f"Collected {len(df)} traces, faults: {df['HasFault'].sum()}, errors: {df['HasError'].sum()}")
            return df

        except Exception as e:
            logger.error(f"Failed to collect X-Ray traces: {e}")
            return pd.DataFrame()

    def get_service_graph(
        self,
        date_range: DateRange,
    ) -> list[dict]:
        """Get the X-Ray service graph showing service dependencies.
        
        Args:
            date_range: Time period for the service graph.
        
        Returns:
            List of service nodes with their connections and statistics.
        """
        logger.info(f"Building service graph for {date_range.label}")

        try:
            response = self.client.get_service_graph(
                StartTime=date_range.start,
                EndTime=date_range.end,
            )

            services = []
            for service in response.get("Services", []):
                stats = service.get("SummaryStatistics", {})
                services.append({
                    "ServiceName": service.get("Name", "Unknown"),
                    "Type": service.get("Type", "Unknown"),
                    "TotalRequests": stats.get("TotalCount", 0),
                    "FaultRate_%": round(
                        stats.get("FaultStatistics", {}).get("TotalCount", 0)
                        / max(stats.get("TotalCount", 1), 1) * 100, 2
                    ),
                    "AvgResponseTime_s": round(
                        stats.get("TotalResponseTime", 0)
                        / max(stats.get("TotalCount", 1), 1), 3
                    ),
                    "Edges": len(service.get("Edges", [])),
                })

            logger.info(f"Service graph contains {len(services)} services")
            return services

        except Exception as e:
            logger.error(f"Failed to build service graph: {e}")
            return []
