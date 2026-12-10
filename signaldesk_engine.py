"""Persistence and explainable research utilities for SignalDesk AI.

The SQLite database is local to the running app environment. On hosted platforms
with ephemeral filesystems, configure a persistent database volume or external
database before relying on long-term retention.
"""
from __future__ import annotations

import contextvars
import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd


_DATABASE_NAMESPACE = contextvars.ContextVar("signaldesk_database_namespace", default=None)


def set_database_namespace(namespace: str | None) -> None:
    """Scope persistence to one opaque Streamlit browser session.

    This is session isolation, not account authentication. A fresh browser
    session receives a fresh namespace and therefore cannot read another
    session's SQLite records through the application.
    """
    if namespace is None:
        _DATABASE_NAMESPACE.set(None)
        return
    value = str(namespace).strip()
    if not value or len(value) > 256:
        raise ValueError("Database namespace must be a non-empty value of at most 256 characters")
    _DATABASE_NAMESPACE.set(value)


def database_path() -> Path:
    configured = Path(os.environ.get("SIGNALDESK_DB_PATH", "signaldesk_data.db"))
    namespace = _DATABASE_NAMESPACE.get()
    if not namespace:
        return configured
    # Hash the opaque session token so it is never exposed in a filename.
    digest = hashlib.sha256(namespace.encode("utf-8")).hexdigest()[:24]
    suffix = configured.suffix or ".db"
    return configured.with_name(f"{configured.stem}.{digest}{suffix}")


def _connect():
    path = database_path()
    if str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with _connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS forecasts (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                symbol TEXT NOT NULL,
                horizon TEXT NOT NULL,
                direction TEXT NOT NULL,
                probability_up REAL NOT NULL,
                accuracy REAL,
                brier_score REAL,
                baseline_brier REAL,
                test_count INTEGER,
                latest_close REAL,
                metrics_json TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS evidence (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                claim TEXT NOT NULL,
                source_title TEXT NOT NULL,
                source_url TEXT NOT NULL,
                passage TEXT NOT NULL,
                evidence_type TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_forecasts_created ON forecasts(created_at DESC)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_evidence_created ON evidence(created_at DESC)")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS portfolio_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                cash REAL NOT NULL,
                positions_json TEXT NOT NULL,
                transactions_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)


def save_forecast(symbol: str, horizon: str, direction: str,
                  probability_up: float, latest_close: float,
                  results: dict) -> str:
    record_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    payload = {
        "base_rate": float(results.get("base_rate", 0)),
        "brier_skill": (
            1 - float(results["brier_score"]) / float(results["baseline_brier"])
            if results.get("baseline_brier") not in (None, 0) else None
        ),
    }
    with _connect() as connection:
        connection.execute("""
            INSERT INTO forecasts
            (id, created_at, symbol, horizon, direction, probability_up,
             accuracy, brier_score, baseline_brier, test_count, latest_close, metrics_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record_id, created_at, symbol.upper(), horizon, direction,
            float(probability_up), float(results.get("accuracy", 0)),
            float(results.get("brier_score", 0)),
            float(results.get("baseline_brier", 0)),
            int(results.get("test_count", 0)), float(latest_close),
            json.dumps(payload),
        ))
    return record_id


def load_forecasts(limit: int = 500) -> pd.DataFrame:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM forecasts ORDER BY created_at DESC LIMIT ?",
            (int(limit),)
        ).fetchall()
    return pd.DataFrame([dict(row) for row in rows])


def save_evidence(record: dict) -> str:
    record_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect() as connection:
        connection.execute("""
            INSERT INTO evidence
            (id, created_at, claim, source_title, source_url, passage, evidence_type, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record_id, created_at, record["claim"], record["source_title"],
            record["source_url"], record["passage"], record["evidence_type"],
            record["status"],
        ))
    return record_id


def load_evidence() -> list[dict]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM evidence ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def delete_evidence(record_id: str) -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM evidence WHERE id = ?", (record_id,))


def clear_evidence() -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM evidence")


def load_portfolio(initial_capital: float = 1_000_000.0) -> dict:
    """Load the single-user paper portfolio, returning a clean default if absent."""
    with _connect() as connection:
        row = connection.execute(
            "SELECT cash, positions_json, transactions_json FROM portfolio_state WHERE id = 1"
        ).fetchone()
    if row is None:
        return {"cash": float(initial_capital), "positions": {}, "transactions": []}
    try:
        positions = json.loads(row["positions_json"])
        transactions = json.loads(row["transactions_json"])
        if not isinstance(positions, dict) or not isinstance(transactions, list):
            raise ValueError("Invalid portfolio payload")
        return {"cash": float(row["cash"]), "positions": positions, "transactions": transactions}
    except (TypeError, ValueError, json.JSONDecodeError):
        return {"cash": float(initial_capital), "positions": {}, "transactions": []}


def save_portfolio(cash: float, positions: dict, transactions: list[dict]) -> None:
    """Persist paper-trading state atomically in SQLite."""
    with _connect() as connection:
        connection.execute("""
            INSERT INTO portfolio_state (id, cash, positions_json, transactions_json, updated_at)
            VALUES (1, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                cash = excluded.cash,
                positions_json = excluded.positions_json,
                transactions_json = excluded.transactions_json,
                updated_at = excluded.updated_at
        """, (
            float(cash), json.dumps(positions), json.dumps(transactions),
            datetime.now(timezone.utc).isoformat(),
        ))


def is_valid_ticker(value: str) -> bool:
    """Validate a Yahoo Finance-style symbol before using it in data requests."""
    import re
    symbol = str(value).strip().upper()
    return bool(re.fullmatch(r"[A-Z0-9^][A-Z0-9.^=-]{0,24}", symbol))


def is_valid_source_url(value: str) -> bool:
    """Accept only absolute HTTP(S) URLs with a hostname."""
    try:
        parsed = urlparse(str(value).strip())
        return parsed.scheme in ("http", "https") and bool(parsed.hostname)
    except ValueError:
        return False


def screen_news_articles(articles: list[dict]) -> tuple[list[dict], dict]:
    """Flag observable news-pattern risks for human review, never classify truth."""
    suspicious_phrases = (
        "guaranteed profit", "100% return", "insider secret", "buy immediately",
        "multibagger guaranteed", "risk free", "stock will explode",
        "confirmed fraud", "company is bankrupt", "breaking scandal",
        "double your money", "sure shot", "no risk",
    )
    reviewed = []
    normalized_seen = []
    domains = set()
    dated_articles = []

    for article in articles:
        headline = str(article.get("title", "Untitled article")).strip()
        link = str(article.get("link", "")).strip()
        publisher = str(article.get("source", "Publisher not identified"))
        domain = (urlparse(link).hostname or "").lower()
        if domain.startswith("www."):
            domain = domain[4:]
        flags = []
        lower = headline.lower()

        matched = [phrase for phrase in suspicious_phrases if phrase in lower]
        if matched:
            flags.append("Promotional or sensational wording: " + ", ".join(matched))

        normalized = " ".join(lower.split())
        if any(SequenceMatcher(None, normalized, prior).ratio() >= 0.92
               for prior in normalized_seen):
            flags.append("Near-duplicate headline; check whether coverage is independent")
        normalized_seen.append(normalized)

        if not domain:
            flags.append("Publisher domain could not be identified")
        else:
            domains.add(domain)
        if publisher.strip().lower() in ("", "publisher not identified", "source not identified"):
            flags.append("Publisher name is not identified")
        if not is_valid_source_url(link):
            flags.append("Original article URL is missing or invalid")

        published_raw = str(article.get("published", "") or "").strip()
        published_iso = None
        try:
            published_dt = parsedate_to_datetime(published_raw)
            if published_dt.tzinfo is None:
                published_dt = published_dt.replace(tzinfo=timezone.utc)
            published_dt = published_dt.astimezone(timezone.utc)
            published_iso = published_dt.isoformat()
            dated_articles.append(published_dt)
            age_days = max(0.0, (datetime.now(timezone.utc) - published_dt).total_seconds() / 86400)
            if age_days > 7:
                flags.append("Older than 7 days; check whether this is recycled or stale coverage")
            if (published_dt - datetime.now(timezone.utc)).total_seconds() > 6 * 60 * 60:
                flags.append("Publication timestamp is unexpectedly in the future; verify feed metadata")
        except (TypeError, ValueError, OverflowError):
            if published_raw:
                flags.append("Publication timestamp could not be parsed")

        reviewed.append({
            "headline": headline,
            "source": publisher,
            "domain": domain or "Unknown",
            "link": link,
            "published": published_iso or published_raw or "Date unavailable",
            "flags": flags,
        })

    # A cluster of many stories in a short period can be a coordination or
    # breaking-news signal; it is never proof of manipulation by itself.
    burst_count = 0
    if dated_articles:
        dated_articles.sort()
        left = 0
        for right, timestamp in enumerate(dated_articles):
            while (timestamp - dated_articles[left]).total_seconds() > 24 * 60 * 60:
                left += 1
            burst_count = max(burst_count, right - left + 1)
    burst_detected = burst_count >= 4
    if burst_detected:
        for item in reviewed:
            if item["published"] != "Date unavailable":
                item["flags"].append(
                    "Publication burst: multiple stories appeared within a 24-hour window; investigate context"
                )

    domain_counts = {
        domain: sum(1 for item in reviewed if item["domain"] == domain)
        for domain in domains
    }
    top_domain = max(domain_counts, key=domain_counts.get) if domain_counts else None
    top_domain_count = domain_counts.get(top_domain, 0) if top_domain else 0
    source_concentration = (top_domain_count / len(reviewed)) if reviewed else 0.0
    if len(reviewed) >= 4 and source_concentration >= 0.5:
        for item in reviewed:
            if item["domain"] == top_domain:
                item["flags"].append(
                    "High source concentration: many scanned stories point to the same publisher domain"
                )
    summary = {
        "articles_scanned": len(reviewed),
        "flagged": sum(bool(item["flags"]) for item in reviewed),
        "unique_domains": len(domains),
        "source_diversity": (len(domains) / len(reviewed)) if reviewed else 0.0,
        "top_domain": top_domain or "Unknown",
        "top_domain_share": source_concentration,
        "max_24h_publication_cluster": burst_count,
        "publication_burst_detected": burst_detected,
    }
    return reviewed, summary

def calculate_return_metrics(close: pd.Series) -> dict:
    """Calculate transparent historical risk statistics from adjusted closes."""
    values = pd.to_numeric(close, errors="coerce").dropna()
    returns = values.pct_change().dropna()
    if len(values) < 2 or returns.empty:
        return {}
    wealth = (1 + returns).cumprod().reset_index(drop=True)
    wealth = pd.concat([pd.Series([1.0]), wealth], ignore_index=True)
    running_peak = wealth.cummax()
    drawdown = wealth / running_peak - 1
    annual_volatility = float(returns.std(ddof=1) * np.sqrt(252))
    lower_tail_cutoff = float(np.quantile(returns, 0.05))
    lower_tail = returns[returns <= lower_tail_cutoff]
    return {
        "observations": int(len(returns)),
        "total_return": float(values.iloc[-1] / values.iloc[0] - 1),
        "annualized_volatility": annual_volatility,
        "max_drawdown": float(drawdown.min()),
        "daily_var_95": float(np.quantile(returns, 0.05)),
        "daily_expected_shortfall_95": float(lower_tail.mean()) if len(lower_tail) else 0.0,
        "best_day": float(returns.max()),
        "worst_day": float(returns.min()),
    }
