"""
Real-Time Stock Sentiment & Price API
======================================
Prototype Phase — Centralized Finnhub data proxy for NLP/ML pipeline.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import httpx

from app.routers import search, quote, news, price, chart, recommendation
from app.services.angel_client import angel_client

from app.database import connect_to_mongo, close_mongo_connection
from app.worker import stop_worker

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create a shared async HTTP client
    app.state.http_client = httpx.AsyncClient(timeout=10.0)
    
    # Connect to Angel One (best effort)
    try:
        angel_client.connect()
    except Exception as exc:
        print(f"Angel One startup skipped: {exc}")
    
    # Initialize MongoDB (best effort)
    try:
        await connect_to_mongo()
    except Exception as exc:
        print(f"Mongo startup skipped: {exc}")
    
    # Initialize FinBERT placeholder
    app.state.finbert = None
    
    yield
    # Shutdown
    stop_worker()
    await close_mongo_connection()
    await app.state.http_client.aclose()


app = FastAPI(
    title="Stock Sentiment & Price API",
    description=(
        "Backend data proxy for real-time stock prices and financial news, "
        "designed to feed an NLP/ML sentiment-trading pipeline."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten in production
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(search.router, prefix="/api/v1")
app.include_router(quote.router,  prefix="/api/v1")
app.include_router(news.router,   prefix="/api/v1")
app.include_router(price.router,  prefix="/api/v1")
app.include_router(chart.router,  prefix="/api/v1")
app.include_router(recommendation.router, prefix="/api/v1")


@app.get("/", tags=["Health"])
@app.head("/", tags=["Health"])
async def root():
    return {"status": "ok", "message": "Stock Sentiment API is running."}
