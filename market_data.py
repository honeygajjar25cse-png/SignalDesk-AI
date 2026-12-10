"""Bounded market-data adapters and pure response-normalization helpers."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import math
from typing import Any, Callable, Iterable
from urllib.parse import quote
import urllib.request

import feedparser
import pandas as pd
import yfinance as yf

from input_validation import normalize_ticker_symbol


NEWS_TIMEOUT_SECONDS = 8
NEWS_MAX_RESPONSE_BYTES = 1_000_000
MAX_NEWS_ENTRIES = 30
MAX_QUOTE_BATCH = 25
MAX_QUOTE_WORKERS = 4


def fetch_history_data(
    symbol: str,
    period: str | None = None,
    start: Any = None,
    end: Any = None,
    auto_adjust: bool = False,
) -> pd.DataFrame:
    """Fetch one normalized ticker history; provider failures return an empty frame."""
    try:
        normalized = normalize_ticker_symbol(symbol)
        ticker = yf.Ticker(normalized)
        kwargs: dict[str, Any] = {"auto_adjust": auto_adjust}
        if period:
            kwargs["period"] = period
        if start is not None:
            kwargs["start"] = start
        if end is not None:
            kwargs["end"] = end
        result = ticker.history(**kwargs)
        return result if isinstance(result, pd.DataFrame) else pd.DataFrame()
    except Exception:
        # External market providers can fail for invalid symbols, rate limits or outages.
        return pd.DataFrame()


def calculate_market_quote(history: pd.DataFrame) -> tuple[float | None, float | None, float | None]:
    """Normalize a close-price history into latest price, change and percentage."""
    if not isinstance(history, pd.DataFrame) or "Close" not in history.columns:
        return None, None, None
    close = pd.to_numeric(history["Close"], errors="coerce").dropna()
    if len(close) < 2:
        return None, None, None
    latest = float(close.iloc[-1])
    previous = float(close.iloc[-2])
    if not math.isfinite(latest) or not math.isfinite(previous) or previous == 0:
        return (latest, None, None) if math.isfinite(latest) else (None, None, None)
    change = latest - previous
    return latest, change, (change / previous) * 100


def extract_chart_history(history: pd.DataFrame) -> pd.DataFrame:
    """Return the close-only chart frame or a consistent empty frame."""
    if not isinstance(history, pd.DataFrame) or "Close" not in history.columns:
        return pd.DataFrame()
    return history[["Close"]].dropna().copy()


def normalize_news_entries(entries: Iterable[Any], limit: int = 10) -> list[dict[str, Any]]:
    """Convert RSS entries into a bounded, predictable UI data shape."""
    try:
        maximum = max(1, min(int(limit), MAX_NEWS_ENTRIES))
    except (TypeError, ValueError, OverflowError):
        maximum = 10
    rows = []
    for entry in list(entries)[:maximum]:
        if not isinstance(entry, dict):
            continue
        source = entry.get("source") or {}
        if not isinstance(source, dict):
            source = {}
        rows.append({
            "title": str(entry.get("title") or "Untitled article")[:500],
            "link": str(entry.get("link") or "")[:2048],
            "published": str(entry.get("published") or "Date unavailable")[:120],
            "source": {"title": str(source.get("title") or "News source")[:200]},
        })
    return rows


def fetch_news_entries(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """Fetch Google News RSS with strict timeout, byte and entry bounds."""
    search_term = str(query or "").strip()[:300]
    if not search_term:
        return []
    news_url = (
        "https://news.google.com/rss/search?q="
        + quote(search_term, safe="")
        + "&hl=en-IN&gl=IN&ceid=IN:en"
    )
    try:
        with urllib.request.urlopen(news_url, timeout=NEWS_TIMEOUT_SECONDS) as response:
            payload = response.read(NEWS_MAX_RESPONSE_BYTES + 1)
        if len(payload) > NEWS_MAX_RESPONSE_BYTES:
            return []
        parsed = feedparser.parse(payload)
        return normalize_news_entries(parsed.entries, limit)
    except Exception:
        return []


def fetch_market_quote_batch(
    symbols: Iterable[str],
    quote_getter: Callable[[str], tuple[float | None, float | None, float | None]],
) -> dict[str, tuple[float | None, float | None, float | None]]:
    """Fetch unique valid symbols with a fixed worker cap and bounded batch size."""
    unique_symbols = []
    seen = set()
    for raw_symbol in symbols:
        try:
            symbol = normalize_ticker_symbol(raw_symbol)
        except ValueError:
            continue
        if symbol not in seen:
            seen.add(symbol)
            unique_symbols.append(symbol)
        if len(unique_symbols) >= MAX_QUOTE_BATCH:
            break
    if not unique_symbols:
        return {}
    worker_count = min(MAX_QUOTE_WORKERS, len(unique_symbols))
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        quotes = list(executor.map(quote_getter, unique_symbols))
    return dict(zip(unique_symbols, quotes))


def is_valid_optional_symbol(value: Any) -> bool:
    """Return whether a non-empty optional ticker is syntactically valid."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return True
    try:
        normalize_ticker_symbol(value)
        return True
    except ValueError:
        return False
