from __future__ import annotations


def normalize_symbol(symbol: str | None) -> str:
    """Normalize exchange-style tickers to a Finnhub-friendly symbol."""
    if not symbol:
        return ""

    normalized = str(symbol).strip().upper()
    if "-" in normalized:
        normalized = normalized.split("-", 1)[0]

    return normalized
