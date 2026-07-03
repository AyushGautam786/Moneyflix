"""
Search Router — /api/v1/search
================================
Search for a stock ticker symbol by company name.
"""

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel

from app.services import finnhub

router = APIRouter(tags=["Search"])


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class SymbolResult(BaseModel):
    description: str
    symbol: str


class SearchResponse(BaseModel):
    results: list[SymbolResult]


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.get(
    "/search",
    response_model=SearchResponse,
    summary="Search for a stock ticker by company name",
)
async def search(
    request: Request,
    query: str = Query(..., min_length=1, description="Company name or partial ticker"),
):
    """
    Calls Finnhub `/search`, strips exchange noise, and returns a
    clean list of `{ description, symbol }` objects ready for the ML pipeline.
    """
    raw = await finnhub.search_symbols(request, query)

    # Finnhub returns a `result` list inside the JSON envelope
    results = [
        SymbolResult(
            description=item.get("description", "").upper(),
            symbol=item.get("symbol", "").upper(),
        )
        for item in raw.get("result", [])
        # Keep only real equity symbols (no ISIN noise, no empty strings)
        if item.get("symbol") and item.get("type", "").upper() in ("", "EQS", "COMMON STOCK", "ORDINARY SHARE")
    ]

    return SearchResponse(results=results)
