"""CSV dataset inspection and validation for SignalDesk AI's Dataset Lab."""
from __future__ import annotations

import re
import pandas as pd


ALIASES = {
    "date": {"date", "datetime", "timestamp", "tradedate", "tradingdate", "date_time", "time"},
    "symbol": {"symbol", "ticker", "tickersymbol", "security", "instrument"},
    "close": {"close", "adjclose", "adjustedclose", "closingprice", "price", "last"},
}


def _normalise_column(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def infer_columns(columns) -> dict[str, str | None]:
    """Suggest date, symbol and close columns using common dataset headers."""
    result = {}
    for kind, aliases in ALIASES.items():
        match = next(
            (column for column in columns if _normalise_column(column) in aliases),
            None,
        )
        result[kind] = match
    return result


def profile_dataset(frame: pd.DataFrame) -> dict:
    """Return a compact quality profile without changing the uploaded data."""
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Expected a pandas DataFrame.")
    inferred = infer_columns(frame.columns)
    date_range = None
    date_column = inferred["date"]
    if date_column:
        parsed = pd.to_datetime(frame[date_column], errors="coerce", utc=True).dropna()
        if not parsed.empty:
            date_range = {
                "start": parsed.min().date().isoformat(),
                "end": parsed.max().date().isoformat(),
            }
    symbol_count = None
    if inferred["symbol"]:
        symbol_count = int(frame[inferred["symbol"]].dropna().astype(str).nunique())
    numeric_columns = [
        str(column) for column in frame.columns
        if pd.api.types.is_numeric_dtype(frame[column])
    ]
    return {
        "rows": int(len(frame)),
        "columns": int(len(frame.columns)),
        "column_names": [str(column) for column in frame.columns],
        "duplicate_rows": int(frame.duplicated().sum()),
        "missing_cells": int(frame.isna().sum().sum()),
        "missing_by_column": {
            str(column): int(count)
            for column, count in frame.isna().sum().items()
            if count
        },
        "numeric_columns": numeric_columns,
        "inferred": inferred,
        "date_range": date_range,
        "symbol_count": symbol_count,
    }


def prepare_market_dataset(
    frame: pd.DataFrame,
    date_column: str,
    close_column: str,
    symbol_column: str | None = None,
    selected_symbol: str | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Validate and normalize a user-supplied daily price dataset."""
    for column in (date_column, close_column):
        if column not in frame.columns:
            raise ValueError(f"Column not found: {column}")
    if symbol_column and symbol_column not in frame.columns:
        raise ValueError(f"Symbol column not found: {symbol_column}")

    working = frame.copy()
    input_rows = len(working)
    if symbol_column and selected_symbol:
        working = working[
            working[symbol_column].astype(str).str.strip().str.upper()
            == str(selected_symbol).strip().upper()
        ].copy()

    working["_signaldesk_date"] = pd.to_datetime(
        working[date_column], errors="coerce", utc=True
    )
    working["_signaldesk_close"] = pd.to_numeric(
        working[close_column], errors="coerce"
    )
    invalid_dates = int(working["_signaldesk_date"].isna().sum())
    invalid_prices = int(
        (working["_signaldesk_close"].isna() | (working["_signaldesk_close"] <= 0)).sum()
    )
    valid = working[
        working["_signaldesk_date"].notna()
        & working["_signaldesk_close"].notna()
        & (working["_signaldesk_close"] > 0)
    ].copy()
    before_dedup = len(valid)
    dedupe_columns = ["_signaldesk_date"]
    if symbol_column and not selected_symbol:
        dedupe_columns.insert(0, symbol_column)
    valid = valid.sort_values("_signaldesk_date").drop_duplicates(
        subset=dedupe_columns, keep="last"
    )
    duplicates_removed = before_dedup - len(valid)

    output = pd.DataFrame({
        "Date": valid["_signaldesk_date"].dt.strftime("%Y-%m-%d"),
        "Close": valid["_signaldesk_close"].astype(float),
    })
    if symbol_column:
        output.insert(0, "Symbol", valid[symbol_column].astype(str).values)
    output = output.reset_index(drop=True)
    quality = {
        "input_rows_after_filter": int(len(working)),
        "valid_rows": int(len(output)),
        "invalid_dates": invalid_dates,
        "invalid_or_nonpositive_prices": invalid_prices,
        "duplicates_removed": int(duplicates_removed),
        "rows_removed_total": int(len(working) - len(output)),
        "original_file_rows": int(input_rows),
    }
    return output, quality
