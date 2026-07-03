"""
Chart Router — /api/v1/chart
==============================
Historical OHLC data from Angel One SmartAPI.
"""

from fastapi import APIRouter, Query, HTTPException
from typing import List, Any
from app.services.angel_client import angel_client

router = APIRouter(tags=["Chart"])

@router.get(
    "/chart",
    summary="Get historical OHLC candlestick data",
)
def chart(
    exchange: str = Query(..., description="Exchange segment, e.g., NSE"),
    symboltoken: str = Query(..., description="Symbol token, e.g., 3045"),
    interval: str = Query("ONE_DAY", description="Interval: ONE_MINUTE, FIVE_MINUTE, ONE_DAY, etc."),
    fromdate: str = Query(..., description="From date: YYYY-MM-DD HH:MM"),
    todate: str = Query(..., description="To date: YYYY-MM-DD HH:MM"),
):
    """
    Fetches historical OHLC arrays.
    """
    if not angel_client.session:
        raise HTTPException(status_code=503, detail="Angel One session not established.")

    params = {
        "exchange": exchange,
        "symboltoken": symboltoken,
        "interval": interval,
        "fromdate": fromdate,
        "todate": todate
    }

    try:
        data = angel_client.get_historical(params)
        if data and data.get("status"):
            # data['data'] is a list of [timestamp, open, high, low, close, volume]
            return {"status": "success", "data": data.get("data", [])}
        else:
            raise HTTPException(status_code=400, detail=f"Angel One Error: {data.get('message')}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
