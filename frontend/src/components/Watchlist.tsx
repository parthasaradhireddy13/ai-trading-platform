import { useEffect, useState, useRef } from 'react';
import { TrendingUp, TrendingDown, Minus, Loader2, RefreshCw, Plus } from 'lucide-react';
import { api } from '../lib/api';

interface StockQuote {
  symbol: string;
  name?: string;
  price: number;
  change_percent: number;
  trend: 'up' | 'down' | 'neutral';
  formatted_change: string;
  hint: string;
}

interface WatchlistProps {
  onSelect: (symbol: string) => void;
}

export function Watchlist({ onSelect }: WatchlistProps) {
  const [stocks, setStocks] = useState<StockQuote[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [newSymbol, setNewSymbol] = useState<string>('');
  const [adding, setAdding] = useState<boolean>(false);
  
  const isFetching = useRef(false);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fetchWatchlist = async () => {
    if (isFetching.current) return;
    isFetching.current = true;
    
    if (stocks.length === 0) setLoading(true);
    
    try {
      const res = await api.get('/watchlist');
      setStocks(res.data);
    } catch (err) {
      console.error("Failed to fetch live quotes:", err);
    } finally {
      setLoading(false);
      isFetching.current = false;
      timeoutRef.current = setTimeout(fetchWatchlist, 15000);
    }
  };

  const handleAddStock = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSymbol.trim()) return;

    setAdding(true);
    try {
      await api.post('/watchlist/add', { symbol: newSymbol.trim() });
      setNewSymbol('');
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      await fetchWatchlist();
    } catch (err) {
      console.error("Failed to add stock to watchlist:", err);
    } finally {
      setAdding(false);
    }
  };

  useEffect(() => {
    fetchWatchlist();
    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
    };
  }, []);

  return (
    <div className="flex flex-col gap-3 h-full pb-20">
      <div className="flex justify-between items-center mb-1">
        <span className="text-xs text-gray-400 uppercase font-mono">Market Scanner</span>
        <button
          onClick={() => {
            if (timeoutRef.current) clearTimeout(timeoutRef.current);
            fetchWatchlist();
          }}
          disabled={loading}
          className="text-gray-400 hover:text-blue-400 p-1 rounded transition-colors disabled:opacity-50"
          title="Refresh prices"
        >
          <RefreshCw size={14} className={loading && stocks.length === 0 ? 'animate-spin' : ''} />
        </button>
      </div>

      <form onSubmit={handleAddStock} className="flex gap-2 mb-2">
        <input
          type="text"
          placeholder="Add Ticker (e.g. TITAN)"
          value={newSymbol}
          onChange={(e) => setNewSymbol(e.target.value)}
          className="bg-gray-900 text-xs px-3 py-2 rounded text-white border border-gray-700 w-full focus:outline-none focus:border-blue-500 placeholder-gray-500 font-mono uppercase"
        />
        <button
          type="submit"
          disabled={adding || !newSymbol.trim()}
          className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-3 py-2 rounded flex items-center justify-center transition-colors"
          title="Add Stock"
        >
          {adding ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
        </button>
      </form>

      {loading && stocks.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-10 text-gray-500 gap-2">
          <Loader2 className="animate-spin text-blue-500" size={24} />
          <span className="text-xs">Fetching live market data...</span>
        </div>
      ) : (
        stocks.map((stock) => (
          <button
            key={stock.symbol}
            onClick={() => onSelect(stock.symbol)}
            className="flex items-center justify-between p-3 rounded bg-gray-800 hover:bg-gray-700 transition-colors border border-gray-700 hover:border-blue-500 text-left group"
          >
            <div className="flex items-center gap-3">
              <div
                className={`w-2 h-2 rounded-full flex-shrink-0 ${
                  stock.trend === 'up'
                    ? 'bg-green-500 shadow-[0_0_8px_#22c55e]'
                    : stock.trend === 'down'
                    ? 'bg-red-500 shadow-[0_0_8px_#ef4444]'
                    : 'bg-gray-500'
                }`}
              />
              <div className="flex flex-col min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-white font-bold tracking-wider text-sm">{stock.symbol}</span>
                  <span className={`text-[9px] px-1.5 py-0.5 rounded font-bold tracking-wider uppercase border ${
                    stock.hint.includes('BUY') ? 'bg-green-500/10 text-green-400 border-green-500/30' : 
                    stock.hint.includes('SELL') ? 'bg-red-500/10 text-red-400 border-red-500/30' : 
                    'bg-gray-700/50 text-gray-400 border-gray-600'
                  }`}>
                    {stock.hint}
                  </span>
                </div>
                {stock.name && (
                  <span className="text-[11px] text-gray-400 truncate max-w-[120px]">{stock.name}</span>
                )}
                {stock.price > 0 && (
                  <span className="text-xs text-gray-300 font-mono mt-0.5">₹{stock.price.toFixed(2)}</span>
                )}
              </div>
            </div>

            <div
              className={`flex items-center gap-1 text-sm font-mono font-semibold ${
                stock.trend === 'up'
                  ? 'text-green-400'
                  : stock.trend === 'down'
                  ? 'text-red-400'
                  : 'text-gray-400'
              }`}
            >
              {stock.trend === 'up' ? (
                <TrendingUp size={14} />
              ) : stock.trend === 'down' ? (
                <TrendingDown size={14} />
              ) : (
                <Minus size={14} />
              )}
              {stock.formatted_change}
            </div>
          </button>
        ))
      )}
    </div>
  );
}