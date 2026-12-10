"""Strict normalization for user-entered market symbols.

Only symbols composed of characters accepted by common Yahoo Finance tickers
are allowed. This is input validation, not proof that a symbol exists.
"""
from __future__ import annotations

import re


_SYMBOL_PATTERN = re.compile(r"^[A-Z0-9^][A-Z0-9.^=_-]{0,23}$")


def normalize_ticker_symbol(value: object) -> str:
    """Return a normalized ticker or raise ValueError for unsafe input."""
    if not isinstance(value, str):
        raise ValueError("Stock symbols must be supplied as text.")
    symbol = value.strip().upper()
    if not symbol:
        raise ValueError("Enter a stock symbol.")
    if len(symbol) > 24 or not _SYMBOL_PATTERN.fullmatch(symbol):
        raise ValueError(
            "Use a valid ticker format (letters, numbers, '.', '-', '^' or '='; maximum 24 characters)."
        )
    if ".." in symbol or symbol.endswith((".", "-", "^", "=")):
        raise ValueError("The stock symbol has an invalid ending or repeated separator.")
    return symbol
