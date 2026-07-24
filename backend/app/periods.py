"""Period preset -> date range resolution (store timezone).

Data is refreshed once daily and reflects up to *yesterday*, so every range
ends on yesterday's local date. Returns inclusive ISO date strings, or None
bounds for 'all'.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

PERIODS = {"yesterday", "7d", "30d", "90d", "all"}


def yesterday(timezone: str) -> date:
    now = datetime.now(ZoneInfo(timezone))
    return now.date() - timedelta(days=1)


def resolve(period: str, timezone: str) -> tuple[str | None, str | None]:
    """Return (start_date, end_date) inclusive ISO strings for a period."""
    if period not in PERIODS:
        period = "30d"
    end = yesterday(timezone)
    if period == "all":
        return None, None
    if period == "yesterday":
        return end.isoformat(), end.isoformat()
    days = {"7d": 7, "30d": 30, "90d": 90}[period]
    start = end - timedelta(days=days - 1)
    return start.isoformat(), end.isoformat()


def date_match(period: str, timezone: str) -> dict:
    """Mongo match fragment for a 'date' field over the period."""
    start, end = resolve(period, timezone)
    if start is None:
        return {}
    return {"date": {"$gte": start, "$lte": end}}
