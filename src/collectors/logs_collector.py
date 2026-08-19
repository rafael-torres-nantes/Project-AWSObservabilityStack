"""Collector for AWS CloudWatch Logs Insights queries."""

import time

import pandas as pd

from src.utils.aws_session import get_aws_client
from src.utils.date_utils import DateRange
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class LogsInsightsCollector:
    """Runs CloudWatch Logs Insights queries to extract error patterns and trends."""

    def __init__(self):
        self.client = get_aws_client("logs")

    def query_logs(
        self,
        log_group_names: list[str],
        query: str,
        date_range: DateRange,
        timeout: int = 60,
    ) -> pd.DataFrame:
        """Execute a CloudWatch Logs Insights query and wait for results.
        
        Args:
            log_group_names: List of log group names to query.
            query: CloudWatch Logs Insights query string.
            date_range: Time period for the query.
            timeout: Maximum seconds to wait for query completion.
        
        Returns:
            DataFrame with query results.
        """
        logger.info(f"Running Logs Insights query on {len(log_group_names)} log groups")

        try:
            response = self.client.start_query(
                logGroupNames=log_group_names,
                startTime=int(date_range.start.timestamp()),
                endTime=int(date_range.end.timestamp()),
                queryString=query,
            )
            query_id = response["queryId"]

            # Poll for results
            elapsed = 0
            while elapsed < timeout:
                result = self.client.get_query_results(queryId=query_id)
                status = result["status"]
                
                if status == "Complete":
                    break
                elif status in ("Failed", "Cancelled"):
                    logger.error(f"Query {status}: {query_id}")
                    return pd.DataFrame()
                
                time.sleep(2)
                elapsed += 2

            if elapsed >= timeout:
                logger.warning(f"Query timed out after {timeout}s")
                return pd.DataFrame()

            # Parse results
            rows = []
            for record in result.get("results", []):
                row = {field["field"]: field["value"] for field in record if not field["field"].startswith("@ptr")}
                rows.append(row)

            df = pd.DataFrame(rows)
            logger.info(f"Query returned {len(df)} results")
            return df

        except Exception as e:
            logger.error(f"Logs Insights query failed: {e}")
            return pd.DataFrame()

    def get_error_summary(
        self,
        log_group_names: list[str],
        date_range: DateRange,
    ) -> pd.DataFrame:
        """Get a summary of errors from Lambda log groups.
        
        Args:
            log_group_names: List of log group names.
            date_range: Time period for the query.
        
        Returns:
            DataFrame with error messages and their occurrence counts.
        """
        query = """
            filter @message like /(?i)(error|exception|traceback|failed)/
            | stats count(*) as ErrorCount by @message
            | sort ErrorCount desc
            | limit 50
        """
        return self.query_logs(log_group_names, query, date_range)

    def get_cold_start_analysis(
        self,
        log_group_names: list[str],
        date_range: DateRange,
    ) -> pd.DataFrame:
        """Analyze cold start frequency and duration from Lambda logs.
        
        Args:
            log_group_names: List of Lambda log group names.
            date_range: Time period for the analysis.
        
        Returns:
            DataFrame with cold start statistics.
        """
        query = """
            filter @type = "REPORT"
            | parse @log '/aws/lambda/*' as FunctionName
            | stats
                count(*) as TotalInvocations,
                sum(strcontains(@message, 'Init Duration')) as ColdStarts,
                avg(@duration) as AvgDuration_ms,
                max(@duration) as MaxDuration_ms,
                avg(@maxMemoryUsed / @memorySize * 100) as AvgMemoryUsage_pct
            by FunctionName
            | sort ColdStarts desc
        """
        return self.query_logs(log_group_names, query, date_range)

    def list_lambda_log_groups(self) -> list[str]:
        """List all Lambda function log groups.
        
        Returns:
            List of log group names matching '/aws/lambda/' prefix.
        """
        log_groups = []
        paginator = self.client.get_paginator("describe_log_groups")
        
        for page in paginator.paginate(logGroupNamePrefix="/aws/lambda/"):
            for group in page.get("logGroups", []):
                log_groups.append(group["logGroupName"])
        
        logger.info(f"Found {len(log_groups)} Lambda log groups")
        return log_groups
