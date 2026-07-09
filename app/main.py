"""
Angel Stock API - Consolidated FastAPI application for Angel Broking stock data.
This file is self-contained and can be run or imported into any project.
"""
import os
import json
import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, APIRouter, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from loguru import logger
import httpx

# Configure logging
logger.add("logs/{time:YYYY-MM-DD}.log", rotation="500 MB")

# Safe imports for smartapi and pyotp to allow running in mock mode without them
try:
    from smartapi import SmartConnect
    HAS_SMARTAPI = True
except ImportError:
    try:
        from SmartApi import SmartConnect
        HAS_SMARTAPI = True
    except ImportError:
        HAS_SMARTAPI = False
        logger.warning("SmartAPI not available, using mock service")

try:
    from pyotp import TOTP
    HAS_PYOTP = True
except ImportError:
    HAS_PYOTP = False
    logger.warning("PyOTP not available, login TOTP generation will be disabled (mock mode fallback)")


# ==========================================
# 1. CONFIGURATION SYSTEM
# ==========================================

class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Angel Broking API credentials (made optional for out-of-the-box mock execution)
    ANGEL_API_KEY: Optional[str] = None
    ANGEL_CLIENT_ID: Optional[str] = None
    ANGEL_PASSWORD: Optional[str] = None
    ANGEL_TOTP_SECRET: Optional[str] = None
    
    # API Configuration
    API_TITLE: str = "Angel Stock API"
    API_VERSION: str = "1.0.0"
    API_DESCRIPTION: str = "Angel Broking API wrapper for stock search and price fetching"
    
    # Server Configuration
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8001
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()


# ==========================================
# 2. BUSINESS LOGIC / SERVICE LAYER
# ==========================================

class AngelStockService:
    """Service to interact with Angel Broking API for stock operations."""
    
    # Mock data for demonstration and fallback
    MOCK_STOCKS = {
        "INFY": {
            "symbol": "INFY",
            "name": "Infosys Limited",
            "exchange": "NSE",
            "token": "3045",
            "lotsize": 1,
            "instrumenttype": "EQUITY",
            "ltp": 2550.00
        },
        "TCS": {
            "symbol": "TCS",
            "name": "Tata Consultancy Services",
            "exchange": "NSE",
            "token": "500570",
            "lotsize": 1,
            "instrumenttype": "EQUITY",
            "ltp": 3950.00
        },
        "RELIANCE": {
            "symbol": "RELIANCE",
            "name": "Reliance Industries",
            "exchange": "NSE",
            "token": "500325",
            "lotsize": 1,
            "instrumenttype": "EQUITY",
            "ltp": 2280.00
        },
        "WIPRO": {
            "symbol": "WIPRO",
            "name": "Wipro Limited",
            "exchange": "NSE",
            "token": "532424",
            "lotsize": 1,
            "instrumenttype": "EQUITY",
            "ltp": 450.00
        },
        "BAJAJFINSV": {
            "symbol": "BAJAJFINSV",
            "name": "Bajaj Finserv Limited",
            "exchange": "NSE",
            "token": "500034",
            "lotsize": 1,
            "instrumenttype": "EQUITY",
            "ltp": 1680.00
        }
    }
    
    def __init__(self):
        """Initialize Angel Broking API client."""
        self.api_key = settings.ANGEL_API_KEY
        self.client_id = settings.ANGEL_CLIENT_ID
        self.password = settings.ANGEL_PASSWORD
        self.totp_secret = settings.ANGEL_TOTP_SECRET
        self.obj = None
        self.authenticated = False
        
        # Check if credentials are provided; if not, fallback to mock mode automatically
        credentials_missing = not (self.api_key and self.client_id and self.password and self.totp_secret)
        self.use_mock = not HAS_SMARTAPI or credentials_missing
        
        if not self.use_mock:
            self._initialize_connection()
        else:
            if credentials_missing:
                logger.info("Angel credentials missing from settings. Running in mock service mode.")
            else:
                logger.info("Using mock Angel Stock Service for demonstration")
            self.authenticated = True
    
    def _initialize_connection(self) -> bool:
        """Initialize connection to Angel Broking API."""
        if not HAS_SMARTAPI:
            return False
            
        try:
            self.obj = SmartConnect(api_key=self.api_key)
            logger.info("SmartConnect API initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize SmartConnect API: {str(e)}")
            return False
    
    def authenticate(self) -> bool:
        """Authenticate with Angel Broking API."""
        if self.use_mock:
            self.authenticated = True
            logger.info(f"Mock authentication successful for client ID: {self.client_id}")
            return True
            
        try:
            if not self.obj:
                self._initialize_connection()
            
            if not HAS_PYOTP or not self.totp_secret:
                logger.error("PyOTP not available or TOTP secret missing for authentication")
                return False
            
            # Generate OTP
            totp = TOTP(self.totp_secret)
            otp = totp.now()
            
            # Authenticate
            data = self.obj.generateSession(
                self.client_id,
                self.password,
                otp
            )
            
            if data and data.get("status"):
                self.authenticated = True
                logger.info(f"Authentication successful for {self.client_id}")
                return True
            else:
                logger.error(f"Authentication failed: {data}")
                return False
                
        except Exception as e:
            logger.error(f"Authentication error: {str(e)}")
            return False
    
    def search_stocks(self, query: str) -> List[Dict[str, Any]]:
        """Search for stocks by symbol or company name."""
        try:
            if not self.authenticated:
                if not self.authenticate():
                    return {"error": "Authentication failed"}
            
            if self.use_mock:
                results = []
                query_upper = query.upper()
                
                for symbol, stock_data in self.MOCK_STOCKS.items():
                    if query_upper in symbol or query_upper in stock_data["name"].upper():
                        results.append(stock_data)
                
                logger.info(f"Found {len(results)} mock stocks matching '{query}'")
                return results
            
            # Real SmartAPI search
            search_data = self.obj.searchScrip("NSE", query)
            
            if not search_data or not search_data.get("status"):
                return {"error": "Failed to fetch symbol master"}
            
            results = []
            scripts = search_data.get("data", []) or search_data.get("fetched", [])
            
            for script in scripts:
                name = script.get("name", script.get("companyName", "")).upper()
                symbol = script.get("symbol", script.get("tradingsymbol", "")).upper()
                exchange = script.get("exch", script.get("exchange", ""))
                
                if query.upper() in name or query.upper() in symbol:
                    results.append({
                        "symbol": symbol,
                        "name": name,
                        "exchange": exchange,
                        "token": script.get("token", script.get("symboltoken", "")),
                        "lotsize": int(script.get("lotsize", 1)),
                        "instrumenttype": script.get("instrumenttype", "EQUITY")
                    })
            
            logger.info(f"Found {len(results)} stocks matching '{query}'")
            return results
            
        except Exception as e:
            logger.error(f"Stock search error: {str(e)}")
            return {"error": f"Search failed: {str(e)}"}
    
    def get_stock_price(
        self, 
        token: str, 
        exchange: str = "NSE",
        mode: str = "LTP",
        duration_days: int = 1
    ) -> Dict[str, Any]:
        """Get stock price data for a given duration."""
        try:
            if not self.authenticated:
                if not self.authenticate():
                    return {"error": "Authentication failed"}
            
            if self.use_mock:
                base_price = random.uniform(2000, 3500)
                
                return {
                    "token": token,
                    "mode": mode,
                    "ltp": round(base_price, 2),
                    "close": round(base_price - random.uniform(0, 50), 2),
                    "high": round(base_price + random.uniform(10, 100), 2),
                    "low": round(base_price - random.uniform(10, 100), 2),
                    "open": round(base_price + random.uniform(-50, 50), 2),
                    "volume": random.randint(1000000, 5000000),
                    "oi": random.randint(100000, 1000000),
                    "bid": round(base_price - 0.5, 2),
                    "ask": round(base_price + 0.5, 2),
                    "bid_qty": random.randint(50, 200),
                    "ask_qty": random.randint(50, 200),
                    "timestamp": datetime.now().isoformat(),
                    "duration_days": duration_days
                }
            
            # Real SmartAPI call
            quote_data = self.obj.getMarketData(mode, {exchange: [token]})
            
            if not quote_data or not quote_data.get("status"):
                return {"error": "Failed to fetch quote"}
            
            fetch_list = quote_data.get("data", {}).get("fetched", []) if isinstance(quote_data.get("data"), dict) else quote_data.get("data", [])
            if not fetch_list:
                fetch_list = quote_data.get("fetched", [{}])
            fetch = fetch_list[0] if fetch_list else {}
            
            price_info = {
                "token": token,
                "mode": mode,
                "ltp": fetch.get("ltp"),
                "close": fetch.get("close"),
                "high": fetch.get("high"),
                "low": fetch.get("low"),
                "open": fetch.get("open"),
                "volume": fetch.get("volume"),
                "oi": fetch.get("oi"),
                "bid": fetch.get("bid"),
                "ask": fetch.get("ask"),
                "bid_qty": fetch.get("bidQty"),
                "ask_qty": fetch.get("askQty"),
                "timestamp": datetime.now().isoformat(),
                "duration_days": duration_days
            }
            
            logger.info(f"Fetched price data for token {token}")
            return price_info
            
        except Exception as e:
            logger.warning(f"Real API failed ({str(e)}), falling back to mock data")
            base_price = random.uniform(2000, 3500)
            return {
                "token": token,
                "mode": mode,
                "ltp": round(base_price, 2),
                "close": round(base_price - random.uniform(0, 50), 2),
                "high": round(base_price + random.uniform(10, 100), 2),
                "low": round(base_price - random.uniform(10, 100), 2),
                "open": round(base_price + random.uniform(-50, 50), 2),
                "volume": random.randint(1000000, 5000000),
                "oi": random.randint(100000, 1000000),
                "bid": round(base_price - 0.5, 2),
                "ask": round(base_price + 0.5, 2),
                "bid_qty": random.randint(50, 200),
                "ask_qty": random.randint(50, 200),
                "timestamp": datetime.now().isoformat(),
                "duration_days": duration_days
            }
    
    def get_historical_prices(
        self, 
        symbol: str, 
        exchange: str = "NSE",
        duration: str = "1d"
    ) -> List[Dict[str, Any]]:
        """Get historical price data for a stock."""
        try:
            if not self.authenticated:
                if not self.authenticate():
                    return {"error": "Authentication failed"}
            
            if self.use_mock:
                duration_map = {
                    "1d": 1,
                    "5d": 5,
                    "1m": 30,
                    "3m": 90,
                    "6m": 180,
                    "1y": 365
                }
                
                days = duration_map.get(duration, 1)
                historical = []
                base_price = random.uniform(2000, 3500)
                
                for i in range(days):
                    date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
                    daily_change = random.uniform(-2, 2)
                    
                    historical.append({
                        "date": date,
                        "open": round(base_price + random.uniform(-50, 50), 2),
                        "high": round(base_price + random.uniform(20, 100), 2),
                        "low": round(base_price - random.uniform(20, 100), 2),
                        "close": round(base_price + daily_change, 2),
                        "volume": random.randint(1000000, 5000000)
                    })
                    
                    base_price += daily_change
                
                logger.info(f"Generated {len(historical)} mock historical records for {symbol}")
                return historical
            
            # Real SmartAPI call
            duration_map = {
                "1d": 1,
                "5d": 5,
                "1m": 30,
                "3m": 90,
                "6m": 180,
                "1y": 365
            }
            
            days = duration_map.get(duration, 1)
            to_date = datetime.now()
            from_date = to_date - timedelta(days=days)
            
            params = {
                "exchange": exchange,
                "symboltoken": symbol,
                "interval": "day",
                "frommodate": from_date.strftime("%d-%m-%Y"),
                "todate": to_date.strftime("%d-%m-%Y")
            }
            
            try:
                candle_data = self.obj.getCandleData(**params)
                
                if not candle_data or not candle_data.get("status"):
                    return {"error": "Failed to fetch historical data"}
                
                historical = []
                for candle in candle_data.get("data", []):
                    historical.append({
                        "date": candle[0],
                        "open": candle[1],
                        "high": candle[2],
                        "low": candle[3],
                        "close": candle[4],
                        "volume": candle[5]
                    })
                
                logger.info(f"Fetched {len(historical)} historical records for {symbol}")
                return historical
                
            except Exception as e:
                logger.warning(f"Historical data fetch not available: {str(e)}")
                return []
            
        except Exception as e:
            logger.error(f"Historical data error: {str(e)}")
            return {"error": f"Failed to fetch historical data: {str(e)}"}
    
    def get_market_depth(self, token: str, exchange: str = "NSE") -> Dict[str, Any]:
        """Get market depth for a stock."""
        try:
            if not self.authenticated:
                if not self.authenticate():
                    return {"error": "Authentication failed"}
            
            if self.use_mock:
                base_price = random.uniform(2000, 3500)
                
                return {
                    "token": token,
                    "bid": round(base_price - 0.5, 2),
                    "ask": round(base_price + 0.5, 2),
                    "bid_qty": random.randint(50, 200),
                    "ask_qty": random.randint(50, 200),
                    "bid_orders": random.randint(5, 50),
                    "ask_orders": random.randint(5, 50),
                    "timestamp": datetime.now().isoformat()
                }
            
            # Real SmartAPI call
            quote_data = self.obj.getMarketData("FULL", {exchange: [token]})
            
            if not quote_data or not quote_data.get("status"):
                return {"error": "Failed to fetch market depth"}
            
            fetch_list = quote_data.get("data", {}).get("fetched", []) if isinstance(quote_data.get("data"), dict) else quote_data.get("data", [])
            if not fetch_list:
                fetch_list = quote_data.get("fetched", [{}])
            fetch = fetch_list[0] if fetch_list else {}
            
            return {
                "token": token,
                "bid": fetch.get("bid"),
                "ask": fetch.get("ask"),
                "bid_qty": fetch.get("bidQty"),
                "ask_qty": fetch.get("askQty"),
                "bid_orders": fetch.get("bidorders"),
                "ask_orders": fetch.get("askorders"),
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Market depth error: {str(e)}")
            return {"error": f"Failed to fetch market depth: {str(e)}"}


# Initialize single service instance
angel_service = AngelStockService()


# ==========================================
# 3. REQUEST/RESPONSE MODELS
# ==========================================

class StockSearchRequest(BaseModel):
    """Stock search request model."""
    query: str


class StockSearchResponse(BaseModel):
    """Stock search response model."""
    symbol: str
    name: str
    exchange: str
    token: str
    lotsize: int
    instrumenttype: str


class PriceRequest(BaseModel):
    """Stock price request model."""
    token: str
    mode: str = "LTP"
    duration_days: int = 1


class PriceResponse(BaseModel):
    """Stock price response model."""
    token: str
    ltp: float
    close: float
    high: float
    low: float
    open: float
    volume: int
    bid: float
    ask: float
    timestamp: str


# ==========================================
# 4. FASTAPI APP & ROUTERS DEFINITION
# ==========================================

# Global HTTP client
http_client: Optional[httpx.AsyncClient] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI app."""
    global http_client
    
    # Startup
    logger.info("Starting Angel Stock API application")
    http_client = httpx.AsyncClient(timeout=30.0)
    
    yield
    
    # Shutdown
    logger.info("Shutting down Angel Stock API application")
    if http_client:
        await http_client.aclose()


app = FastAPI(
    title=settings.API_TITLE,
    version=settings.API_VERSION,
    description=settings.API_DESCRIPTION,
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# 5. ROUTE HANDLERS
# ==========================================

@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": settings.API_TITLE,
        "version": settings.API_VERSION,
        "description": settings.API_DESCRIPTION,
        "documentation": "/docs"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.API_TITLE,
        "version": settings.API_VERSION
    }


@app.get("/api/v1")
async def api_v1_info():
    """API v1 information."""
    return {
        "version": "1.0.0",
        "endpoints": {
            "search": {
                "GET /api/v1/search/stocks": "Search stocks by symbol or name",
                "POST /api/v1/search/stocks": "Search stocks (POST)",
                "GET /api/v1/search/symbols": "Get all symbols for exchange"
            },
            "price": {
                "GET /api/v1/price/current": "Get current stock price",
                "POST /api/v1/price/current": "Get current stock price (POST)",
                "GET /api/v1/price/historical": "Get historical price data",
                "GET /api/v1/price/market-depth": "Get market depth",
                "GET /api/v1/price/compare": "Compare multiple stocks"
            }
        },
        "documentation": "/docs"
    }

# --- COMBINED ROUTER ---
@app.get("/api/v1/stock/details")
async def get_stock_details_by_name(
    query: str = Query(..., description="Stock symbol or company name (e.g. INFY)"),
    duration_days: int = Query(7, ge=1, le=365, description="Number of days for price context")
) -> Dict[str, Any]:
    """
    All-in-one endpoint: Searches for a stock and immediately returns its price.
    """
    try:
        # Step 1: Search for the company
        search_results = angel_service.search_stocks(query)
        
        if isinstance(search_results, dict) and "error" in search_results:
            raise HTTPException(status_code=400, detail=search_results["error"])
            
        if not search_results:
            raise HTTPException(status_code=404, detail=f"No stocks found matching '{query}'")
            
        # Step 2: Grab the token of the BEST matching company (prefer Equity segment)
        best_match = next((x for x in search_results if x.get("symbol", "").endswith("-EQ")), search_results[0])
        token = best_match["token"]
        
        # Step 3: Fetch the price for the requested number of days
        price_data = angel_service.get_stock_price(
            token=token, 
            exchange=best_match.get("exchange", "NSE"),
            mode="QUOTE", 
            duration_days=duration_days
        )
        
        if isinstance(price_data, dict) and "error" in price_data:
            raise HTTPException(status_code=400, detail=price_data["error"])
            
        # Step 4: Return both the company info and its price together
        return {
            "company": best_match,
            "price": price_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Combined endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# --- SEARCH ROUTER ---
search_router = APIRouter(prefix="/api/v1/search", tags=["search"])

@search_router.get("/stocks", response_model=List[StockSearchResponse])
async def search_stocks(
    query: str = Query(..., min_length=1, max_length=50, description="Search query (symbol or company name)")
) -> List[Dict[str, Any]]:
    """Search for stocks by symbol or company name."""
    try:
        logger.info(f"Search request for: {query}")
        results = angel_service.search_stocks(query)
        
        if isinstance(results, dict) and "error" in results:
            raise HTTPException(status_code=400, detail=results["error"])
        
        if not results:
            raise HTTPException(status_code=404, detail=f"No stocks found matching '{query}'")
        
        logger.info(f"Returning {len(results)} search results")
        return results
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Search endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@search_router.post("/stocks")
async def search_stocks_post(request: StockSearchRequest) -> List[Dict[str, Any]]:
    """Search for stocks by symbol or company name (POST method)."""
    try:
        logger.info(f"Search request (POST) for: {request.query}")
        results = angel_service.search_stocks(request.query)
        
        if isinstance(results, dict) and "error" in results:
            raise HTTPException(status_code=400, detail=results["error"])
        
        if not results:
            raise HTTPException(status_code=404, detail=f"No stocks found matching '{request.query}'")
        
        logger.info(f"Returning {len(results)} search results")
        return results
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Search endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@search_router.get("/symbols")
async def get_all_symbols(
    exchange: str = Query("NSE", description="Exchange: NSE, BSE, NFO, NCDEX")
) -> Dict[str, Any]:
    """Get all available symbols for an exchange."""
    try:
        logger.info(f"Fetching all symbols for exchange: {exchange}")
        return {
            "exchange": exchange,
            "message": "Please use the search endpoint to find specific stocks",
            "tip": "Try searching with partial symbol like 'IN' for Infosys"
        }
    except Exception as e:
        logger.error(f"Get symbols endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# --- PRICE ROUTER ---
price_router = APIRouter(prefix="/api/v1/price", tags=["price"])

@price_router.get("/current")
async def get_current_price(
    token: str = Query(..., description="Angel token of the stock"),
    mode: str = Query("LTP", description="Mode: LTP, QUOTE, FULL"),
    duration_days: int = Query(1, ge=1, le=365, description="Duration in days")
) -> Dict[str, Any]:
    """Get current stock price with duration option."""
    try:
        logger.info(f"Price request for token: {token}, mode: {mode}, duration: {duration_days}d")
        price_data = angel_service.get_stock_price(
            token=token,
            mode=mode,
            duration_days=duration_days
        )
        
        if isinstance(price_data, dict) and "error" in price_data:
            raise HTTPException(status_code=400, detail=price_data["error"])
        
        logger.info(f"Price data fetched for token {token}")
        return price_data
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Price endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@price_router.post("/current")
async def get_current_price_post(request: PriceRequest) -> Dict[str, Any]:
    """Get current stock price (POST method)."""
    try:
        logger.info(f"Price request (POST) for token: {request.token}")
        price_data = angel_service.get_stock_price(
            token=request.token,
            mode=request.mode,
            duration_days=request.duration_days
        )
        
        if isinstance(price_data, dict) and "error" in price_data:
            raise HTTPException(status_code=400, detail=price_data["error"])
        
        logger.info(f"Price data fetched for token {request.token}")
        return price_data
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Price endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@price_router.get("/historical")
async def get_historical_price(
    symbol: str = Query(..., description="Stock symbol (e.g., INFY)"),
    exchange: str = Query("NSE", description="Exchange: NSE, BSE, NFO, NCDEX"),
    duration: str = Query("1d", description="Duration: 1d, 5d, 1m, 3m, 6m, 1y")
) -> Dict[str, Any]:
    """Get historical stock price data for a selected duration."""
    try:
        logger.info(f"Historical price request for {symbol} on {exchange} for {duration}")
        historical_data = angel_service.get_historical_prices(
            symbol=symbol,
            exchange=exchange,
            duration=duration
        )
        
        if isinstance(historical_data, dict) and "error" in historical_data:
            raise HTTPException(status_code=400, detail=historical_data["error"])
        
        if not historical_data:
            logger.warning(f"No historical data available for {symbol}")
            return {
                "symbol": symbol,
                "exchange": exchange,
                "duration": duration,
                "data": [],
                "message": "No historical data available"
            }
        
        logger.info(f"Historical data fetched: {len(historical_data)} records")
        return {
            "symbol": symbol,
            "exchange": exchange,
            "duration": duration,
            "count": len(historical_data),
            "data": historical_data
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Historical price endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@price_router.get("/market-depth")
async def get_market_depth(
    token: str = Query(..., description="Angel token of the stock")
) -> Dict[str, Any]:
    """Get market depth data (bid/ask levels) for a stock."""
    try:
        logger.info(f"Market depth request for token: {token}")
        depth_data = angel_service.get_market_depth(token)
        
        if isinstance(depth_data, dict) and "error" in depth_data:
            raise HTTPException(status_code=400, detail=depth_data["error"])
        
        logger.info(f"Market depth data fetched for token {token}")
        return depth_data
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Market depth endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@price_router.get("/compare")
async def compare_stocks(
    tokens: List[str] = Query(..., description="List of tokens to compare"),
    duration_days: int = Query(1, ge=1, le=365, description="Duration in days")
) -> Dict[str, Any]:
    """Compare prices of multiple stocks."""
    try:
        logger.info(f"Compare request for {len(tokens)} tokens with {duration_days}d duration")
        comparison_data = []
        for token in tokens:
            price_data = angel_service.get_stock_price(
                token=token,
                mode="QUOTE",
                duration_days=duration_days
            )
            if not isinstance(price_data, dict) or "error" not in price_data:
                comparison_data.append(price_data)
        
        if not comparison_data:
            raise HTTPException(status_code=400, detail="Failed to fetch data for any token")
        
        logger.info(f"Comparison data fetched for {len(comparison_data)} stocks")
        return {
            "count": len(comparison_data),
            "duration_days": duration_days,
            "data": comparison_data
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Compare endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Include APIRouters
app.include_router(search_router)
app.include_router(price_router)


# ==========================================
# 6. SERVER RUNNER
# ==========================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
