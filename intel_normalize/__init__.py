"""Fictional intel-brief normalization utilities (pure functions).

This package normalizes publication dates and publisher names for an
intelligence-brief ingestion pipeline. All sample data is fictional.
"""

from .dates import DateResult, normalize_date
from .publishers import PublisherResult, normalize_publisher

__all__ = [
    "DateResult",
    "normalize_date",
    "PublisherResult",
    "normalize_publisher",
]
