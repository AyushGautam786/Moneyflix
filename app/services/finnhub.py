"""
Finnhub Service
===============
Thin wrapper around the Finnhub REST API.
All raw HTTP calls are centralised here so routers stay clean.
"""

import httpx
from fastapi import HTTPException, Request

from app.config import settings


def _client(request: Request) -> httpx.AsyncClient:
    """Return the shared async client stored on app state."""
    return request.app.state.http_client


def _auth_params(extra: dict | None = None) -> dict:
    """Merge caller params with the Finnhub API key."""
    params = {"token": settings.finnhub_api_key}
    if extra:
        params.update(extra)
    return params


async def _get(request: Request, path: str, params: dict) -> dict:
    """Execute a GET request against Finnhub and handle HTTP errors."""
    url = f"{settings.finnhub_base_url}{path}"
    try:
        response = await _client(request).get(url, params=_auth_params(params))
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"Finnhub error: {exc.response.text}",
        )
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Could not reach Finnhub: {exc}",
        )


# ---------------------------------------------------------------------------
# Public helpers called by routers
# ---------------------------------------------------------------------------

async def search_symbols(request: Request, query: str) -> dict:
    return await _get(request, "/search", {"q": query})


async def get_quote(request: Request, symbol: str) -> dict:
    return await _get(request, "/quote", {"symbol": symbol.upper()})


async def get_company_news(
    request: Request, symbol: str, from_date: str, to_date: str
) -> list:
    return await _get(
        request,
        "/company-news",
        {"symbol": symbol.upper(), "from": from_date, "to": to_date},
    )
