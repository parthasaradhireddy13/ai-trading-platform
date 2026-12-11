import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import {
  Briefcase,
  TrendingUp,
  TrendingDown,
  Loader2,
  XCircle,
  AlertTriangle,
  Clock,
  CheckCircle2,
  History,
  RefreshCw,
} from 'lucide-react';

interface Position {
  id: string;
  symbol: string;
  source: string;
  direction: string;
  entry_price: number;
  current_price: number;
  position_size: number;
  unrealized_pnl: number;
  pnl_percent: number;
  stop_loss: number;
  take_profit: number;
  ai_action: string;
  urgency: string;
  ai_reason: string;
}

interface OrderHistoryItem {
  id: string;
  symbol: string;
  qty: number;
  side: string;
  type: string;
  status: string;
  filled_price: number;
  submitted_at: string;
}

export function PositionsDashboard() {
  const [positions, setPositions] = useState<Position[]>([]);
  const [history, setHistory] = useState<OrderHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [closingSymbol, setClosingSymbol] = useState<string | null>(null);

  const fetchPortfolio = async () => {
    try {
      const res = await api.get('/portfolio/overview');
      setPositions(res.data.positions || []);
      setHistory(res.data.history || []);
    } catch (err) {
      console.error('Failed to fetch Angel One portfolio:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPortfolio();
    const interval = setInterval(fetchPortfolio, 15000);
    return () => clearInterval(interval);
  }, []);

  const handleManualClose = async (symbol: string) => {
    if (!window.confirm(`Place immediate MARKET exit order on Angel One for ${symbol}?`)) return;

    setClosingSymbol(symbol);
    try {
      const res = await api.post(`/portfolio/positions/${symbol}/close`);
      await fetchPortfolio();
      alert(res.data.message || `Successfully exited ${symbol}.`);
    } catch (err: any) {
      alert(`Exit failed: ${err.response?.data?.detail || err.message}`);
    } finally {
      setClosingSymbol(null);
    }
  };

  const totalPnL = positions.reduce((acc, pos) => acc + pos.unrealized_pnl, 0);

  if (loading) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center h-[600px] text-gray-500">
        <Loader2 className="animate-spin text-blue-500 mb-4" size={32} />
        <p className="font-mono">Syncing Angel One Holdings, Positions &amp; AI Guard...</p>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-8">
      <div className="flex flex-wrap justify-between items-end border-b border-gray-700 pb-4 gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <Briefcase className="text-blue-500" /> Angel One Live Portfolio &amp; AI Guard
          </h2>
          <p className="text-gray-400 mt-1">
            Monitors your real holdings &amp; positions for automatic Wait (Rising) vs. Sell Immediately alerts
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => {
              setLoading(true);
              fetchPortfolio();
            }}
            className="p-3 rounded-lg bg-gray-800 border border-gray-700 text-gray-300 hover:text-white hover:border-blue-500 transition-colors"
            title="Sync Now"
          >
            <RefreshCw size={18} />
          </button>
          <div
            className={`p-4 rounded-lg border ${
              totalPnL >= 0 ? 'bg-green-900/20 border-green-500/30' : 'bg-red-900/20 border-red-500/30'
            }`}
          >
            <span className="text-xs text-gray-400 block mb-1">Total Open P&amp;L</span>
            <span
              className={`text-2xl font-bold font-mono ${
                totalPnL >= 0 ? 'text-green-400' : 'text-red-400'
              }`}
            >
              {totalPnL >= 0 ? '+' : ''}₹{totalPnL.toFixed(2)}
            </span>
          </div>
        </div>
      </div>

      {positions.length === 0 ? (
        <div className="bg-gray-800 border border-gray-700 rounded-lg p-10 flex flex-col items-center text-center">
          <div className="bg-gray-900 p-4 rounded-full mb-4">
            <Briefcase size={32} className="text-gray-600" />
          </div>
          <h3 className="text-white font-bold text-lg mb-2">No Active Holdings or Positions</h3>
          <p className="text-gray-400 max-w-md">
            Your Angel One account currently has zero open holdings or intraday positions. Check the Top 100 Scanner for live Buy signals.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {positions.map((pos) => {
            const isProfit = pos.unrealized_pnl >= 0;
            const isSellNow = pos.ai_action === 'SELL IMMEDIATELY';
            const isRising = pos.ai_action.includes('RISING');

            return (
              <div
                key={pos.id}
                className={`bg-gray-800 border rounded-lg overflow-hidden shadow-lg flex flex-col ${
                  isSellNow
                    ? 'border-red-500 shadow-red-900/20'
                    : isRising
                    ? 'border-green-500/60'
                    : 'border-gray-700'
                }`}
              >
                {/* AI GUARD STATUS BANNER */}
                <div
                  className={`px-4 py-2 text-xs font-bold tracking-wider uppercase flex items-center justify-between ${
                    isSellNow
                      ? 'bg-red-600 text-white animate-pulse'
                      : isRising
                      ? 'bg-green-600/20 text-green-300 border-b border-green-500/30'
                      : 'bg-yellow-500/10 text-yellow-300 border-b border-yellow-500/20'
                  }`}
                >
                  <span className="flex items-center gap-1.5">
                    {isSellNow ? (
                      <AlertTriangle size={14} />
                    ) : isRising ? (
                      <CheckCircle2 size={14} />
                    ) : (
                      <Clock size={14} />
                    )}
                    {pos.ai_action}
                  </span>
                  <span className="text-[10px] opacity-80">{pos.source}</span>
                </div>

                <div className="p-4 border-b border-gray-700 bg-gray-900/50 flex justify-between items-center">
                  <div className="flex items-center gap-2">
                    <span
                      className={`px-2 py-1 rounded text-[10px] font-bold uppercase ${
                        pos.direction === 'BUY'
                          ? 'bg-green-500/20 text-green-400'
                          : 'bg-red-500/20 text-red-400'
                      }`}
                    >
                      {pos.direction}
                    </span>
                    <span className="text-lg font-bold text-white tracking-wider">{pos.symbol}</span>
                  </div>
                  <span className="text-xs text-gray-400 bg-gray-800 px-2 py-1 rounded border border-gray-700">
                    {pos.position_size} Qty
                  </span>
                </div>

                <div className="p-4 space-y-3 flex-1">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <span className="text-[11px] text-gray-500 block">Avg. Buy Price</span>
                      <span className="text-sm text-gray-300 font-mono">₹{pos.entry_price.toFixed(2)}</span>
                    </div>
                    <div>
                      <span className="text-[11px] text-gray-500 block">Live Price</span>
                      <span className="text-sm text-white font-bold font-mono">₹{pos.current_price.toFixed(2)}</span>
                    </div>
                    <div>
                      <span className="text-[11px] text-gray-500 block">AI Stop-Loss</span>
                      <span className="text-xs text-red-400 font-mono">₹{pos.stop_loss.toFixed(2)}</span>
                    </div>
                    <div>
                      <span className="text-[11px] text-gray-500 block">AI Target</span>
                      <span className="text-xs text-green-400 font-mono">₹{pos.take_profit.toFixed(2)}</span>
                    </div>
                  </div>

                  <div className="pt-2 border-t border-gray-700/50">
                    <span className="text-[11px] text-gray-500 block mb-1">Unrealized P&amp;L</span>
                    <div
                      className={`flex items-center gap-2 text-xl font-bold font-mono ${
                        isProfit ? 'text-green-400' : 'text-red-400'
                      }`}
                    >
                      {isProfit ? <TrendingUp size={20} /> : <TrendingDown size={20} />}
                      {isProfit ? '+' : ''}₹{pos.unrealized_pnl.toFixed(2)} ({pos.pnl_percent >= 0 ? '+' : ''}
                      {pos.pnl_percent.toFixed(2)}%)
                    </div>
                  </div>

                  <p className="text-xs text-gray-300 bg-gray-900/70 p-2.5 rounded border border-gray-700/60">
                    {pos.ai_reason}
                  </p>
                </div>

                <div className="p-4 bg-gray-900/80 border-t border-gray-700">
                  <button
                    onClick={() => handleManualClose(pos.symbol)}
                    disabled={closingSymbol === pos.symbol}
                    className={`w-full flex items-center justify-center gap-2 py-2.5 rounded transition-all font-bold tracking-wider text-xs uppercase disabled:opacity-50 ${
                      isSellNow
                        ? 'bg-red-600 hover:bg-red-700 text-white'
                        : 'bg-red-900/40 hover:bg-red-600 border border-red-500/40 text-red-100'
                    }`}
                  >
                    {closingSymbol === pos.symbol ? (
                      <>
                        <Loader2 className="animate-spin" size={16} /> Executing Exit...
                      </>
                    ) : (
                      <>
                        <XCircle size={16} /> {isSellNow ? 'Sell Immediately' : 'Exit Position'}
                      </>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* PAST BUY / SELL TRADE HISTORY FROM ANGEL ONE */}
      <div className="bg-gray-800 border border-gray-700 rounded-lg p-5">
        <h3 className="text-lg font-bold text-white flex items-center gap-2 mb-4">
          <History className="text-blue-400" size={20} /> Recent Angel One Order &amp; Trade History
        </h3>
        {history.length === 0 ? (
          <p className="text-sm text-gray-400">No orders recorded today in Angel One order book.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="text-gray-400 border-b border-gray-700 uppercase">
                <tr>
                  <th className="py-2 px-3">Symbol</th>
                  <th className="py-2 px-3">Side</th>
                  <th className="py-2 px-3">Qty</th>
                  <th className="py-2 px-3">Price</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 px-3">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-700/60 text-gray-200">
                {history.map((item, idx) => (
                  <tr key={item.id || idx}>
                    <td className="py-2.5 px-3 font-bold text-white">{item.symbol}</td>
                    <td
                      className={`py-2.5 px-3 font-bold ${
                        item.side === 'BUY' ? 'text-green-400' : 'text-red-400'
                      }`}
                    >
                      {item.side}
                    </td>
                    <td className="py-2.5 px-3">{item.qty}</td>
                    <td className="py-2.5 px-3">₹{item.filled_price.toFixed(2)}</td>
                    <td className="py-2.5 px-3">{item.status}</td>
                    <td className="py-2.5 px-3 text-gray-400">{item.submitted_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}