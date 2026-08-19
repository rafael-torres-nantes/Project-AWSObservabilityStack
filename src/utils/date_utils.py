"""Date utilities for generating time ranges for AWS API queries."""

from datetime import datetime, timedelta
from typing import NamedTuple


class DateRange(NamedTuple):
    """Represents a date range with start and end dates."""
    start: datetime
    end: datetime
    label: str


def get_date_range(months: int = 3) -> DateRange:
    """Calculate a date range going back X months from today.
    
    Args:
        months: Number of months to look back. Defaults to 3.
    
    Returns:
        DateRange with start date, end date, and human-readable label.
    """
    end = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Calculate start: go back N months
    year = end.year
    month = end.month - months
    while month <= 0:
        month += 12
        year -= 1
    start = end.replace(year=year, month=month, day=1)

    label = f"{start.strftime('%b %Y')} — {end.strftime('%b %Y')}"
    return DateRange(start=start, end=end, label=label)


def format_date_br(dt: datetime) -> str:
    """Format a datetime to Brazilian date format (DD/MM/YYYY)."""
    return dt.strftime("%d/%m/%Y")


def format_date_iso(dt: datetime) -> str:
    """Format a datetime to ISO date string (YYYY-MM-DD)."""
    return dt.strftime("%Y-%m-%d")


def split_into_monthly_ranges(date_range: DateRange) -> list[DateRange]:
    """Split a date range into monthly sub-ranges for granular queries.
    
    Args:
        date_range: The full date range to split.
    
    Returns:
        List of DateRange objects, one per month.
    """
    ranges = []
    current = date_range.start.replace(day=1)
    
    while current < date_range.end:
        # Calculate end of month
        if current.month == 12:
            next_month = current.replace(year=current.year + 1, month=1)
        else:
            next_month = current.replace(month=current.month + 1)
        
        month_end = min(next_month, date_range.end)
        label = current.strftime("%B %Y")
        ranges.append(DateRange(start=current, end=month_end, label=label))
        current = next_month
    
    return ranges
