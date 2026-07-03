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
    """
    if not angel_client.session:
        raise HTTPException(status_code=503, detail="Angel One session not established.")

    try:
        data = angel_client.get_ltp(exchange, tradingsymbol, symboltoken)
        if data and data.get("status"):
            # Angel returns {'status': True, 'message': 'SUCCESS', 'errorcode': '', 'data': {'exchange': 'NSE', 'tradingsymbol': 'SBIN-EQ', 'symboltoken': '3045', 'open': 821.5, 'high': 832.9, 'low': 821.5, 'close': 821.05, 'ltp': 832.25}}
            ltp_data = data.get("data", {})
            return PriceResponse(
                exchange=ltp_data.get("exchange", exchange),
                tradingsymbol=ltp_data.get("tradingsymbol", tradingsymbol),
                symboltoken=ltp_data.get("symboltoken", symboltoken),
                ltp=ltp_data.get("ltp", 0.0),
            )
        else:
            raise HTTPException(status_code=400, detail=f"Angel One Error: {data.get('message')}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
