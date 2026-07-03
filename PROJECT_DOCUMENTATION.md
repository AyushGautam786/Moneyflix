# MoneyFlix Tracker: Comprehensive System & Replication Guide

This document provides a detailed breakdown of the MoneyFlix Tracker project. It is designed to act as both a **Product Requirements Document (PRD)** and a **Replication Guide** for Software Engineers (SWEs) or Large Language Models (LLMs) to rebuild this project from scratch. 

The project is modularized into two distinct parts: the **FastAPI Backend** and the **React Frontend**. Developers can choose to build either or both.

---

## 1. Project Overview
**MoneyFlix Tracker** is a modern, web-based financial dashboard inspired by platforms like Groww. It allows users to track stock prices, view historical price movements via dynamic area charts, manage a personalized portfolio, and read real-time news augmented with AI-powered sentiment analysis.

**Core Stack:**
*   **Backend:** Python, FastAPI, Angel One SmartAPI, Finnhub API, HuggingFace Transformers.
*   **Frontend:** React (Vite), Tailwind CSS, Recharts, Axios, Lucide React.

---

## 2. Backend (FastAPI) Architecture & Implementation

The backend serves as a resilient middleware layer. It aggregates data from third-party APIs (Angel One and Finnhub), processes AI sentiment, and serves clean JSON to the frontend.

### 2.1 Dependencies & Setup
To replicate the backend, the following environment is required:
*   **Python:** 3.10+
*   **Core Libraries:** `fastapi`, `uvicorn`, `pydantic`, `python-dotenv`, `httpx` (for async requests).
*   **AI/ML:** `transformers`, `torch` (for local sentiment analysis).
*   **Broker APIs:** `SmartApi` (Angel One official Python SDK).

### 2.2 External Integrations
1.  **Angel One SmartAPI:** Used for fetching live Last Traded Price (LTP) and historical candlestick chart data. Requires API Key, Client Code, Password, and TOTP secret.
2.  **Finnhub API:** Used for stock search autocomplete and fetching recent company news. Requires a Finnhub API key.

### 2.3 Detailed Method Breakdown

#### A. AI Sentiment Pipeline (`app/services/sentiment.py`)
*   **Method:** Utilizes the HuggingFace `transformers` library, specifically a lightweight financial sentiment model (e.g., `ProsusAI/finbert` or a generic pipeline).
*   **Execution:** A singleton pipeline is loaded on startup. It takes a list of news headlines and returns a sentiment label (`positive`, `negative`, `neutral`) for each.

#### B. Price Endpoint (`GET /api/v1/price`)
*   **Input:** `exchange` (e.g., NSE), `tradingsymbol` (e.g., HDFCBANK-EQ), `symboltoken`.
*   **Method:** Calls Angel One's `getLTPData`. 
*   **Output:** Returns the real-time price (`ltp`).

#### C. Chart Endpoint (`GET /api/v1/chart`)
*   **Input:** `exchange`, `symboltoken`, `interval` (ONE_DAY, ONE_HOUR, FIFTEEN_MINUTE), `fromdate`, `todate`.
*   **Method:** Calls Angel One's `getCandleData`. The backend formats the timestamps and maps intervals directly to Angel One's expected enums.
*   **Output:** An array of historical OHLCV (Open, High, Low, Close, Volume) data.

#### D. News & Sentiment Endpoint (`GET /api/v1/news`)
*   **Input:** `symbol` (e.g., RELIANCE).
*   **Method:** 
    1. Makes an async HTTP request to Finnhub's `/company-news` endpoint.
    2. Extracts the top `N` headlines.
    3. Passes the headlines to the AI Sentiment Pipeline.
    4. Merges the sentiment scores back into the news payload.
*   **Output:** Array of news articles, each augmented with a `sentiment` field.

#### E. Search Endpoint (`GET /api/v1/search`)
*   **Input:** `query` string.
*   **Method:** Proxies the query to Finnhub's `/search` endpoint, filtering out non-equity results.
*   **Output:** Array of matching symbols and company descriptions.

---

## 3. Frontend (React) Architecture & Implementation

The frontend is a highly responsive, Single Page Application (SPA) utilizing a clean, light-themed "Groww-style" aesthetic. 

### 3.1 Dependencies & Setup
*   **Build Tool:** Vite (`npm create vite@latest`)
*   **Styling:** Tailwind CSS (configured via `tailwind.config.js` and `index.css`).
*   **Libraries:** 
    *   `axios`: For REST API fetching.
    *   `recharts`: For rendering the dynamic SVG charts.
    *   `lucide-react`: For clean, scalable vector icons.

### 3.2 Detailed UI & Logic Breakdown

#### A. State Management (`App.jsx`)
*   **Global State:** Uses `useState` to manage `activeTicker`, `symbolToken`, and `exchange`.
*   **Portfolio State:** Persisted using `localStorage`. Initialized via a lazy loader: `useState(() => JSON.parse(localStorage.getItem('user_portfolio')) || [])`.
*   **Data Fetching:** A unified `fetchData()` async function fires inside a `useEffect` whenever the `activeTicker` or `chartInterval` changes. It fetches Price, Chart, and News concurrently.

#### B. Groww-Style Dynamic Chart (Recharts)
*   **Component:** `AreaChart` with `ResponsiveContainer`.
*   **Dynamic Trend Logic:** 
    *   The app calculates the difference between the most recent price and the first price in the selected timeframe.
    *   `isPositive = (currentPrice >= startingPrice)`.
    *   **Colors:** If positive, the chart stroke and gradient fill use Emerald Green (`#00b386`). If negative, they use Red (`#eb5b3c`).
*   **Minimalism:** `CartesianGrid`, `XAxis`, and `YAxis` are explicitly hidden (`hide={true}`) to create a pure, uninterrupted curve resembling premium fintech apps.
*   **Header:** The live price and absolute/percentage change are displayed in massive typography directly *above* the chart, automatically coloring green or red based on the trend.

#### C. Interactive Search Autocomplete
*   **Debounce Logic:** To prevent API spam, the search input uses a `useEffect` tied to the `query` state. It utilizes a `setTimeout` of 300ms. If the user stops typing for 300ms, it triggers the `/api/v1/search` endpoint.
*   **Event Handling:** The dropdown results use `onMouseDown` instead of `onClick`. This is a critical React pattern ensuring the selection registers *before* the input's `onBlur` event hides the dropdown.

#### D. Live Market Status Indicator
*   **Method:** A `checkMarketOpen` function calculates the current time in Indian Standard Time (IST). It checks if the day is Monday-Friday and if the time falls between 09:15 and 15:30.
*   **UI:** A pulsing indicator in the navbar (Green = Live, Gray = Closed) that updates every 60 seconds via `setInterval`.

---

## 4. LLM / SWE Replication Guide

If you are an AI or Engineer tasked with rebuilding this, follow these modular steps.

### Path A: Building the Backend Only
1.  **Initialize Project:** Create a `main.py` and `requirements.txt`. Install FastAPI, Uvicorn, and HuggingFace Transformers.
2.  **API Keys:** Set up a `.env` file requiring Finnhub and Angel One keys.
3.  **Router Structure:** Create a `routers/` directory. Implement `price.py`, `chart.py`, `news.py`, and `search.py` following the logic in Section 2.
4.  **Sentiment Service:** Create a `services/sentiment.py` file. Instantiate `pipeline("sentiment-analysis", model="ProsusAI/finbert")`. Ensure the news router passes headlines to this pipeline before returning data.
5.  **CORS:** Ensure `CORSMiddleware` is added to `main.py` allowing `http://localhost:5173`.

### Path B: Building the Frontend Only
1.  **Initialize Project:** Run `npx create-vite frontend --template react`, install `tailwindcss`, `recharts`, `axios`, `lucide-react`.
2.  **Theming:** Configure Tailwind for a Light Mode flat UI (no dark slate colors). Use `bg-gray-50` for the body and `bg-white` for cards.
3.  **App Structure:** Build a 2-column grid layout. Left column: Sidebar (Watchlist/Portfolio). Right column: Chart Header, AreaChart, and News Grid.
4.  **Chart Implementation:** Use Recharts `AreaChart`. Create a `<defs>` block for a linear gradient. Dynamically calculate if the stock is up or down based on the `[0]` and `[length-1]` array elements, and apply Green (`#00b386`) or Red (`#eb5b3c`) accordingly.
5.  **Debounced Search:** Implement an `<input>` with a 300ms debounce `useEffect`. Render an absolute positioned dropdown. *Crucial:* Use `onMouseDown` on the dropdown items to prevent blur conflicts.
6.  **Local Storage:** Tie the "Add to Portfolio" button to an array state that synchronizes with `localStorage` on every change.
