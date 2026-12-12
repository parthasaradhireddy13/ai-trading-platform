import { useState, useEffect, useRef } from 'react';
import type { Session } from '@supabase/supabase-js';
import {
  Activity,
  Menu,
  X,
  ServerCog,
  Briefcase,
  ToggleLeft,
  ToggleRight,
  DollarSign,
  RefreshCw,
  AlertTriangle,
  CheckCircle,
  AlertCircle,
  Radar,
  KeyRound,
  LogOut,
} from 'lucide-react';
import { api } from './lib/api';
import { supabase } from './lib/supabase';
import { AuthScreen } from './components/AuthScreen';
import { BrokerSettingsModal } from './components/BrokerSettingsModal';
import { AnalysisForm } from './components/AnalysisForm';
import { ProposalCard } from './components/ProposalCard';
import { TradingChart } from './components/TradingChart';
import { AIPredictionChart } from './components/AIPredictionChart';
import { Watchlist } from './components/Watchlist';
import { AdvancedAgentMonitor, type AgentActivity } from './components/AdvancedAgentMonitor';
import { PositionsDashboard } from './components/PositionsDashboard';
import { Top100ScannerModal } from './components/Top100ScannerModal';

const initialAgents: AgentActivity[] = [
  { id: 'market_data', name: 'Market Data Agent', status: 'idle', currentTask: 'Waiting for trigger', latestOutput: '', logs: [] },
  { id: 'quant', name: 'Quant Agent', status: 'idle', currentTask: 'Waiting for trigger', latestOutput: '', logs: [] },
  { id: 'patterns', name: 'Pattern Agent', status: 'idle', currentTask: 'Waiting for trigger', latestOutput: '', logs: [] },
  { id: 'news', name: 'News Agent', status: 'idle', currentTask: 'Waiting for trigger', latestOutput: '', logs: [] },
  { id: 'sentiment', name: 'Sentiment Agent', status: 'idle', currentTask: 'Waiting for trigger', latestOutput: '', logs: [] },
  { id: 'signal', name: 'Signal Agent', status: 'idle', currentTask: 'Waiting for trigger', latestOutput: '', logs: [] },
  { id: 'risk', name: 'Risk Agent', status: 'idle', currentTask: 'Waiting for trigger', latestOutput: '', logs: [] },
];

type ToastType = 'success' | 'error' | 'info';
interface ModalConfig {
  isOpen: boolean;
  type: 'confirm' | 'prompt' | 'alert';
  title: string;
  message: string;
  onConfirm?: (value?: string) => void;
  onCancel?: () => void;
}

function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [isBrokerModalOpen, setIsBrokerModalOpen] = useState(false);

  const [backendStatus, setBackendStatus] = useState<string>('Checking connection...');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [analysisData, setAnalysisData] = useState<any>(null);
  const [agents, setAgents] = useState<AgentActivity[]>(initialAgents);
  const [currentView, setCurrentView] = useState<'research' | 'portfolio'>('research');
  const [isWatchlistOpen, setIsWatchlistOpen] = useState(false);
  const [isTelemetryOpen, setIsTelemetryOpen] = useState(false);
  const [isScannerOpen, setIsScannerOpen] = useState(false);

  const [selectedWatchlistSymbol, setSelectedWatchlistSymbol] = useState<string>('');
  const [selectedTradeMode, setSelectedTradeMode] = useState<'ALL' | 'BUY_ONLY'>('ALL');
  const [selectedProductPref, setSelectedProductPref] = useState<'AUTO' | 'INTRADAY' | 'DELIVERY'>('AUTO');

  // Settings State
  const [isPaperTrade, setIsPaperTrade] = useState(true);
  const [virtualEquity, setVirtualEquity] = useState(100000);
  const [isSettingsLoading, setIsSettingsLoading] = useState(false);

  // Custom UI State (Toasts & Modals)
  const [toast, setToast] = useState<{ message: string; type: ToastType } | null>(null);
  const [modal, setModal] = useState<ModalConfig>({ isOpen: false, type: 'alert', title: '', message: '' });
  const [modalInput, setModalInput] = useState('');
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const simulationTimers = useRef<ReturnType<typeof setTimeout>[]>([]);

  const clearSimulationTimers = () => {
    simulationTimers.current.forEach((timer) => clearTimeout(timer));
    simulationTimers.current = [];
  };

  const showToast = (message: string, type: ToastType = 'info') => {
    if (toastTimer.current) clearTimeout(toastTimer.current);
    setToast({ message, type });
    toastTimer.current = setTimeout(() => setToast(null), 4000);
  };

  const customConfirm = (title: string, message: string): Promise<boolean> => {
    return new Promise((resolve) => {
      setModal({
        isOpen: true,
        type: 'confirm',
        title,
        message,
        onConfirm: () => {
          setModal((prev) => ({ ...prev, isOpen: false }));
          resolve(true);
        },
        onCancel: () => {
          setModal((prev) => ({ ...prev, isOpen: false }));
          resolve(false);
        },
      });
    });
  };

  const customPrompt = (title: string, message: string, defaultValue: string = ''): Promise<string | null> => {
    setModalInput(defaultValue);
    return new Promise((resolve) => {
      setModal({
        isOpen: true,
        type: 'prompt',
        title,
        message,
        onConfirm: (val) => {
          setModal((prev) => ({ ...prev, isOpen: false }));
          resolve(val || null);
        },
        onCancel: () => {
          setModal((prev) => ({ ...prev, isOpen: false }));
          resolve(null);
        },
      });
    });
  };

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setAuthLoading(false);
    });

    const { data: listener } = supabase.auth.onAuthStateChange((_event, newSession) => {
      setSession(newSession);
    });

    return () => listener.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (!session) return;

    api
      .get('/health')
      .then((res) => setBackendStatus(`Connected (Env: ${res.data.env})`))
      .catch(() => setBackendStatus('Backend Offline'));

    api
      .get('/settings')
      .then((res) => {
        setIsPaperTrade(res.data.paper_trading);
        setVirtualEquity(res.data.virtual_equity);
      })
      .catch((err) => console.error('Failed to load settings:', err));

    return () => clearSimulationTimers();
  }, [session]);

  const handleToggleMode = async () => {
    if (isPaperTrade) {
      const confirmed = await customConfirm(
        'WARNING: SWITCHING TO LIVE TRADING',
        'Orders approved in this mode will be sent directly to the National Stock Exchange (NSE) using real capital. Continue?'
      );
      if (!confirmed) return;
    }

    setIsSettingsLoading(true);
    try {
      const nextState = !isPaperTrade;
      await api.post('/settings/toggle-mode', { paper_trading: nextState });
      setIsPaperTrade(nextState);
      showToast(`Switched to ${nextState ? 'Paper Trading' : 'Live NSE Trading'} mode`, 'success');
    } catch {
      showToast('Failed to toggle trading mode.', 'error');
    } finally {
      setIsSettingsLoading(false);
    }
  };

  const handleResetEquity = async () => {
    const input = await customPrompt(
      'Reset Virtual Capital',
      'Enter your desired virtual paper capital (₹):',
      virtualEquity.toString()
    );
    if (!input) return;

    const amount = parseFloat(input);
    if (isNaN(amount) || amount <= 0) {
      showToast('Please enter a valid positive number.', 'error');
      return;
    }

    try {
      await api.post('/settings/reset-equity', { amount });
      setVirtualEquity(amount);
      showToast(`Virtual trading account reset to ₹${amount.toLocaleString()}`, 'success');
    } catch {
      showToast('Failed to reset virtual equity.', 'error');
    }
  };

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const handleRunAnalysis = async (formData: any) => {
    clearSimulationTimers();
    setIsAnalyzing(true);
    setAnalysisData(null);
    setAgents(initialAgents);
    setIsTelemetryOpen(true);

    setAgents((prev) =>
      prev.map((a, i) =>
        i === 0 ? { ...a, status: 'running', currentTask: 'Fetching 75-day OHLCV bars from Angel One...' } : a
      )
    );

    const scheduleSimulatedStep = (index: number, task: string, output: string, delayMs: number) => {
      const timer = setTimeout(() => {
        setAgents((prev) =>
          prev.map((a, i) => {
            if (i === index - 1) {
              return { ...a, status: 'completed', latestOutput: output, logs: [...a.logs, 'Completed step'] };
            }
            if (i === index) {
              return { ...a, status: 'running', currentTask: task };
            }
            return a;
          })
        );
      }, delayMs);
      simulationTimers.current.push(timer);
    };

    scheduleSimulatedStep(1, 'Calculating RSI, MACD & 7/15/30/40D Drift...', 'OHLCV data retrieved', 1000);
    scheduleSimulatedStep(2, 'Scanning for Candlestick & Pick/Raise patterns...', 'Indicators & drift calculated', 2000);
    scheduleSimulatedStep(3, 'Scraping News Sources...', 'Pattern scan complete', 3000);
    scheduleSimulatedStep(4, 'Running NLP sentiment analysis...', 'News downloaded', 4000);
    scheduleSimulatedStep(5, 'Evaluating Signal & Intraday vs Delivery...', 'Sentiment analyzed', 5000);
    scheduleSimulatedStep(6, 'Calculating Stop Loss & Position Size...', 'Signal & product evaluated', 6000);

    try {
      const res = await api.post('/analysis', formData);
      const realData = res.data.agent_data || {};
      const proposal = res.data.proposal || {};
      const drift = realData.drift_metrics || proposal.drift_analysis || {};

      const finalizeTimer = setTimeout(() => {
        setAgents([
          {
            id: 'market_data',
            name: 'Market Data Agent',
            status: 'completed',
            currentTask: 'Finished fetching data',
            latestOutput: `Retrieved latest OHLCV for ${formData.symbol}`,
            logs: [
              'Data Source: Angel One SmartAPI',
              `Latest Close Price: ₹${proposal?.market?.current_price || proposal?.risk?.entry_price || 'N/A'}`,
            ],
          },
          {
            id: 'quant',
            name: 'Quant Agent',
            status: 'completed',
            currentTask: 'Calculators finished',
            latestOutput: `RSI: ${realData.indicators?.rsi?.toFixed(2) || 'N/A'} | 7D: ${drift.return_7d_pct ?? 0}% | 30D: ${drift.return_30d_pct ?? 0}%`,
            logs: [
              `RSI 14: ${realData.indicators?.rsi?.toFixed(2) || 'N/A'}`,
              `MACD: ${realData.indicators?.macd?.toFixed(2) || 'N/A'} (Signal: ${realData.indicators?.macd_signal?.toFixed(2) || 'N/A'})`,
              `Drift Windows -> 7D: ${drift.return_7d_pct ?? 0}%, 15D: ${drift.return_15d_pct ?? 0}%, 30D: ${drift.return_30d_pct ?? 0}%, 40D: ${drift.return_40d_pct ?? 0}%`,
            ],
          },
          {
            id: 'patterns',
            name: 'Pattern Agent',
            status: 'completed',
            currentTask: 'Scan complete',
            latestOutput: drift.pattern_detected
              ? `Detected: ${(drift.patterns_matched || []).join(', ')} (${drift.trigger_window})`
              : // eslint-disable-next-line @typescript-eslint/no-explicit-any
                realData.patterns?.filter((p: any) => p.detected).map((p: any) => p.pattern).join(', ') ||
                'No clear patterns detected',
            logs: [
              `Sudden Drift / Pick-Raise Match: ${drift.pattern_detected ? 'YES' : 'NO'} (Z-Score: ${drift.z_score ?? 0})`,
              // eslint-disable-next-line @typescript-eslint/no-explicit-any
              ...(realData.patterns?.map((p: any) => `> Candle Pattern: ${p.pattern} (Detected: ${p.detected})`) || []),
            ],
          },
          {
            id: 'news',
            name: 'News Agent',
            status: 'completed',
            currentTask: 'Scraping complete',
            latestOutput: `Found ${realData.news?.length || 0} recent articles`,
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            logs: realData.news?.map((n: any) => `> "${n.headline || n.summary || 'Unknown'}"`) || [
              'No recent news found.',
            ],
          },
          {
            id: 'sentiment',
            name: 'Sentiment Agent',
            status: 'completed',
            currentTask: 'NLP complete',
            latestOutput: `Overall Sentiment: ${realData.sentiment?.sentiment || 'neutral'} (Score: ${realData.sentiment?.score ?? '0.0'})`,
            logs: [`Summary: ${realData.sentiment?.summary || 'N/A'}`],
          },
          {
            id: 'signal',
            name: 'Signal Agent',
            status: 'completed',
            currentTask: 'Signal & Product evaluated',
            latestOutput: `Signal: ${proposal?.direction || 'HOLD'} | Product: ${proposal?.recommended_product || 'DELIVERY'}`,
            logs: [
              `Recommended Product: ${proposal?.recommended_product || 'DELIVERY'} - ${proposal?.product_reason || ''}`,
              ...(realData.signal_rationale?.length
                ? realData.signal_rationale.map((r: string) => `> ${r}`)
                : ['Evaluated rules against quantitative and sentiment criteria.']),
            ],
          },
          {
            id: 'risk',
            name: 'Risk Agent',
            status: 'completed',
            currentTask: 'Math complete',
            latestOutput: `Risk: ₹${proposal?.risk?.risk_amount?.toFixed(2) || '0'} | Pos Size: ${proposal?.risk?.position_size || 0} Shares`,
            logs: [
              `Stop Loss: ₹${proposal?.risk?.stop_loss || '0'}`,
              `Take Profit: ₹${proposal?.risk?.take_profit || '0'}`,
              `Risk/Reward: 1:${proposal?.risk?.risk_reward_ratio || '2'}`,
            ],
          },
        ]);

        setAnalysisData(res.data);
        setIsAnalyzing(false);
      }, 7000);

      simulationTimers.current.push(finalizeTimer);
    } catch (err: unknown) {
      clearSimulationTimers();
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const typedErr = err as any;
      const errorMsg = typedErr.response?.data?.detail || typedErr.message || 'Error occurred';
      setAgents((prev) =>
        prev.map((a) =>
          a.status === 'running' ? { ...a, status: 'error', currentTask: 'Failed to complete', latestOutput: errorMsg } : a
        )
      );
      setIsAnalyzing(false);
      showToast(`Analysis failed: ${errorMsg}`, 'error');
    }
  };

  const handleResetAnalysis = () => {
    clearSimulationTimers();
    setAnalysisData(null);
    setAgents(initialAgents);
    setIsAnalyzing(false);
  };

  if (authLoading) {
    return (
      <div className="min-h-screen bg-gray-950 text-gray-400 flex items-center justify-center font-mono text-sm">
        Loading secure session...
      </div>
    );
  }

  if (!session) {
    return <AuthScreen />;
  }

  return (
    <div className="min-h-screen bg-gray-900 text-gray-100 flex flex-col relative overflow-hidden">
      {/* TOAST NOTIFICATION */}
      {toast && (
        <div
          className={`fixed top-4 left-1/2 transform -translate-x-1/2 z-[100] px-4 py-3 rounded shadow-2xl flex items-center gap-3 border transition-all animate-in slide-in-from-top-4 fade-in duration-300 ${
            toast.type === 'success'
              ? 'bg-green-900/90 border-green-500 text-green-100'
              : toast.type === 'error'
              ? 'bg-red-900/90 border-red-500 text-red-100'
              : 'bg-gray-800/90 border-gray-600 text-gray-200'
          }`}
        >
          {toast.type === 'success' && <CheckCircle size={18} />}
          {toast.type === 'error' && <AlertTriangle size={18} />}
          {toast.type === 'info' && <AlertCircle size={18} />}
          <span className="text-sm font-medium">{toast.message}</span>
        </div>
      )}

      {/* CUSTOM MODAL OVERLAY */}
      {modal.isOpen && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-[100] flex items-center justify-center p-4">
          <div className="bg-gray-800 border border-gray-700 rounded-lg shadow-2xl w-full max-w-md overflow-hidden animate-in zoom-in-95 duration-200">
            <div
              className={`p-4 border-b ${
                modal.type === 'confirm' ? 'border-red-900/50 bg-red-950/20' : 'border-gray-700 bg-gray-900/50'
              }`}
            >
              <h3
                className={`text-lg font-bold flex items-center gap-2 ${
                  modal.type === 'confirm' ? 'text-red-400' : 'text-white'
                }`}
              >
                {modal.type === 'confirm' && <AlertTriangle size={20} />}
                {modal.title}
              </h3>
            </div>
            <div className="p-6">
              <p className="text-gray-300 text-sm mb-4 leading-relaxed">{modal.message}</p>

              {modal.type === 'prompt' && (
                <input
                  type="number"
                  autoFocus
                  className="w-full bg-gray-900 border border-gray-600 rounded p-2.5 text-white font-mono focus:outline-none focus:border-blue-500 transition-colors"
                  value={modalInput}
                  onChange={(e) => setModalInput(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && modal.onConfirm?.(modalInput)}
                />
              )}
            </div>
            <div className="p-4 border-t border-gray-700 bg-gray-900/50 flex justify-end gap-3">
              <button
                onClick={modal.onCancel}
                className="px-4 py-2 rounded text-sm font-medium text-gray-400 hover:text-white hover:bg-gray-700 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => modal.onConfirm?.(modal.type === 'prompt' ? modalInput : undefined)}
                className={`px-4 py-2 rounded text-sm font-bold tracking-wide transition-colors ${
                  modal.type === 'confirm'
                    ? 'bg-red-600 hover:bg-red-500 text-white'
                    : 'bg-blue-600 hover:bg-blue-500 text-white'
                }`}
              >
                {modal.type === 'confirm' ? 'Yes, Continue' : 'Confirm'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* HEADER */}
      <header className="bg-gray-950 border-b border-gray-800 px-4 py-3 flex items-center justify-between z-30 select-none">
        <div className="flex items-center gap-3">
          <button
            onClick={() => setIsWatchlistOpen(true)}
            className="p-1.5 bg-gray-900 rounded border border-gray-700 hover:border-blue-500 transition-colors text-gray-300 hover:text-white"
            title="Open Watchlist"
          >
            <Menu size={22} />
          </button>
          <div className="flex items-center gap-2">
            <Activity className="text-blue-500 hidden sm:block" size={20} />
            <h1 className="text-base font-bold font-mono tracking-widest hidden sm:block text-white">
              AI TRADING PLATFORM
            </h1>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* TOP 100 SCANNER BUTTON */}
          <button
            onClick={() => setIsScannerOpen(true)}
            className="flex items-center gap-2 p-1.5 px-3 bg-indigo-900/30 rounded border border-indigo-500/40 hover:border-indigo-400 hover:bg-indigo-900/50 transition-colors text-indigo-300"
            title="Scan Top 100 Nifty Stocks (Set 1 & Set 2)"
          >
            <Radar size={16} />
            <span className="text-[11px] font-bold uppercase tracking-wider hidden sm:block">Top 100 Scan</span>
          </button>

          <div className="hidden xl:flex items-center gap-2 bg-gray-900 border border-gray-700 px-3 py-1 rounded-full">
            <DollarSign size={14} className="text-green-400" />
            <span className="text-[11px] text-gray-400 font-mono uppercase">
              {isPaperTrade ? 'Paper:' : 'Equity:'}
            </span>
            <span className="text-sm text-white font-bold font-mono">₹{virtualEquity.toLocaleString()}</span>
            {isPaperTrade && (
              <button
                onClick={handleResetEquity}
                className="text-gray-400 hover:text-blue-400 ml-1 transition-colors"
                title="Reset Virtual Funds"
              >
                <RefreshCw size={12} />
              </button>
            )}
          </div>

          <div className="hidden lg:flex items-center gap-2 bg-gray-900 border border-gray-800 px-3 py-1 rounded-full">
            <span
              className={`text-[10px] font-bold tracking-wider uppercase transition-colors ${
                isPaperTrade ? 'text-blue-400' : 'text-gray-500'
              }`}
            >
              Paper
            </span>
            <button
              onClick={handleToggleMode}
              disabled={isSettingsLoading}
              className="focus:outline-none transition-transform active:scale-95 disabled:opacity-50"
              title={isPaperTrade ? 'Switch to Live Trading' : 'Switch to Paper Trading'}
            >
              {isPaperTrade ? (
                <ToggleLeft size={24} className="text-blue-500" />
              ) : (
                <ToggleRight size={24} className="text-red-500 drop-shadow-[0_0_8px_rgba(239,68,68,0.5)]" />
              )}
            </button>
            <span
              className={`text-[10px] font-bold tracking-wider uppercase flex items-center gap-1 transition-colors ${
                !isPaperTrade ? 'text-red-400' : 'text-gray-500'
              }`}
            >
              {!isPaperTrade && <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-ping" />}
              Live
            </span>
          </div>

          <div className="text-[11px] px-3 py-1 bg-gray-900 rounded-full border border-gray-700 flex items-center gap-2 shadow-inner">
            <span
              className={`w-2 h-2 rounded-full ${backendStatus.includes('Connected') ? 'bg-green-500' : 'bg-red-500'}`}
            ></span>
            <span className="hidden md:inline text-gray-300 font-mono tracking-wider">{backendStatus}</span>
          </div>

          <button
            onClick={() => setCurrentView(currentView === 'research' ? 'portfolio' : 'research')}
            className={`flex items-center gap-2 p-1.5 px-3 rounded border transition-colors ${
              currentView === 'portfolio'
                ? 'bg-green-900/40 border-green-500/50 text-green-400'
                : 'bg-gray-800 border-gray-700 hover:border-gray-500 text-gray-300'
            }`}
          >
            <Briefcase size={16} />
            <span className="text-[11px] font-bold uppercase tracking-wider hidden sm:block">
              {currentView === 'research' ? 'Portfolio' : 'Research'}
            </span>
          </button>

          <button
            onClick={() => setIsTelemetryOpen(true)}
            className="flex items-center gap-2 p-1.5 px-3 bg-blue-900/20 rounded border border-blue-900/50 hover:border-blue-500 hover:bg-blue-900/40 transition-colors text-blue-400"
          >
            <ServerCog size={16} />
            <span className="text-[11px] font-bold uppercase tracking-wider hidden sm:block">Agents</span>
          </button>

          <button
            onClick={() => setIsBrokerModalOpen(true)}
            className="flex items-center gap-2 p-1.5 px-3 bg-emerald-900/20 rounded border border-emerald-700/50 hover:border-emerald-400 text-emerald-300 transition-colors"
            title="Connect Angel One & Telegram"
          >
            <KeyRound size={16} />
            <span className="text-[11px] font-bold uppercase tracking-wider hidden sm:block">Broker Keys</span>
          </button>

          <button
            onClick={() => supabase.auth.signOut()}
            className="p-1.5 bg-gray-900 rounded border border-gray-700 hover:border-red-500 text-gray-400 hover:text-red-400 transition-colors"
            title="Sign Out"
          >
            <LogOut size={16} />
          </button>
        </div>
      </header>

      {/* DIMMED OVERLAY FOR SIDEBARS */}
      {(isWatchlistOpen || isTelemetryOpen) && (
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 transition-opacity"
          onClick={() => {
            setIsWatchlistOpen(false);
            setIsTelemetryOpen(false);
          }}
        />
      )}

      {/* WATCHLIST SIDEBAR */}
      <div
        className={`fixed top-0 left-0 h-full w-72 bg-gray-900 border-r border-gray-700 z-50 transform transition-transform duration-300 ease-in-out flex flex-col ${
          isWatchlistOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="p-5 border-b border-gray-700 flex justify-between items-center bg-gray-800">
          <h2 className="font-bold text-white tracking-widest uppercase text-sm">Stock Alerts</h2>
          <button
            onClick={() => setIsWatchlistOpen(false)}
            className="text-gray-400 hover:text-white p-1 rounded hover:bg-gray-700 transition-colors"
          >
            <X size={20} />
          </button>
        </div>
        <div className="p-4 flex-1 overflow-y-auto">
          <Watchlist
            onSelect={(symbol) => {
              setSelectedWatchlistSymbol(symbol);
              setIsWatchlistOpen(false);
            }}
          />
        </div>
      </div>

      {/* TELEMETRY SIDEBAR */}
      <div
        className={`fixed top-0 right-0 h-full w-96 max-w-full bg-gray-900 border-l border-gray-700 z-50 transform transition-transform duration-300 ease-in-out flex flex-col shadow-2xl ${
          isTelemetryOpen ? 'translate-x-0' : 'translate-x-full'
        }`}
      >
        <div className="p-5 border-b border-gray-700 flex justify-between items-center bg-gray-800">
          <h2 className="font-bold text-blue-400 tracking-widest uppercase text-sm flex items-center gap-2">
            <ServerCog size={18} className={isAnalyzing ? 'animate-spin' : ''} />
            Agent Telemetry
          </h2>
          <button
            onClick={() => setIsTelemetryOpen(false)}
            className="text-gray-400 hover:text-white p-1 rounded hover:bg-gray-700 transition-colors"
          >
            <X size={20} />
          </button>
        </div>
        <div className="p-4 flex-1 overflow-y-auto bg-gray-950">
          <AdvancedAgentMonitor agents={agents} />
        </div>
      </div>

      {/* MAIN CONTENT AREA */}
      {currentView === 'portfolio' ? (
        <div className="flex-1 overflow-y-auto">
          <PositionsDashboard />
        </div>
      ) : (
        <main className="flex-1 p-6 grid grid-cols-1 lg:grid-cols-3 gap-6 z-10">
          <div className="lg:col-span-1 flex flex-col gap-6">
            <div className="bg-gray-800 border border-gray-700 rounded-lg p-6 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-bold text-white flex items-center gap-2">
                  <span className="w-1.5 h-6 bg-blue-500 rounded-full"></span> New Analysis
                </h2>
                <button
                  type="button"
                  onClick={() => setIsScannerOpen(true)}
                  className="text-[11px] font-bold text-indigo-400 hover:text-indigo-300 underline"
                >
                  Scan Top 100 →
                </button>
              </div>
              <AnalysisForm
                setLoading={setIsAnalyzing}
                prefilledSymbol={selectedWatchlistSymbol}
                defaultEquity={virtualEquity}
                defaultTradeMode={selectedTradeMode}
                defaultProduct={selectedProductPref}
                onRunAnalysis={handleRunAnalysis}
              />
            </div>

            <div className="flex-1 min-h-[300px]">
              <AIPredictionChart analysisData={analysisData} />
            </div>
          </div>

          <div className="lg:col-span-2 flex flex-col gap-6">
            <div className="h-[450px] w-full">
              <TradingChart symbol={analysisData?.proposal?.symbol || selectedWatchlistSymbol || ''} />
            </div>
            <div className="flex-1 min-h-[280px]">
              <ProposalCard analysisData={analysisData} onReset={handleResetAnalysis} />
            </div>
          </div>
        </main>
      )}

      {/* TOP 100 TWO-SET CASCADING SCANNER MODAL */}
      <Top100ScannerModal
        isOpen={isScannerOpen}
        onClose={() => setIsScannerOpen(false)}
        onSelectStock={(symbol: string, mode: 'ALL' | 'BUY_ONLY', product: 'INTRADAY' | 'DELIVERY') => {
          setSelectedWatchlistSymbol(symbol);
          setSelectedTradeMode(mode);
          setSelectedProductPref(product);
          setCurrentView('research');
          handleRunAnalysis({
            symbol,
            exchange: 'NSE',
            timeframe: '1Day',
            account_equity: virtualEquity,
            trade_mode_filter: mode,
            preferred_product: product,
          });
        }}
      />

      {/* BROKER & TELEGRAM SETUP MODAL */}
      <BrokerSettingsModal
        isOpen={isBrokerModalOpen}
        onClose={() => setIsBrokerModalOpen(false)}
        onSaved={(msg) => showToast(msg, 'success')}
      />
    </div>
  );
}

export default App;