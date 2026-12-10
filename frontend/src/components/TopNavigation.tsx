import { useState, useEffect } from 'react';
import { api } from '../lib/api';
import { ToggleLeft, ToggleRight, DollarSign, RefreshCw } from 'lucide-react';

export function TopNavigation() {
  const [isPaperTrade, setIsPaperTrade] = useState(true);
  const [virtualEquity, setVirtualEquity] = useState(100000);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.get('/settings')
      .then((res) => {
        setIsPaperTrade(res.data.paper_trading);
        setVirtualEquity(res.data.virtual_equity);
      })
      .catch((err) => console.error("Failed to load settings:", err));
  }, []);

  const handleToggleMode = async () => {
    if (isPaperTrade) {
      const confirmed = window.confirm(
        "WARNING: You are switching to LIVE TRADING.\n\nOrders approved in this mode will be sent directly to the National Stock Exchange (NSE) using real capital. Continue?"
      );
      if (!confirmed) return;
    }

    setLoading(true);
    try {
      const nextState = !isPaperTrade;
      await api.post('/settings/toggle-mode', { paper_trading: nextState });
      setIsPaperTrade(nextState);
    } catch (err) {
      alert("Failed to toggle trading mode.");
    } finally {
      setLoading(false);
    }
  };

  const handleResetEquity = async () => {
    const input = prompt("Enter your desired virtual paper capital (₹):", "100000");
    if (!input) return;

    const amount = parseFloat(input);
    if (isNaN(amount) || amount <= 0) {
      alert("Please enter a valid positive number.");
      return;
    }

    try {
      await api.post('/settings/reset-equity', { amount });
      setVirtualEquity(amount);
      alert(`Virtual trading account reset to ₹${amount.toLocaleString()}`);
    } catch (err) {
      alert("Failed to reset virtual equity.");
    }
  };

  return (
    <header className="bg-gray-900 border-b border-gray-800 px-6 py-3.5 flex justify-between items-center select-none">
      <div className="flex items-center gap-3">
        <div className="w-2.5 h-2.5 rounded-full bg-blue-500 animate-pulse" />
        <h1 className="text-white font-bold tracking-wider text-base">
          AI TRADING PLATFORM
        </h1>
      </div>

      <div className="flex items-center gap-5">
        {/* Virtual Capital Display & Reset */}
        <div className="flex items-center gap-2 bg-gray-800/80 border border-gray-700 px-3.5 py-1.5 rounded-full">
          <DollarSign size={14} className="text-green-400" />
          <span className="text-xs text-gray-400 font-mono uppercase">
            {isPaperTrade ? "Paper Capital:" : "Equity Pool:"}
          </span>
          <span className="text-sm text-white font-bold font-mono">
            ₹{virtualEquity.toLocaleString()}
          </span>
          {isPaperTrade && (
            <button
              onClick={handleResetEquity}
              className="text-gray-400 hover:text-blue-400 ml-1 transition-colors"
              title="Reset Virtual Funds"
            >
              <RefreshCw size={13} />
            </button>
          )}
        </div>

        {/* Paper vs Live Toggle Switch */}
        <div className="flex items-center gap-2 bg-gray-950/60 border border-gray-800 px-3 py-1 rounded-full">
          <span className={`text-[11px] font-bold tracking-wider uppercase transition-colors ${
            isPaperTrade ? 'text-blue-400' : 'text-gray-500'
          }`}>
            Paper
          </span>

          <button
            onClick={handleToggleMode}
            disabled={loading}
            className="focus:outline-none transition-transform active:scale-95 disabled:opacity-50"
            title={isPaperTrade ? "Switch to Live Trading" : "Switch to Paper Trading"}
          >
            {isPaperTrade ? (
              <ToggleLeft size={28} className="text-blue-500" />
            ) : (
              <ToggleRight size={28} className="text-red-500 drop-shadow-[0_0_8px_rgba(239,68,68,0.5)]" />
            )}
          </button>

          <span className={`text-[11px] font-bold tracking-wider uppercase flex items-center gap-1 transition-colors ${
            !isPaperTrade ? 'text-red-400' : 'text-gray-500'
          }`}>
            {!isPaperTrade && <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-ping" />}
            Live NSE
          </span>
        </div>
      </div>
    </header>
  );
}