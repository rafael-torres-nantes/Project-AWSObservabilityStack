"""Collector for AWS Cost Explorer data."""

from datetime import datetime

import pandas as pd

from config.settings import settings
from src.utils.aws_session import get_aws_client
from src.utils.date_utils import DateRange, format_date_iso
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class CostExplorerCollector:
    """Collects cost and usage data from AWS Cost Explorer."""

    def __init__(self):
        self.client = get_aws_client("ce")

    def get_cost_by_service(
        self,
        date_range: DateRange,
        granularity: str | None = None,
    ) -> pd.DataFrame:
        """Get cost breakdown by AWS service.
        
        Args:
            date_range: Time period for cost analysis.
            granularity: DAILY, MONTHLY, or HOURLY. Defaults to settings value.
        
        Returns:
            DataFrame with Service, TimePeriod, and Cost columns.
        """
        granularity = granularity or settings.COST_GRANULARITY
        
        logger.info(f"Collecting cost by service for {date_range.label}")

        try:
            response = self.client.get_cost_and_usage(
                TimePeriod={
                    "Start": format_date_iso(date_range.start),
                    "End": format_date_iso(date_range.end),
                },
                Granularity=granularity,
                Metrics=["UnblendedCost", "UsageQuantity"],
                GroupBy=[
                    {"Type": "DIMENSION", "Key": "SERVICE"},
                ],
            )

            rows = []
            for result in response.get("ResultsByTime", []):
                period_start = result["TimePeriod"]["Start"]
                for group in result.get("Groups", []):
                    service = group["Keys"][0]
                    cost = float(group["Metrics"]["UnblendedCost"]["Amount"])
                    usage = float(group["Metrics"]["UsageQuantity"]["Amount"])
                    rows.append({
                        "Period": period_start,
                        "Service": service,
                        "Cost_USD": round(cost, 4),
                        "Usage": round(usage, 4),
                    })

            df = pd.DataFrame(rows)
            if not df.empty:
                df["Period"] = pd.to_datetime(df["Period"])
                df = df.sort_values(["Period", "Cost_USD"], ascending=[True, False])
                total = df["Cost_USD"].sum()
                logger.info(f"Total cost for period: ${total:.2f} USD")
            
            return df.reset_index(drop=True)

        except Exception as e:
            logger.error(f"Failed to collect cost data: {e}")
            return pd.DataFrame()

    def get_cost_by_tag(
        self,
        date_range: DateRange,
        tag_key: str = "Project",
    ) -> pd.DataFrame:
        """Get cost breakdown by resource tag.
        
        Args:
            date_range: Time period for cost analysis.
            tag_key: Tag key to group by. Defaults to 'Project'.
        
        Returns:
            DataFrame with Tag, TimePeriod, and Cost columns.
        """
        logger.info(f"Collecting cost by tag '{tag_key}' for {date_range.label}")

        try:
            response = self.client.get_cost_and_usage(
                TimePeriod={
                    "Start": format_date_iso(date_range.start),
                    "End": format_date_iso(date_range.end),
                },
                Granularity=settings.COST_GRANULARITY,
                Metrics=["UnblendedCost"],
                GroupBy=[
                    {"Type": "TAG", "Key": tag_key},
                ],
            )

            rows = []
            for result in response.get("ResultsByTime", []):
                period_start = result["TimePeriod"]["Start"]
                for group in result.get("Groups", []):
                    tag_value = group["Keys"][0].replace(f"{tag_key}$", "") or "Untagged"
                    cost = float(group["Metrics"]["UnblendedCost"]["Amount"])
                    rows.append({
                        "Period": period_start,
                        "Tag": tag_value,
                        "Cost_USD": round(cost, 4),
                    })

            df = pd.DataFrame(rows)
            if not df.empty:
                df["Period"] = pd.to_datetime(df["Period"])
            return df.reset_index(drop=True)

        except Exception as e:
            logger.error(f"Failed to collect cost by tag: {e}")
            return pd.DataFrame()

    def get_cost_forecast(
        self,
        months_ahead: int = 1,
    ) -> dict:
        """Get cost forecast for upcoming months.
        
        Args:
            months_ahead: Number of months to forecast. Defaults to 1.
        
        Returns:
            Dictionary with forecast amount and confidence interval.
        """
        from datetime import timedelta
        
        start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        end_month = start.month + months_ahead
        end_year = start.year
        while end_month > 12:
            end_month -= 12
            end_year += 1
        end = start.replace(year=end_year, month=end_month, day=1)

        logger.info(f"Generating cost forecast until {format_date_iso(end)}")

        try:
            response = self.client.get_cost_forecast(
                TimePeriod={
                    "Start": format_date_iso(start + timedelta(days=1)),
                    "End": format_date_iso(end),
                },
                Metric="UNBLENDED_COST",
                Granularity="MONTHLY",
            )

            total = float(response.get("Total", {}).get("Amount", 0))
            forecast_by_period = []
            for item in response.get("ForecastResultsByTime", []):
                forecast_by_period.append({
                    "Period": item["TimePeriod"]["Start"],
                    "Forecast_USD": round(float(item["MeanValue"]), 2),
                    "Lower_USD": round(float(item.get("PredictionIntervalLowerBound", 0)), 2),
                    "Upper_USD": round(float(item.get("PredictionIntervalUpperBound", 0)), 2),
                })

            return {
                "total_forecast": round(total, 2),
                "by_period": forecast_by_period,
            }

        except Exception as e:
            logger.error(f"Failed to generate cost forecast: {e}")
            return {"total_forecast": 0, "by_period": []}
