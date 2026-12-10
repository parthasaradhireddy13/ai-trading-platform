import { useState, useEffect } from 'react';
import {
  CheckCircle,
  Loader2,
  AlertTriangle,
  RotateCcw,
  Clock,
  PauseCircle,
  Zap,
  Package,
} from 'lucide-react';
import { api } from '../lib/api';

interface ProposalCardProps {
  analysisData: any;
  onReset?: () => void;
}

export function ProposalCard({ analysisData, onReset }: ProposalCardProps) {
  const [isExecuting, setIsExecuting] = useState(false);
  const [tradeStatus, setTradeStatus] = useState<'pending' | 'success' | 'rejected' | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [executionDetails, setExecutionDetails] = useState<{
    timestamp: string;
    orderId?: string;
    executedQuantity?: number;
    productType?: string;
  } | null>(null);

  const [customQuantity, setCustomQuantity] = useState<number>(0);
  const [selectedProduct, setSelectedProduct] = useState<'INTRADAY' | 'DELIVERY'>('DELIVERY');

  const proposal = analysisData?.proposal;
  const riskInfo = proposal?.risk || {};
  const rawQuantity = riskInfo.position_size || 0;
  const direction = (proposal?.direction || 'HOLD').toUpperCase();
  const isTradeActive = direction === 'BUY' || direction === 'SELL';
  const safeQuantity = isTradeActive ? Math.max(1, Math.floor(rawQuantity)) : 0;

  useEffect(() => {
    setCustomQuantity(safeQuantity);
  }, [safeQuantity]);

  useEffect(() => {
    if (proposal?.recommended_product) {
      setSelectedProduct(proposal.recommended_product === 'INTRADAY' ? 'INTRADAY' : 'DELIVERY');
    }
  }, [proposal?.recommended_product]);

  if (!analysisData || !analysisData.proposal) {
    return (
      <div className="bg-gray-800 border border-gray-700 rounded-lg p-5 h-full flex flex-col items-center justify-center text-gray-500 shadow-lg min-h-[320px]">
        <span className="text-sm font-bold uppercase tracking-widest text-gray-400">Awaiting Analysis</span>
        <span className="text-xs mt-1 text-gray-500">Run Top 100 Scanner or evaluate a stock to generate a proposal</span>
      </div>
    );
  }

  const symbol = proposal.symbol;
  const isLive = proposal.execution_mode !== 'PAPER';
  const safeEntry = riskInfo.entry_price || proposal.market?.current_price || 0;
  const safeStopLoss = riskInfo.stop_loss || 0;
  const safeTakeProfit = riskInfo.take_profit || 0;
  const estimatedDuration = proposal.estimated_duration || 'N/A - Standby';
  const requiredCapital = customQuantity * safeEntry;
  const drift = proposal.drift_analysis || {};

  const handleApprove = async () => {
    if (isTradeActive && customQuantity <= 0) {
      setErrorMessage('Quantity must be at least 1.');
      return;
    }

    setIsExecuting(true);
    setErrorMessage(null);
    try {
      const res = await api.post(`/proposals/${analysisData.request_id}/approve`, {
        proposal_hash: analysisData.proposal_hash,
        override_quantity: customQuantity,
        product_type: selectedProduct,
      });
      setExecutionDetails({
        timestamp: new Date().toLocaleTimeString(),
        orderId: res.data?.order_id || `ORD-${Math.floor(100000 + Math.random() * 900000)}`,
        executedQuantity: customQuantity,
        productType: res.data?.product_type || selectedProduct,
      });
      setTradeStatus('success');
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.message || 'Execution failed.';
      setErrorMessage(detail);
      setIsExecuting(false);
    }
  };

  const handleReject = async () => {
    setIsExecuting(true);
    setErrorMessage(null);
    try {
      await api.post(`/proposals/${analysisData.request_id}/reject`, {
        proposal_hash: analysisData.proposal_hash,
        reason: 'Rejected by human operator via UI',
      });
      setExecutionDetails({ timestamp: new Date().toLocaleTimeString() });
      setTradeStatus('rejected');
    } catch {
      setErrorMessage('Failed to reject proposal.');
      setIsExecuting(false);
    }
  };

  const handleResetCard = () => {
    setTradeStatus(null);
    setErrorMessage(null);
    setExecutionDetails(null);
    setIsExecuting(false);
    if (onReset) onReset();
  };

  if (tradeStatus === 'rejected') {
    return (
      <div className="bg-gray-800 border border-gray-700 rounded-lg p-5 h-full flex flex-col items-center justify-center text-center shadow-lg min-h-[320px]">
        <PauseCircle size={32} className="text-gray-400 mb-2" />
        <h3 className="text-white font-bold uppercase text-sm tracking-wider">Proposal Dismissed</h3>
        <p className="text-xs text-gray-400 mt-1 mb-4">No order was placed for {symbol}.</p>
        <button
          onClick={handleResetCard}
          className="bg-blue-600 hover:bg-blue-500 text-white font-semibold py-2 px-4 rounded text-xs uppercase tracking-wider flex items-center gap-2"
        >
          <RotateCcw size={14} /> Analyze Another Stock
        </button>
      </div>
    );
  }

  if (tradeStatus === 'success') {
    return (
      <div className="bg-gray-800 border border-green-500/40 rounded-lg p-5 h-full flex flex-col justify-between shadow-xl min-h-[320px]">
        <div>
          <div className="flex items-center justify-between border-b border-gray-700 pb-3 mb-4">
            <div className="flex items-center gap-2 text-green-400">
              <CheckCircle size={20} />
              <span className="text-sm font-bold tracking-wider uppercase">Order Transmitted</span>
            </div>
            <span className="text-[11px] bg-green-950/60 border border-green-500/30 text-green-300 px-2 py-0.5 rounded font-mono">
              {isLive ? 'LIVE NSE' : 'PAPER'} • {executionDetails?.productType}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 mb-4">
            <div className="bg-gray-900/60 p-2.5 rounded border border-gray-700/40">
              <span className="text-[11px] text-gray-400 block">Instrument</span>
              <span className="text-sm font-bold text-white">{symbol} (NSE)</span>
            </div>
            <div className="bg-gray-900/60 p-2.5 rounded border border-gray-700/40">
              <span className="text-[11px] text-gray-400 block">Action &amp; Qty</span>
              <span className="text-sm font-bold text-green-400">
                {direction} {executionDetails?.executedQuantity} Qty ({executionDetails?.productType})
              </span>
            </div>
            <div className="bg-gray-900/60 p-2.5 rounded border border-gray-700/40">
              <span className="text-[11px] text-gray-400 block">Execution Price</span>
              <span className="text-sm font-bold text-white font-mono">₹{safeEntry.toFixed(2)}</span>
            </div>
            <div className="bg-gray-900/60 p-2.5 rounded border border-gray-700/40">
              <span className="text-[11px] text-gray-400 block">Order ID / Time</span>
              <span className="text-xs font-bold text-gray-300 font-mono">
                {executionDetails?.orderId} ({executionDetails?.timestamp})
              </span>
            </div>
          </div>
        </div>

        <button
          onClick={handleResetCard}
          className="mt-4 w-full bg-blue-600 hover:bg-blue-500 text-white font-semibold py-2.5 px-4 rounded text-xs uppercase tracking-wider flex items-center justify-center gap-2 transition-colors"
        >
          <RotateCcw size={14} />
          Analyze Another Stock
        </button>
      </div>
    );
  }

  return (
    <div
      className={`bg-gray-800 border rounded-lg p-5 h-full flex flex-col justify-between shadow-lg min-h-[320px] ${
        isTradeActive ? 'border-yellow-500/30' : 'border-gray-700'
      }`}
    >
      <div>
        <div className="flex justify-between items-center mb-3 border-b border-gray-700 pb-3">
          <h3
            className={`text-sm font-bold uppercase tracking-widest flex items-center gap-2 ${
              isTradeActive ? 'text-yellow-500' : 'text-gray-400'
            }`}
          >
            {isTradeActive ? (
              <>
                <span className="w-2 h-2 rounded-full bg-yellow-500 animate-pulse" />
                Human Approval Required
              </>
            ) : (
              <>
                <PauseCircle size={16} className="text-gray-400" />
                Monitor Mode (No Action Required)
              </>
            )}
          </h3>
          <span className="text-[10px] bg-blue-500/20 text-blue-400 border border-blue-500/40 px-2 py-0.5 rounded font-mono font-bold uppercase">
            {isLive ? 'LIVE NSE' : 'PAPER'}
          </span>
        </div>

        {/* AI INTRADAY VS DELIVERY RECOMMENDATION BANNER */}
        {proposal.recommended_product && (
          <div className="mb-3 p-2.5 rounded border border-indigo-500/30 bg-indigo-950/30 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="text-xs">
              <span className="font-bold text-indigo-300 uppercase tracking-wider flex items-center gap-1.5">
                {proposal.recommended_product === 'INTRADAY' ? <Zap size={13} /> : <Package size={13} />}
                AI Recommends: {proposal.recommended_product} ({proposal.recommended_product === 'INTRADAY' ? 'MIS' : 'CNC'})
              </span>
              {proposal.product_reason && (
                <p className="text-[11px] text-gray-300 mt-0.5">{proposal.product_reason}</p>
              )}
            </div>

            {isTradeActive && (
              <div className="flex bg-gray-950 border border-gray-700 rounded p-0.5 text-[11px] font-bold self-start sm:self-center">
                <button
                  type="button"
                  onClick={() => setSelectedProduct('INTRADAY')}
                  className={`px-2.5 py-1 rounded transition-colors ${
                    selectedProduct === 'INTRADAY' ? 'bg-amber-600 text-white' : 'text-gray-400 hover:text-white'
                  }`}
                >
                  Intraday
                </button>
                <button
                  type="button"
                  disabled={direction === 'SELL'}
                  onClick={() => setSelectedProduct('DELIVERY')}
                  title={direction === 'SELL' ? 'Short SELL requires Intraday on NSE' : 'Hold in Demat'}
                  className={`px-2.5 py-1 rounded transition-colors disabled:opacity-30 ${
                    selectedProduct === 'DELIVERY' ? 'bg-purple-600 text-white' : 'text-gray-400 hover:text-white'
                  }`}
                >
                  Delivery
                </button>
              </div>
            )}
          </div>
        )}

        {/* 7D / 15D / 30D / 40D Drift Summary Strip */}
        {drift && drift.windows && (
          <div className="grid grid-cols-4 gap-2 mb-3 text-[11px] font-mono">
            {(['7d', '15d', '30d', '40d'] as const).map((w) => {
              const val = drift.windows?.[w]?.return_pct ?? 0;
              return (
                <div key={w} className="bg-gray-900/70 px-2 py-1 rounded border border-gray-700/60 text-center">
                  <span className="text-gray-400 uppercase">{w}: </span>
                  <span className={val >= 0 ? 'text-green-400 font-bold' : 'text-red-400 font-bold'}>
                    {val >= 0 ? '+' : ''}
                    {val}%
                  </span>
                </div>
              );
            })}
          </div>
        )}

        <div className="grid grid-cols-2 gap-3 mb-4">
          <div className="bg-gray-900/50 p-3 rounded border border-gray-700/50">
            <span className="text-[11px] text-gray-400 block mb-0.5">Asset &amp; Action</span>
            <span
              className={`text-base font-bold ${
                direction === 'BUY' ? 'text-green-500' : direction === 'SELL' ? 'text-red-500' : 'text-gray-400'
              }`}
            >
              {direction} {symbol}
            </span>
          </div>

          <div className="bg-gray-900/50 p-3 rounded border border-gray-700/50 flex flex-col justify-center">
            <div className="flex justify-between items-center mb-1">
              <span className="text-[11px] text-gray-400">Position Size</span>
              {isTradeActive && (
                <span className="text-[9px] bg-blue-900/50 text-blue-400 px-1 rounded border border-blue-800/50">
                  AI: {safeQuantity}
                </span>
              )}
            </div>
            {isTradeActive ? (
              <input
                type="number"
                min="1"
                value={customQuantity}
                onChange={(e) => setCustomQuantity(parseInt(e.target.value) || 0)}
                className="w-full bg-gray-950 border border-gray-600 focus:border-blue-500 text-white font-mono text-sm rounded px-2 py-1 outline-none transition-colors"
              />
            ) : (
              <span className="text-base font-bold text-white">0 Shares</span>
            )}
          </div>

          <div className="bg-gray-900/50 p-3 rounded border border-gray-700/50 col-span-2 flex justify-between items-center">
            <div>
              <span className="text-[11px] text-gray-400 block mb-0.5">Required Capital</span>
              <span className={`text-sm font-bold font-mono ${isTradeActive ? 'text-blue-400' : 'text-gray-500'}`}>
                ₹{requiredCapital.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </span>
            </div>
            <div className="text-right">
              <span className="text-[11px] text-gray-400 block mb-0.5">Current LTP</span>
              <span className="text-base font-bold text-white font-mono">₹{safeEntry.toFixed(2)}</span>
            </div>
          </div>

          {isTradeActive && (
            <div className="bg-gray-900/50 p-3 rounded border border-gray-700/50 col-span-2 flex justify-between items-center">
              <div>
                <span className="text-[11px] text-gray-400 block mb-0.5">Stop Loss</span>
                <span className="text-xs font-bold text-red-400 font-mono">₹{safeStopLoss.toFixed(2)}</span>
              </div>
              <div className="text-center">
                <span className="text-[11px] text-gray-400 flex items-center justify-center gap-1 mb-0.5">
                  <Clock size={10} /> Duration
                </span>
                <span className="text-[10px] font-bold text-gray-300">{estimatedDuration}</span>
              </div>
              <div className="text-right">
                <span className="text-[11px] text-gray-400 block mb-0.5">Take Profit</span>
                <span className="text-xs font-bold text-green-400 font-mono">₹{safeTakeProfit.toFixed(2)}</span>
              </div>
            </div>
          )}
        </div>

        {errorMessage && (
          <div className="mb-4 p-2.5 bg-red-950/40 border border-red-500/40 rounded text-xs text-red-300 flex items-center gap-2">
            <AlertTriangle size={15} className="text-red-400 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}
      </div>

      <div className="flex gap-3">
        <button
          onClick={handleApprove}
          disabled={isExecuting || !isTradeActive || customQuantity <= 0}
          className={`flex-1 font-bold py-2.5 rounded text-xs uppercase tracking-wider transition-all disabled:opacity-40 disabled:cursor-not-allowed flex justify-center items-center gap-2 text-white shadow-lg ${
            isTradeActive ? 'bg-green-600 hover:bg-green-500' : 'bg-gray-700 text-gray-400'
          }`}
        >
          {isExecuting ? (
            <Loader2 className="animate-spin" size={16} />
          ) : isTradeActive ? (
            `Execute ${selectedProduct} (${customQuantity} Qty)`
          ) : (
            'Trade Inactive (Hold)'
          )}
        </button>

        <button
          onClick={handleReject}
          disabled={isExecuting}
          className="flex-1 bg-red-600/90 hover:bg-red-600 text-white font-bold py-2.5 rounded text-xs uppercase tracking-wider transition-colors disabled:opacity-50 flex justify-center items-center gap-2"
        >
          {isExecuting ? <Loader2 className="animate-spin" size={16} /> : 'Dismiss'}
        </button>
      </div>
    </div>
  );
}