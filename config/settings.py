import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Centralized configuration for AWS Observability Stack."""

    # AWS
    AWS_PROFILE: str = os.getenv("AWS_PROFILE", "default")
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")
    AWS_ACCOUNT_ID: str | None = os.getenv("AWS_ACCOUNT_ID")

    # Report
    REPORT_OUTPUT_DIR: str = os.getenv("REPORT_OUTPUT_DIR", "reports")
    REPORT_MONTHS: int = int(os.getenv("REPORT_MONTHS", "3"))

    # Notifications
    SLACK_WEBHOOK_URL: str | None = os.getenv("SLACK_WEBHOOK_URL")

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # Cost Explorer granularity options
    COST_GRANULARITY: str = "MONTHLY"  # DAILY, MONTHLY, HOURLY
    COST_METRICS: list[str] = ["UnblendedCost", "UsageQuantity"]

    # CloudWatch defaults
    CLOUDWATCH_PERIOD: int = 3600  # 1 hour in seconds
    CLOUDWATCH_STATISTICS: list[str] = ["Average", "Maximum", "Sum"]

    # Lambda monitoring thresholds
    LAMBDA_DURATION_THRESHOLD_MS: int = 5000
    LAMBDA_ERROR_RATE_THRESHOLD: float = 0.05  # 5%
    LAMBDA_THROTTLE_THRESHOLD: int = 10

    # Report styling
    XLSX_HEADER_COLOR: str = "1F4E79"
    XLSX_ACCENT_COLOR: str = "2E75B6"
    XLSX_WARNING_COLOR: str = "FFC000"
    XLSX_DANGER_COLOR: str = "FF4444"
    XLSX_SUCCESS_COLOR: str = "00B050"


settings = Settings()
