"""
Price Router — /api/v1/price
==============================
Live price from Angel One SmartAPI.
"""

from fastapi import APIRouter, Query, HTTPException
from pydantic import BaseModel

from app.services.angel_client import angel_client

router = APIRouter(tags=["Price"])

class PriceResponse(BaseModel):
    exchange: str
    tradingsymbol: str
    symboltoken: str
    ltp: float

@router.get(
    "/price",
    response_model=PriceResponse,
    summary="Get Last Traded Price (LTP) from Angel One",
)
def price(
    exchange: str = Query(..., description="Exchange segment, e.g., NSE"),
    tradingsymbol: str = Query(..., description="Trading symbol, e.g., SBIN-EQ"),
    symboltoken: str = Query(..., description="Symbol token, e.g., 3045"),
):
    """
    Returns the exact Last Traded Price (LTP) from Angel One.
    Falls back to 0 when the broker session is unavailable.
    """
    if not angel_client.session:
        return PriceResponse(
            exchange=exchange,
            tradingsymbol=tradingsymbol,
            symboltoken=symboltoken,
            ltp=0.0,
        )

    try:
        data = angel_client.get_ltp(exchange, tradingsymbol, symboltoken)
        if data and data.get("status"):
            ltp_data = data.get("data", {})
            return PriceResponse(
                exchange=ltp_data.get("exchange", exchange),
                tradingsymbol=ltp_data.get("tradingsymbol", tradingsymbol),
                symboltoken=ltp_data.get("symboltoken", symboltoken),
                ltp=ltp_data.get("ltp", 0.0),
            )
        return PriceResponse(
            exchange=exchange,
            tradingsymbol=tradingsymbol,
            symboltoken=symboltoken,
            ltp=0.0,
        )
    except Exception:
        return PriceResponse(
            exchange=exchange,
            tradingsymbol=tradingsymbol,
            symboltoken=symboltoken,
            ltp=0.0,
        )
