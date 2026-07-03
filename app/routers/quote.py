"""
Quote Router — /api/v1/quote
==============================
Real-time price data for a single stock symbol.
"""

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel

from app.services import finnhub

router = APIRouter(tags=["Quote"])


# ---------------------------------------------------------------------------
# Response model
# ---------------------------------------------------------------------------

class QuoteResponse(BaseModel):
    symbol: str
    current_price: float        # c  — current price
    open: float                 # o  — open price of the day
    high: float                 # h  — high price of the day
    low: float                  # l  — low price of the day
    previous_close: float       # pc — previous close
    change: float               # d  — change (current - previous close)
    change_percent: float       # dp — percent change


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.get(
    "/quote",
    response_model=QuoteResponse,
    summary="Get real-time price quote for a stock symbol",
)
async def quote(
    request: Request,
    symbol: str = Query(..., min_length=1, description="Stock ticker, e.g. AAPL"),
):
    """
    Returns a clean real-time price snapshot from Finnhub `/quote`.
    All fields are normalised and renamed for ML pipeline consistency.
    """
    raw = await finnhub.get_quote(request, symbol)

    # Finnhub returns 0 for every field when a symbol is not found
    if raw.get("c", 0) == 0:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Symbol '{symbol.upper()}' not found or market closed.")

    return QuoteResponse(
        symbol=symbol.upper(),
        current_price=raw["c"],
        open=raw["o"],
        high=raw["h"],
        low=raw["l"],
        previous_close=raw["pc"],
        change=raw.get("d", 0.0),
        change_percent=raw.get("dp", 0.0),
    )
