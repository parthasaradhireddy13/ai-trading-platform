import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import { Briefcase, TrendingUp, TrendingDown, Loader2, XCircle } from 'lucide-react';

interface Position {
  id: string;
  symbol: string;
  direction: string;
  entry_price: number;
  current_price: number;
  position_size: number;
  unrealized_pnl: number;
  stop_loss: number;
  take_profit: number;
}

export function PositionsDashboard() {
  const [positions, setPositions] = useState<Position[]>([]);
  const [loading, setLoading] = useState(true);
  const [closingId, setClosingId] = useState<string | null>(null);

  const fetchPositions = async () => {
    try {
      const res = await api.get('/positions');
      setPositions(res.data);
    } catch (err) {
      console.error("Failed to fetch positions:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPositions();
    const interval = setInterval(fetchPositions, 10000); // Live update every 10 seconds
    return () => clearInterval(interval);
  }, []);

  const handleManualClose = async (id: string, symbol: string) => {
    if (!window.confirm(`Are you sure you want to manually close the ${symbol} position right now?`)) return;
    
    setClosingId(id);
    try {
      await api.post(`/positions/${id}/close`);
      // Refresh the list immediately to remove the closed trade
      await fetchPositions();
      alert(`Successfully closed ${symbol}.`);
    } catch (err: any) {
      alert(`Failed to close position: ${err.response?.data?.detail || err.message}`);
    } finally {
      setClosingId(null);
    }
  };

  const totalPnL = positions.reduce((acc, pos) => acc + pos.unrealized_pnl, 0);

  if (loading) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center h-[600px] text-gray-500">
        <Loader2 className="animate-spin text-blue-500 mb-4" size={32} />
        <p className="font-mono">Syncing live portfolio data from Angel One...</p>
      </div>
    );
  }

  return (
    <div className="p-6">
      <div className="flex justify-between items-end mb-8 border-b border-gray-700 pb-4">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <Briefcase className="text-blue-500" /> Active Portfolio
          </h2>
          <p className="text-gray-400 mt-1">Manage live trades and monitor unrealized profit & loss</p>
        </div>
        <div className={`p-4 rounded-lg border ${totalPnL >= 0 ? 'bg-green-900/20 border-green-500/30' : 'bg-red-900/20 border-red-500/30'}`}>
          <span className="text-xs text-gray-400 block mb-1">Total Open P&L</span>
          <span className={`text-2xl font-bold font-mono ${totalPnL >= 0 ? 'text-green-400' : 'text-red-400'}`}>
            {totalPnL >= 0 ? '+' : ''}₹{totalPnL.toFixed(2)}
          </span>
        </div>
      </div>

      {positions.length === 0 ? (
        <div className="bg-gray-800 border border-gray-700 rounded-lg p-10 flex flex-col items-center text-center">
          <div className="bg-gray-900 p-4 rounded-full mb-4">
            <Briefcase size={32} className="text-gray-600" />
          </div>
          <h3 className="text-white font-bold text-lg mb-2">No Active Positions</h3>
          <p className="text-gray-400 max-w-md">
            You do not currently have any open trades. Go to the Research view, run the Multi-Agent Analysis, and approve a trade to see it here.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {positions.map(pos => {
            const isProfit = pos.unrealized_pnl >= 0;
            return (
              <div key={pos.id} className="bg-gray-800 border border-gray-700 rounded-lg overflow-hidden shadow-lg flex flex-col">
                <div className="p-4 border-b border-gray-700 bg-gray-900/50 flex justify-between items-center">
                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-1 rounded text-[10px] font-bold uppercase ${pos.direction === 'BUY' ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                      {pos.direction}
                    </span>
                    <span className="text-lg font-bold text-white tracking-wider">{pos.symbol}</span>
                  </div>
                  <span className="text-xs text-gray-400 bg-gray-800 px-2 py-1 rounded border border-gray-700">
                    {pos.position_size} Qty
                  </span>
                </div>
                
                <div className="p-4 grid grid-cols-2 gap-4 flex-1">
                  <div>
                    <span className="text-[11px] text-gray-500 block">Avg. Entry</span>
                    <span className="text-sm text-gray-300 font-mono">₹{pos.entry_price.toFixed(2)}</span>
                  </div>
                  <div>
                    <span className="text-[11px] text-gray-500 block">Current Price</span>
                    <span className="text-sm text-white font-bold font-mono">₹{pos.current_price.toFixed(2)}</span>
                  </div>
                  
                  <div className="col-span-2 pt-2 border-t border-gray-700/50">
                    <span className="text-[11px] text-gray-500 block mb-1">Unrealized P&L</span>
                    <div className={`flex items-center gap-2 text-xl font-bold font-mono ${isProfit ? 'text-green-400' : 'text-red-400'}`}>
                      {isProfit ? <TrendingUp size={20} /> : <TrendingDown size={20} />}
                      {isProfit ? '+' : ''}₹{pos.unrealized_pnl.toFixed(2)}
                    </div>
                  </div>
                </div>

                {/* MANUAL SELL BUTTON */}
                <div className="p-4 bg-gray-900/80 border-t border-gray-700">
                  <button 
                    onClick={() => handleManualClose(pos.id, pos.symbol)}
                    disabled={closingId === pos.id}
                    className="w-full flex items-center justify-center gap-2 bg-red-900/40 hover:bg-red-600 border border-red-500/40 hover:border-red-500 text-red-100 py-2.5 rounded transition-all font-bold tracking-wider text-xs uppercase disabled:opacity-50"
                  >
                    {closingId === pos.id ? (
                      <><Loader2 className="animate-spin" size={16} /> Executing Exit...</>
                    ) : (
                      <><XCircle size={16} /> Close Position</>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}