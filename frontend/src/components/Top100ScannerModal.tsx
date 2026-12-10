import { useState } from 'react';
import {
  Radar,
  TrendingUp,
  TrendingDown,
  Zap,
  Layers,
  ArrowRight,
  Loader2,
  ShieldAlert,
  CheckCircle2,
  X,
  SearchX,
} from 'lucide-react';
import { api } from '../lib/api';

export interface ScannerRecommendation {
  symbol: string;
  set_number: number;
  current_price: number;
  direction: 'BUY' | 'SELL' | 'HOLD';
  agent_score: number;
  pattern_matched: boolean;
  patterns: string[];
  trigger_window: string;
  z_score: number;
  volume_surge_ratio: number;
  returns: {
    '7d': number;
    '15d': number;
    '30d': number;
    '40d': number;
  };
  recommended_product: 'INTRADAY' | 'DELIVERY';
  product_reason: string;
  rationale: string[];
  composite_rank: number;
  source_mode: 'PATTERN_MATCH' | 'MARKET_AGENT_FALLBACK';
}

interface ScanResponse {
  scan_outcome: string;
  sets_scanned: number[];
  total_stocks_evaluated: number;
  pattern_matches_found: number;
  fallback_used: boolean;
  trade_mode_filter: 'ALL' | 'BUY_ONLY';
  windows_analyzed: string[];
  // Supports both new dual-set backend response and legacy flat recommendations list
  set_1_recommendations?: ScannerRecommendation[];
  set_2_recommendations?: ScannerRecommendation[];
  recommendations?: ScannerRecommendation[];
}

export interface Top100ScannerModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectStock: (
    symbol: string,
    mode: 'ALL' | 'BUY_ONLY',
    product: 'INTRADAY' | 'DELIVERY'
  ) => void;
}

export function Top100ScannerModal({
  isOpen,
  onClose,
  onSelectStock,
}: Top100ScannerModalProps) {
  const [tradeFilter, setTradeFilter] = useState<'ALL' | 'BUY_ONLY'>('ALL');
  const [activeSetTab, setActiveSetTab] = useState<1 | 2>(1);
  const [scanning, setScanning] = useState(false);
  const [scanResult, setScanResult] = useState<ScanResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleRunScan = async () => {
    setScanning(true);
    setError(null);
    try {
      const res = await api.get('/scanner/top100', {
        params: { mode: tradeFilter, top_k: 5, scan_both: true },
      });
      setScanResult(res.data);
      // Default to Set 1 on fresh scan
      setActiveSetTab(1);
    } catch (err: unknown) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const typedErr = err as any;
      setError(
        typedErr.response?.data?.detail ||
          typedErr.message ||
          'Top 100 scan failed.'
      );
    } finally {
      setScanning(false);
    }
  };

  // Extract Set 1 and Set 2 lists from cached scanResult (no reload needed on tab switch)
  const set1Picks: ScannerRecommendation[] = scanResult
    ? scanResult.set_1_recommendations ??
      (scanResult.recommendations || [])
        .filter((item) => item.set_number === 1)
        .slice(0, 5)
    : [];

  const set2Picks: ScannerRecommendation[] = scanResult
    ? scanResult.set_2_recommendations ??
      (scanResult.recommendations || [])
        .filter((item) => item.set_number === 2)
        .slice(0, 5)
    : [];

  const displayedPicks = activeSetTab === 1 ? set1Picks : set2Picks;

  return (
    <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-gray-900 border border-gray-700 rounded-xl shadow-2xl w-full max-w-5xl max-h-[90vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="p-5 border-b border-gray-800 bg-gray-950 flex flex-wrap justify-between items-center gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-blue-600/20 border border-blue-500/40 rounded-lg text-blue-400">
              <Radar size={22} className={scanning ? 'animate-spin' : ''} />
            </div>
            <div>
              <h2 className="text-lg font-bold text-white tracking-wide">
                Top 100 Nifty AI Pattern Scanner (7D • 15D • 30D • 40D)
              </h2>
              <p className="text-xs text-gray-400">
                Dual-Set Scanner: Evaluates Set 1 (Top 50) &amp; Set 2 (Next 50)
                Simultaneously for Instant Tab Switching
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* BUY ONLY vs BUY & SELL Selector */}
            <div className="flex bg-gray-900 border border-gray-700 rounded-lg p-1 text-xs font-bold">
              <button
                type="button"
                onClick={() => setTradeFilter('ALL')}
                className={`px-3 py-1.5 rounded transition-colors ${
                  tradeFilter === 'ALL'
                    ? 'bg-blue-600 text-white'
                    : 'text-gray-400 hover:text-white'
                }`}
              >
                Buy &amp; Sell
              </button>
              <button
                type="button"
                onClick={() => setTradeFilter('BUY_ONLY')}
                className={`px-3 py-1.5 rounded transition-colors ${
                  tradeFilter === 'BUY_ONLY'
                    ? 'bg-green-600 text-white'
                    : 'text-gray-400 hover:text-white'
                }`}
              >
                Buy Only
              </button>
            </div>

            <button
              type="button"
              onClick={handleRunScan}
              disabled={scanning}
              className="bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-bold px-4 py-2 rounded-lg text-xs uppercase tracking-wider flex items-center gap-2 transition-colors"
            >
              {scanning ? (
                <Loader2 size={15} className="animate-spin" />
              ) : (
                <Zap size={15} />
              )}
              {scanning ? 'Scanning Both Sets...' : 'Scan Top 5 Picks'}
            </button>

            <button
              type="button"
              onClick={onClose}
              className="text-gray-400 hover:text-white p-1.5 rounded-lg hover:bg-gray-800"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="p-5 overflow-y-auto flex-1 space-y-4">
          {error && (
            <div className="p-3 bg-red-950/50 border border-red-500/40 rounded-lg text-xs text-red-300 flex items-center gap-2">
              <ShieldAlert size={16} />
              <span>{error}</span>
            </div>
          )}

          {!scanResult && !scanning && (
            <div className="py-16 text-center text-gray-400">
              <Layers size={40} className="mx-auto mb-3 text-blue-500/40" />
              <p className="text-sm font-semibold text-gray-300">
                Ready to scan Top 100 NSE Large-Caps across Set 1 &amp; Set 2
              </p>
              <p className="text-xs text-gray-500 mt-1 max-w-lg mx-auto">
                Scans both Set 1 (Top 50) and Set 2 (Next 50) in a single run
                for 7, 15, 30, and 40-day sudden drift or pick/raise breakouts.
                Switch seamlessly between Set 1 and Set 2 tabs without
                reloading.
              </p>
            </div>
          )}

          {scanResult && (
            <>
              {/* Scan Summary Strip */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-gray-950/80 border border-gray-800 p-3 rounded-lg text-xs">
                <div>
                  <span className="text-gray-500 block">Sets Scanned</span>
                  <span className="text-white font-bold font-mono">
                    {scanResult.sets_scanned
                      .map((s) => `Set ${s} (50)`)
                      .join(' + ')}
                  </span>
                </div>
                <div>
                  <span className="text-gray-500 block">Stocks Evaluated</span>
                  <span className="text-blue-400 font-bold font-mono">
                    {scanResult.total_stocks_evaluated} NSE Stocks
                  </span>
                </div>
                <div>
                  <span className="text-gray-500 block">Pattern Hits</span>
                  <span className="text-green-400 font-bold font-mono">
                    {scanResult.pattern_matches_found} Drift / Pick-Raise
                  </span>
                </div>
                <div>
                  <span className="text-gray-500 block">Selection Engine</span>
                  <span
                    className={`font-bold ${
                      scanResult.fallback_used
                        ? 'text-yellow-400'
                        : 'text-emerald-400'
                    }`}
                  >
                    {scanResult.fallback_used
                      ? 'Hybrid + Market Agent Fallback'
                      : 'Pure Pattern Match'}
                  </span>
                </div>
              </div>

              {/* INSTANT SET 1 / SET 2 SWITCHER TABS (NO RELOAD) */}
              <div className="flex items-center justify-between border-b border-gray-800 pb-3">
                <div className="flex items-center gap-2 bg-gray-950 p-1 rounded-lg border border-gray-800">
                  <button
                    type="button"
                    onClick={() => setActiveSetTab(1)}
                    className={`px-4 py-2 rounded-md text-xs font-bold tracking-wide flex items-center gap-2 transition-all ${
                      activeSetTab === 1
                        ? 'bg-blue-600 text-white shadow-lg shadow-blue-900/40'
                        : 'text-gray-400 hover:text-white hover:bg-gray-900'
                    }`}
                  >
                    <span>Set 1 (Nifty Top 50)</span>
                    <span
                      className={`px-1.5 py-0.5 rounded-full text-[10px] font-mono ${
                        activeSetTab === 1
                          ? 'bg-blue-800 text-blue-100'
                          : 'bg-gray-800 text-gray-400'
                      }`}
                    >
                      {set1Picks.length}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setActiveSetTab(2)}
                    className={`px-4 py-2 rounded-md text-xs font-bold tracking-wide flex items-center gap-2 transition-all ${
                      activeSetTab === 2
                        ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-900/40'
                        : 'text-gray-400 hover:text-white hover:bg-gray-900'
                    }`}
                  >
                    <span>Set 2 (Next 50)</span>
                    <span
                      className={`px-1.5 py-0.5 rounded-full text-[10px] font-mono ${
                        activeSetTab === 2
                          ? 'bg-indigo-800 text-indigo-100'
                          : 'bg-gray-800 text-gray-400'
                      }`}
                    >
                      {set2Picks.length}
                    </span>
                  </button>
                </div>

                <span className="text-[11px] text-gray-500 hidden sm:inline font-mono">
                  Showing Set {activeSetTab} Top Picks ({displayedPicks.length}{' '}
                  found) • Instant Switch
                </span>
              </div>

              {/* EMPTY STATE IF NO STOCKS AVAILABLE IN SELECTED SET */}
              {displayedPicks.length === 0 ? (
                <div className="py-12 px-4 text-center bg-gray-950/60 border border-dashed border-gray-800 rounded-xl">
                  <SearchX size={36} className="mx-auto mb-3 text-gray-500" />
                  <h3 className="text-sm font-bold text-gray-200">
                    No Matching Stocks Found in Set {activeSetTab}
                  </h3>
                  <p className="text-xs text-gray-400 mt-1 max-w-md mx-auto">
                    No stocks in{' '}
                    <span className="text-gray-300 font-semibold">
                      Set {activeSetTab} (
                      {activeSetTab === 1 ? 'Nifty Top 50' : 'Next 50'})
                    </span>{' '}
                    matched your{' '}
                    <span className="text-blue-400 font-semibold">
                      {tradeFilter === 'BUY_ONLY' ? 'Buy Only' : 'Buy & Sell'}
                    </span>{' '}
                    criteria during this scan. Try switching to{' '}
                    <button
                      type="button"
                      onClick={() => setActiveSetTab(activeSetTab === 1 ? 2 : 1)}
                      className="text-indigo-400 underline font-semibold hover:text-indigo-300"
                    >
                      Set {activeSetTab === 1 ? 2 : 1}
                    </button>{' '}
                    or changing the trade filter.
                  </p>
                </div>
              ) : (
                /* TOP 5 CARDS FOR ACTIVE SET */
                <div className="space-y-3">
                  {displayedPicks.map((item, idx) => (
                    <div
                      key={`${item.set_number}-${item.symbol}`}
                      className="bg-gray-800/80 border border-gray-700 hover:border-blue-500/60 rounded-lg p-4 flex flex-col lg:flex-row justify-between gap-4 transition-colors"
                    >
                      <div className="space-y-2 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-mono bg-gray-950 text-gray-400 px-2 py-0.5 rounded border border-gray-700">
                            #{idx + 1} • SET {item.set_number}
                          </span>
                          <span className="text-base font-bold text-white tracking-wider">
                            {item.symbol}
                          </span>
                          <span className="text-sm font-mono text-gray-300">
                            ₹{item.current_price.toFixed(2)}
                          </span>

                          {/* Action Badge */}
                          <span
                            className={`text-xs font-bold px-2.5 py-0.5 rounded flex items-center gap-1 ${
                              item.direction === 'BUY'
                                ? 'bg-green-500/20 text-green-400 border border-green-500/40'
                                : item.direction === 'SELL'
                                ? 'bg-red-500/20 text-red-400 border border-red-500/40'
                                : 'bg-gray-700 text-gray-300'
                            }`}
                          >
                            {item.direction === 'BUY' ? (
                              <TrendingUp size={12} />
                            ) : (
                              <TrendingDown size={12} />
                            )}
                            {item.direction}
                          </span>

                          {/* INTRADAY vs DELIVERY Recommendation Pill */}
                          <span
                            className={`text-[11px] font-bold px-2.5 py-0.5 rounded border ${
                              item.recommended_product === 'INTRADAY'
                                ? 'bg-amber-500/15 text-amber-300 border-amber-500/40'
                                : 'bg-purple-500/15 text-purple-300 border-purple-500/40'
                            }`}
                          >
                            {item.recommended_product === 'INTRADAY'
                              ? '⚡ INTRADAY (MIS)'
                              : '📦 DELIVERY (CNC)'}
                          </span>

                          {item.pattern_matched ? (
                            <span className="text-[10px] font-mono bg-emerald-950 text-emerald-300 border border-emerald-700/50 px-2 py-0.5 rounded flex items-center gap-1">
                              <CheckCircle2 size={11} />{' '}
                              {item.patterns.join(' + ')} ({item.trigger_window}
                              )
                            </span>
                          ) : (
                            <span className="text-[10px] font-mono bg-yellow-950/60 text-yellow-300 border border-yellow-700/50 px-2 py-0.5 rounded">
                              MARKET AGENT FALLBACK (Score {item.agent_score}
                              /100)
                            </span>
                          )}
                        </div>

                        {/* 7D / 15D / 30D / 40D Drift Matrix */}
                        <div className="grid grid-cols-5 gap-2 max-w-xl text-[11px] font-mono">
                          {(['7d', '15d', '30d', '40d'] as const).map((w) => {
                            const val = item.returns[w];
                            return (
                              <div
                                key={w}
                                className="bg-gray-900/90 px-2 py-1 rounded border border-gray-700/70"
                              >
                                <span className="text-gray-500 uppercase mr-1">
                                  {w}:
                                </span>
                                <span
                                  className={
                                    val >= 0 ? 'text-green-400' : 'text-red-400'
                                  }
                                >
                                  {val >= 0 ? '+' : ''}
                                  {val}%
                                </span>
                              </div>
                            );
                          })}
                          <div className="bg-gray-900/90 px-2 py-1 rounded border border-gray-700/70">
                            <span className="text-gray-500 mr-1">Vol:</span>
                            <span className="text-blue-400">
                              {item.volume_surge_ratio}x
                            </span>
                          </div>
                        </div>

                        <p className="text-xs text-gray-400 leading-relaxed">
                          {item.product_reason}
                        </p>
                      </div>

                      <div className="flex items-center justify-end">
                        <button
                          type="button"
                          onClick={() => {
                            onSelectStock(
                              item.symbol,
                              tradeFilter,
                              item.recommended_product
                            );
                            onClose();
                          }}
                          className="bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold px-4 py-2.5 rounded-lg flex items-center gap-2 whitespace-nowrap transition-colors"
                        >
                          Run Full AI Analysis <ArrowRight size={14} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}