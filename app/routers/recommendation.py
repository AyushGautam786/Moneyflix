from fastapi import APIRouter, Query
from pydantic import BaseModel
from datetime import datetime, timezone, timedelta
from app.database import get_db
from app.services.ticker import normalize_symbol

router = APIRouter(tags=["Recommendation"])

class RecommendationMetrics(BaseModel):
    aggregated_sentiment_index: float
    market_polarity_classification: str
    statistical_confidence: float
    action: str
    action_reason: str

class ComplianceData(BaseModel):
    sebi_advisory_status: str
    statutory_disclaimer: str

class RecommendationResponse(BaseModel):
    ticker: str
    calculation_window_hours: int
    articles_analyzed_count: int
    metrics: RecommendationMetrics
    compliance: ComplianceData

@router.get(
    "/recommendation",
    response_model=RecommendationResponse,
    summary="SEBI-Compliant Sentiment Recommendation Engine",
)
async def get_recommendation(
    ticker: str = Query(..., min_length=1, description="Stock ticker, e.g. RELIANCE"),
):
    db = get_db()
    normalized_ticker = normalize_symbol(ticker)
    
    # Track ticker
    await db.tracked_tickers.update_one(
        {"ticker": normalized_ticker.upper()},
        {"$set": {"ticker": normalized_ticker.upper()}},
        upsert=True
    )
    
    time_24h_ago = datetime.now(timezone.utc) - timedelta(hours=24)
    
    # Query records
    cursor = db.news_sentiment_store.find({
        "ticker": normalized_ticker.upper(),
        "timestamp": {"$gte": time_24h_ago}
    })
    
    records = await cursor.to_list(length=1000)
    
    finnhub_polarities = []
    domestic_polarities = []
    
    for r in records:
        if r["source"] == "finnhub":
            finnhub_polarities.append(r["polarity_score"])
        else:
            domestic_polarities.append(r["polarity_score"])
            
    finnhub_avg = sum(finnhub_polarities) / len(finnhub_polarities) if finnhub_polarities else 0.0
    domestic_avg = sum(domestic_polarities) / len(domestic_polarities) if domestic_polarities else 0.0
    
    # Weights
    asi = (finnhub_avg * 0.40) + (domestic_avg * 0.60)
    
    classification = "Neutral Trend Detected"
    if asi >= 0.5:
        classification = "High Polarity Positive Trends Detected"
    elif asi >= 0.2:
        classification = "Moderate Polarity Positive Trends Detected"
    elif asi <= -0.5:
        classification = "High Polarity Negative Trends Detected"
    elif asi <= -0.2:
        classification = "Moderate Polarity Negative Trends Detected"

    confidence = 0.5
    if len(records) > 10:
        confidence = 0.85
    elif len(records) > 5:
        confidence = 0.70

    if asi >= 0.25 and confidence >= 0.7:
        action = "BUY"
        action_reason = "Recent news sentiment is strongly positive."
    elif asi <= -0.25 and confidence >= 0.7:
        action = "SELL"
        action_reason = "Recent news sentiment is strongly negative."
    else:
        action = "HOLD"
        action_reason = "News sentiment is mixed or too weak to justify a clear move."
        
    return RecommendationResponse(
        ticker=normalized_ticker.upper(),
        calculation_window_hours=24,
        articles_analyzed_count=len(records),
        metrics=RecommendationMetrics(
            aggregated_sentiment_index=round(asi, 2),
            market_polarity_classification=classification,
            statistical_confidence=confidence,
            action=action,
            action_reason=action_reason
        ),
        compliance=ComplianceData(
            sebi_advisory_status="NON_ADVISORY_QUANTITATIVE_MODEL",
            statutory_disclaimer="Disclaimer: This output is a generated quantitative sentiment statistic based on public news text aggregation. It does not constitute certified financial investment advice under SEBI regulations. All modeling vectors are strictly for educational and paper-trading backtests."
        )
    )
