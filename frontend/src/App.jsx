import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { Search, TrendingUp, TrendingDown, Minus, Activity, Plus, Trash2, Clock, Check } from 'lucide-react';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

const FAMOUS_STOCKS = [
  { symbol: 'SBIN-EQ', token: '3045', name: 'State Bank of India' },
  { symbol: 'RELIANCE-EQ', token: '2885', name: 'Reliance Industries' },
  { symbol: 'TCS-EQ', token: '11536', name: 'Tata Consultancy Services' },
  { symbol: 'INFY-EQ', token: '1594', name: 'Infosys' },
  { symbol: 'HDFCBANK-EQ', token: '1333', name: 'HDFC Bank' }
];

function App() {
  // Global State
  const [query, setQuery] = useState('');
  const [activeTicker, setActiveTicker] = useState(FAMOUS_STOCKS[0].symbol); 
  const [exchange, setExchange] = useState('NSE');
  const [symbolToken, setSymbolToken] = useState(FAMOUS_STOCKS[0].token);
  
  // Feature State
  const [chartInterval, setChartInterval] = useState('ONE_DAY'); // 'FIFTEEN_MINUTE', 'ONE_HOUR', 'ONE_DAY'
  const [portfolio, setPortfolio] = useState(() => {
    const saved = localStorage.getItem('user_portfolio');
    return saved ? JSON.parse(saved) : [];
  });
  const [activeTab, setActiveTab] = useState('famous'); // 'famous' or 'portfolio'
  const [searchResults, setSearchResults] = useState([]);
  const [isSearching, setIsSearching] = useState(false);
  const [showDropdown, setShowDropdown] = useState(false);

  // Market Status Logic
  const checkMarketOpen = () => {
    const now = new Date();
    const istTime = now.toLocaleString("en-US", {timeZone: "Asia/Kolkata"});
    const istDate = new Date(istTime);
    
    const day = istDate.getDay();
    const hours = istDate.getHours();
    const minutes = istDate.getMinutes();
    
    if (day === 0 || day === 6) return false; 
    
    const timeInMinutes = hours * 60 + minutes;
    const marketOpenMinutes = 9 * 60 + 15; 
    const marketCloseMinutes = 15 * 60 + 30; 
    
    return timeInMinutes >= marketOpenMinutes && timeInMinutes <= marketCloseMinutes;
  };
  
  const [marketStatus, setMarketStatus] = useState(checkMarketOpen());

  useEffect(() => {
    const interval = setInterval(() => {
      setMarketStatus(checkMarketOpen());
    }, 60000);
    return () => clearInterval(interval);
  }, []);

  // Search Debounce Logic
  useEffect(() => {
    const delayDebounceFn = setTimeout(async () => {
      if (query.trim().length > 1) {
        setIsSearching(true);
        try {
          const res = await axios.get(`${API_BASE_URL}/search`, { params: { query: query } });
          setSearchResults(res.data.results || []);
          setShowDropdown(true);
        } catch (err) {
          console.error("Search error", err);
          setSearchResults([]);
        } finally {
          setIsSearching(false);
        }
      } else {
        setSearchResults([]);
        setShowDropdown(false);
      }
    }, 300);

    return () => clearTimeout(delayDebounceFn);
  }, [query]);

  // Data State
  const [price, setPrice] = useState(null);
  const [chartData, setChartData] = useState([]);
  const [news, setNews] = useState([]);
  const [recommendation, setRecommendation] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSelectStock = (symbol, token) => {
    setActiveTicker(symbol);
    setSymbolToken(token);
    setQuery('');
    setShowDropdown(false);
  };

  // Portfolio actions
  const addToPortfolio = () => {
    if (!portfolio.some(s => s.symbol === activeTicker)) {
      const newPortfolio = [...portfolio, { symbol: activeTicker, token: symbolToken }];
      setPortfolio(newPortfolio);
      localStorage.setItem('user_portfolio', JSON.stringify(newPortfolio));
    }
  };

  const removeFromPortfolio = (symbolToRemove, e) => {
    e.stopPropagation(); 
    const newPortfolio = portfolio.filter(s => s.symbol !== symbolToRemove);
    setPortfolio(newPortfolio);
    localStorage.setItem('user_portfolio', JSON.stringify(newPortfolio));
  };

  const isStockInPortfolio = portfolio.some(s => s.symbol === activeTicker);

  // Fetch Data
  const fetchData = async () => {
    setLoading(true);
    
    try {
      const priceRes = await axios.get(`${API_BASE_URL}/price`, {
        params: { exchange: exchange, tradingsymbol: activeTicker, symboltoken: symbolToken }
      });
      setPrice(priceRes.data.ltp);
    } catch (error) {
      console.error("Error fetching price:", error);
    }

    const todayDate = new Date();
    const pastDate = new Date();
    
    if (chartInterval === 'ONE_DAY') {
      pastDate.setDate(todayDate.getDate() - 30);
    } else if (chartInterval === 'ONE_HOUR') {
      pastDate.setDate(todayDate.getDate() - 7);
    } else if (chartInterval === 'FIFTEEN_MINUTE') {
      pastDate.setDate(todayDate.getDate() - 2);
    }

    const formatDate = (date) => {
      const yyyy = date.getFullYear();
      const mm = String(date.getMonth() + 1).padStart(2, '0');
      const dd = String(date.getDate()).padStart(2, '0');
      const hh = String(date.getHours()).padStart(2, '0');
      const min = String(date.getMinutes()).padStart(2, '0');
      return `${yyyy}-${mm}-${dd} ${hh}:${min}`;
    };

    const fromdate = formatDate(pastDate);
    const todate = formatDate(todayDate);
    
    try {
      const chartRes = await axios.get(`${API_BASE_URL}/chart`, {
        params: { exchange, symboltoken: symbolToken, interval: chartInterval, fromdate, todate }
      });
      if (chartRes.data && chartRes.data.data) {
          const formattedData = chartRes.data.data.map(item => ({
              date: chartInterval === 'ONE_DAY' ? item[0].split('T')[0] : item[0].split('T')[1].substring(0, 5),
              fullDate: item[0],
              open: item[1],
              high: item[2],
              low: item[3],
              close: item[4],
              volume: item[5]
          }));
          setChartData(formattedData);
      }
    } catch (error) {
      console.error("Error fetching chart data:", error);
    }

    try {
      const newsRes = await axios.get(`${API_BASE_URL}/news`, {
        params: { symbol: activeTicker, limit: 25 }
      });
      setNews(newsRes.data.articles || []);
    } catch (error) {
      console.error("Error fetching news:", error);
    }

    try {
      const recommendationRes = await axios.get(`${API_BASE_URL}/recommendation`, {
        params: { ticker: activeTicker }
      });
      setRecommendation(recommendationRes.data || null);
    } catch (error) {
      console.error('Recommendation error', error);
      setRecommendation(null);
    }

    setLoading(false);
  };

  useEffect(() => {
    fetchData();
    // eslint-disable-next-line
  }, [activeTicker, symbolToken, chartInterval]);

  // Derived Trend Colors (Groww style)
  const getTrendData = () => {
    if (!chartData || chartData.length === 0 || !price) return { color: '#00b386', isPositive: true, diff: 0, pct: 0 };
    const firstPrice = chartData[0].close;
    const diff = price - firstPrice;
    const pct = (diff / firstPrice) * 100;
    const isPositive = diff >= 0;
    return {
      color: isPositive ? '#00b386' : '#eb5b3c',
      isPositive,
      diff,
      pct
    };
  };

  const trend = getTrendData();

  return (
    <div className="min-h-screen bg-[#0b0f19] text-slate-100 font-sans selection:bg-[#00d09c]/20 transition-colors duration-300">
      
      {/* Full-Screen Loading Overlay with MoneyFlix Logo */}
      {loading && (
        <div className="fixed inset-0 bg-[#0b0f19]/90 backdrop-blur-md z-[100] flex flex-col items-center justify-center transition-all duration-300">
          <div className="relative flex flex-col items-center gap-6">
            {/* Outer spinning ring */}
            <div className="w-28 h-28 rounded-full border-4 border-[#00d09c]/10 border-t-[#00d09c] animate-spin"></div>
            
            {/* Inner pulsing logo icon */}
            <div className="absolute top-8 w-12 h-12 flex items-center justify-center">
              <Activity className="w-8 h-8 text-[#00d09c] animate-pulse" />
            </div>
            
            {/* Pulsing loading text */}
            <div className="flex flex-col items-center text-center">
              <h2 className="text-3xl font-extrabold tracking-tight text-white flex items-center gap-1.5">
                Money<span className="text-[#00d09c]">Flix</span>
              </h2>
              <p className="text-xs font-semibold text-slate-400 mt-2 tracking-widest uppercase animate-pulse">
                Fetching Real-time Market Signals...
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Navbar - Groww Dark Mode */}
      <nav className="bg-[#0b0f19]/75 backdrop-blur-md border-b border-slate-800/80 px-6 py-4 flex flex-col md:flex-row justify-between items-center gap-4 sticky top-0 z-50 shadow-lg">
        <div className="flex items-center gap-3">
          <Activity className="w-8 h-8 text-[#00d09c] transition-transform duration-300 hover:rotate-12" />
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Money<span className="text-[#00d09c]">Flix</span>
          </h1>
          <div className="hidden md:flex items-center gap-2 ml-4 px-3 py-1 rounded-full bg-slate-900/50 border border-slate-800">
            <div className={`w-2 h-2 rounded-full ${marketStatus ? 'bg-[#00d09c] animate-pulse' : 'bg-slate-500'}`}></div>
            <span className="text-xs font-semibold text-slate-400">{marketStatus ? 'Market Live' : 'Market Closed'}</span>
          </div>
        </div>
        
        <div className="flex w-full md:w-[400px] relative group">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onFocus={() => query.trim().length > 1 && setShowDropdown(true)}
            onBlur={() => setTimeout(() => setShowDropdown(false), 200)}
            placeholder="Search stocks (e.g. RELIANCE)"
            className="w-full px-4 py-2.5 bg-slate-900/60 border border-slate-800 rounded-xl focus:outline-none focus:bg-slate-950 focus:border-[#00d09c] focus:ring-4 focus:ring-[#00d09c]/10 transition-all text-sm font-medium placeholder-slate-500 text-white"
          />
          <Search className="w-4 h-4 absolute right-4 top-3.5 text-slate-500 pointer-events-none" />
          
          {/* Autocomplete Dropdown */}
          {showDropdown && (
            <div className="absolute top-full left-0 mt-2 w-full bg-[#0d1324] border border-slate-800 rounded-xl shadow-2xl z-50 max-h-64 overflow-y-auto custom-scrollbar">
              {isSearching ? (
                 <div className="p-4 text-sm text-slate-400 text-center flex items-center justify-center gap-2 font-medium">
                   <Activity className="w-4 h-4 animate-spin text-[#00d09c]" /> Searching...
                 </div>
              ) : searchResults.length > 0 ? (
                 searchResults.map(result => (
                   <div 
                     key={result.symbol}
                     onMouseDown={() => {
                       const found = FAMOUS_STOCKS.find(s => s.symbol.includes(result.symbol));
                       handleSelectStock(result.symbol, found ? found.token : '3045'); 
                     }}
                     className="p-3 hover:bg-slate-800/60 cursor-pointer border-b border-slate-800/50 transition-colors last:border-b-0 flex flex-col gap-1"
                   >
                     <div className="font-bold text-sm text-white">{result.symbol}</div>
                     <div className="text-xs text-slate-400 truncate">{result.description}</div>
                   </div>
                 ))
              ) : (
                 <div className="p-4 text-sm text-slate-400 text-center font-medium">No results found</div>
              )}
            </div>
          )}
        </div>
      </nav>

      <div className="max-w-7xl mx-auto p-4 lg:p-8 grid grid-cols-1 lg:grid-cols-4 gap-8">
        
        {/* LEFT SIDEBAR: Watchlist & Portfolio */}
        <div className="lg:col-span-1 flex flex-col bg-[#0d1324] border border-slate-800 rounded-2xl overflow-hidden shadow-md h-[calc(100vh-140px)] sticky top-[100px] transition-all duration-300">
          <div className="flex p-2 gap-2 border-b border-slate-800/80 bg-slate-950/40">
            <button 
              onClick={() => setActiveTab('famous')}
              className={`flex-1 py-2 text-sm font-bold rounded-lg transition-all ${activeTab === 'famous' ? 'bg-slate-900 border border-slate-800 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/30'}`}
            >
              Watchlist
            </button>
            <button 
              onClick={() => setActiveTab('portfolio')}
              className={`flex-1 py-2 text-sm font-bold rounded-lg transition-all ${activeTab === 'portfolio' ? 'bg-slate-900 border border-slate-800 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/30'}`}
            >
              Portfolio
            </button>
          </div>
          
          <div className="overflow-y-auto p-2 flex-1 custom-scrollbar space-y-1 bg-slate-950/10">
            {activeTab === 'famous' ? (
              FAMOUS_STOCKS.map(stock => (
                <div 
                  key={stock.symbol}
                  onClick={() => handleSelectStock(stock.symbol, stock.token)}
                  className={`p-3 rounded-xl cursor-pointer transition-all border active:scale-[0.98] ${activeTicker === stock.symbol ? 'bg-[#00d09c]/5 border-[#00d09c]/30 text-white shadow-[0_0_15px_rgba(0,208,156,0.03)]' : 'bg-transparent border-transparent hover:bg-slate-800/20 text-slate-300 hover:text-white'}`}
                >
                  <p className="font-bold text-sm">{stock.symbol}</p>
                  <p className="text-xs text-slate-400 mt-0.5">{stock.name}</p>
                </div>
              ))
            ) : (
              portfolio.length > 0 ? portfolio.map(stock => (
                <div 
                  key={stock.symbol}
                  onClick={() => handleSelectStock(stock.symbol, stock.token)}
                  className={`group flex justify-between items-center p-3 rounded-xl cursor-pointer transition-all border active:scale-[0.98] ${activeTicker === stock.symbol ? 'bg-[#00d09c]/5 border-[#00d09c]/30 text-white shadow-[0_0_15px_rgba(0,208,156,0.03)]' : 'bg-transparent border-transparent hover:bg-slate-800/20 text-slate-300 hover:text-white'}`}
                >
                  <p className="font-bold text-sm">{stock.symbol}</p>
                  <button 
                    onClick={(e) => removeFromPortfolio(stock.symbol, e)}
                    className="text-slate-500 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all p-1"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              )) : (
                <div className="text-center text-slate-500 py-10 text-sm font-medium">
                  Your portfolio is empty. <br/> Search for a stock to add it.
                </div>
              )
            )}
          </div>
        </div>

        {/* MAIN CONTENT AREA */}
        <div className="lg:col-span-3 flex flex-col gap-8">
          
          {/* Main Chart Card (Groww Style) */}
          <div className="bg-[#0d1324] border border-slate-800 p-8 rounded-2xl shadow-md flex flex-col min-h-[500px] transition-all duration-300">
            
            {/* Header: Title and Massive Price */}
            <div className="flex flex-col md:flex-row justify-between items-start mb-10 gap-4">
               <div>
                  <h2 className="text-3xl font-extrabold tracking-tight text-white break-words mb-2">{activeTicker}</h2>
                  <div className="flex items-baseline gap-3">
                     <p className="text-5xl font-bold tracking-tight text-white">
                        {price ? `₹${price.toLocaleString('en-IN', {minimumFractionDigits: 2})}` : '---'}
                     </p>
                     {price && chartData.length > 0 && (
                        <span className="text-lg font-bold" style={{ color: trend.color }}>
                          {trend.isPositive ? '+' : ''}{trend.diff.toLocaleString('en-IN', {minimumFractionDigits: 2})} ({trend.isPositive ? '+' : ''}{trend.pct.toFixed(2)}%)
                        </span>
                     )}
                  </div>
               </div>
               
               <div className="flex flex-col items-end gap-3">
                  <div className="flex bg-slate-950/50 p-1 rounded-xl border border-slate-800/80">
                    {['FIFTEEN_MINUTE', 'ONE_HOUR', 'ONE_DAY'].map(interval => (
                      <button 
                        key={interval}
                        onClick={() => setChartInterval(interval)}
                        className={`px-4 py-2 text-xs font-bold rounded-lg transition-all ${chartInterval === interval ? 'bg-[#00d09c]/10 border border-[#00d09c]/25 text-[#00d09c] shadow-sm' : 'text-slate-400 hover:text-white hover:bg-slate-900/30'}`}
                      >
                        {interval === 'FIFTEEN_MINUTE' ? '15M' : interval === 'ONE_HOUR' ? '1H' : '1D'}
                      </button>
                    ))}
                  </div>
                  
                  {!isStockInPortfolio ? (
                    <button onClick={addToPortfolio} className="px-5 py-2.5 bg-[#00d09c] hover:bg-[#00e0a8] text-slate-950 font-bold rounded-xl transition-all shadow-lg shadow-[#00d09c]/15 flex items-center gap-2 text-sm active:scale-95">
                      <Plus className="w-4 h-4 stroke-[3]" /> Add to Portfolio
                    </button>
                  ) : (
                    <div className="px-5 py-2.5 bg-slate-900/80 text-slate-400 font-bold rounded-xl flex items-center gap-2 text-sm border border-slate-800/80">
                      <Check className="w-4 h-4 text-[#00d09c]" /> In Portfolio
                    </div>
                  )}
               </div>
            </div>

            {/* Area Chart Component */}
            <div className="flex-1 w-full h-[350px]">
              {chartData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData} margin={{ top: 10, right: 0, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="colorTrend" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor={trend.color} stopOpacity={0.25}/>
                        <stop offset="95%" stopColor={trend.color} stopOpacity={0}/>
                      </linearGradient>
                    </defs>
                    <XAxis 
                      dataKey="date" 
                      hide={true} // Hide completely for Groww look
                    />
                    <YAxis 
                      domain={['auto', 'auto']} 
                      hide={true} // Hide Y axis for pure curve look
                    />
                    <Tooltip 
                      contentStyle={{ backgroundColor: '#0d1324', borderColor: '#1e293b', borderRadius: '12px', color: '#fff', padding: '12px 16px', boxShadow: '0 10px 25px -5px rgb(0 0 0 / 0.3)' }}
                      itemStyle={{ color: trend.color, fontWeight: 'bold', fontSize: '16px' }}
                      labelStyle={{ color: '#94a3b8', marginBottom: '4px', fontSize: '12px', fontWeight: '600' }}
                      labelFormatter={(label, payload) => payload?.[0]?.payload?.fullDate || label}
                      formatter={(value) => [`₹${value.toLocaleString('en-IN', {minimumFractionDigits: 2})}`, 'Price']}
                    />
                    <Area 
                      type="monotone" 
                      dataKey="close" 
                      stroke={trend.color} 
                      strokeWidth={3} 
                      fillOpacity={1} 
                      fill="url(#colorTrend)" 
                      activeDot={{ r: 6, fill: trend.color, stroke: '#0d1324', strokeWidth: 3 }} 
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-slate-500 gap-3">
                  <Clock className="w-10 h-10 opacity-30 animate-pulse text-[#00d09c]" />
                  <p className="font-medium">No historical data available</p>
                </div>
              )}
            </div>
          </div>

          {/* Sentiment News Feed */}
          <div className="bg-[#0d1324] border border-slate-800 p-8 rounded-2xl shadow-md transition-all duration-300">
            <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between mb-6">
              <h3 className="font-extrabold text-lg text-white flex items-center gap-2">
                 AI Sentiment Feed
              </h3>
              {recommendation && (
                <div className={`rounded-xl border px-4 py-3 text-sm transition-all duration-300 ${
                  recommendation.metrics?.action === 'BUY'
                    ? 'border-emerald-950 bg-emerald-950/20 text-emerald-400'
                    : recommendation.metrics?.action === 'SELL'
                      ? 'border-rose-950 bg-rose-950/20 text-rose-400'
                      : 'border-amber-950 bg-amber-950/20 text-amber-400'
                }`}>
                  <div className="font-semibold text-slate-400">Simple action</div>
                  <div className={`mt-1 font-extrabold ${
                    recommendation.metrics?.action === 'BUY'
                      ? 'text-[#00d09c]'
                      : recommendation.metrics?.action === 'SELL'
                        ? 'text-rose-400'
                        : 'text-amber-400'
                  }`}>
                    {recommendation.metrics?.action || 'HOLD'}
                  </div>
                  <div className="text-slate-300 mt-1 max-w-xs text-xs">
                    {recommendation.metrics?.action_reason || 'No signal yet'}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-1 font-bold">
                    Confidence {Math.round((recommendation.metrics?.statistical_confidence || 0) * 100)}%
                  </div>
                </div>
              )}
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {news.length > 0 ? (
                news.map((item, idx) => (
                  <a 
                    href={item.url} 
                    target="_blank" 
                    rel="noreferrer"
                    key={idx} 
                    className="group block p-5 rounded-xl border border-slate-800 bg-[#0b0f19]/60 hover:border-[#00d09c]/40 hover:bg-slate-800/10 hover:-translate-y-0.5 hover:shadow-[0_8px_30px_rgba(0,208,156,0.04)] transition-all duration-300"
                  >
                    <div className="flex justify-between items-start mb-3">
                      <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">{item.source}</span>
                      <span className={`flex items-center text-[10px] font-bold px-2.5 py-1 rounded-md uppercase tracking-widest ${
                         item.sentiment === 'positive' ? 'bg-[#00d09c]/10 text-[#00d09c] border border-[#00d09c]/20' :
                         item.sentiment === 'negative' ? 'bg-rose-950/30 text-rose-400 border border-rose-900/30' :
                         'bg-slate-900/50 text-slate-400 border border-slate-800'
                      }`}>
                        {item.sentiment === 'positive' && <TrendingUp className="w-3 h-3 mr-1.5"/>}
                        {item.sentiment === 'negative' && <TrendingDown className="w-3 h-3 mr-1.5"/>}
                        {item.sentiment === 'neutral' && <Minus className="w-3 h-3 mr-1.5"/>}
                        {item.sentiment}
                      </span>
                    </div>
                    <p className="text-sm font-bold leading-relaxed text-slate-300 group-hover:text-[#00d09c] transition-colors line-clamp-3">
                      {item.headline}
                    </p>
                  </a>
                ))
              ) : (
                <div className="col-span-full text-slate-500 text-center py-12 text-sm bg-slate-950/40 rounded-xl border border-slate-800 border-dashed font-medium">
                  {loading ? (
                    <span className="animate-pulse flex items-center justify-center gap-2">
                      <Activity className="w-4 h-4 animate-spin text-[#00d09c]" /> Analyzing news streams...
                    </span>
                  ) : (
                    `No news found in database for ${activeTicker}.`
                  )}
                </div>
              )}
            </div>
          </div>
          
        </div>
      </div>
    </div>
  );
}

export default App;
