import { useState, useEffect } from 'react';

interface AnalysisFormProps {
  setLoading: (s: boolean) => void;
  prefilledSymbol?: string;
  defaultEquity?: number;
  defaultTradeMode?: 'ALL' | 'BUY_ONLY';
  defaultProduct?: 'AUTO' | 'INTRADAY' | 'DELIVERY';
  onRunAnalysis: (formData: any) => void;
}

export function AnalysisForm({
  setLoading,
  prefilledSymbol,
  defaultEquity = 100000,
  defaultTradeMode = 'ALL',
  defaultProduct = 'AUTO',
  onRunAnalysis,
}: AnalysisFormProps) {
  const [symbol, setSymbol] = useState('');
  const [equity, setEquity] = useState<number | ''>(defaultEquity);
  const [tradeModeFilter, setTradeModeFilter] = useState<'ALL' | 'BUY_ONLY'>(defaultTradeMode);
  const [preferredProduct, setPreferredProduct] = useState<'AUTO' | 'INTRADAY' | 'DELIVERY'>(defaultProduct);

  useEffect(() => {
    if (prefilledSymbol) setSymbol(prefilledSymbol);
  }, [prefilledSymbol]);

  useEffect(() => {
    setTradeModeFilter(defaultTradeMode);
  }, [defaultTradeMode]);

  useEffect(() => {
    setPreferredProduct(defaultProduct);
  }, [defaultProduct]);

  const handleAnalyze = (e: React.FormEvent) => {
    e.preventDefault();
    if (!symbol.trim() || Number(equity) <= 0) return;
    setLoading(true);

    onRunAnalysis({
      symbol: symbol.toUpperCase().trim(),
      exchange: 'NSE',
      timeframe: '1Day',
      account_equity: Number(equity),
      trade_mode_filter: tradeModeFilter,
      preferred_product: preferredProduct,
    });
  };

  return (
    <form onSubmit={handleAnalyze} className="flex flex-col gap-3.5">
      <div>
        <label className="block text-xs text-gray-400 mb-1 uppercase font-mono">Asset Symbol (NSE)</label>
        <input
          type="text"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
          placeholder="e.g., RELIANCE, TITAN, HAL"
          className="w-full bg-gray-900 border border-gray-700 rounded p-2 text-white uppercase focus:border-blue-500 focus:outline-none placeholder-gray-600 font-mono text-sm"
          required
        />
      </div>

      <div>
        <label className="block text-xs text-gray-400 mb-1 uppercase font-mono">Account Equity (₹)</label>
        <input
          type="number"
          min="100"
          value={equity}
          onChange={(e) => setEquity(e.target.value === '' ? '' : Number(e.target.value))}
          placeholder="e.g., 100000"
          className="w-full bg-gray-900 border border-gray-700 rounded p-2 text-white focus:border-blue-500 focus:outline-none placeholder-gray-600 font-mono text-sm"
          required
        />
      </div>

      <div className="grid grid-cols-2 gap-2.5">
        <div>
          <label className="block text-[11px] text-gray-400 mb-1 uppercase font-mono">Signal Mode</label>
          <select
            value={tradeModeFilter}
            onChange={(e) => setTradeModeFilter(e.target.value as 'ALL' | 'BUY_ONLY')}
            className="w-full bg-gray-900 border border-gray-700 rounded p-2 text-xs text-white focus:border-blue-500 focus:outline-none"
          >
            <option value="ALL">Buy &amp; Sell</option>
            <option value="BUY_ONLY">Buy Only</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] text-gray-400 mb-1 uppercase font-mono">Order Type</label>
          <select
            value={preferredProduct}
            onChange={(e) => setPreferredProduct(e.target.value as 'AUTO' | 'INTRADAY' | 'DELIVERY')}
            className="w-full bg-gray-900 border border-gray-700 rounded p-2 text-xs text-white focus:border-blue-500 focus:outline-none"
          >
            <option value="AUTO">AI Recommend (Auto)</option>
            <option value="INTRADAY">Intraday (MIS)</option>
            <option value="DELIVERY">Delivery (CNC)</option>
          </select>
        </div>
      </div>

      <button
        type="submit"
        className="mt-1 bg-blue-600 hover:bg-blue-500 text-white font-bold py-2.5 px-4 rounded transition-colors text-sm"
      >
        Run Multi-Agent Analysis
      </button>
    </form>
  );
}