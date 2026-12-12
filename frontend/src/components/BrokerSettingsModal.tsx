import { useState, useEffect, useCallback } from 'react';
import { X, KeyRound, Send, CheckCircle2, Trash2, Shield, RefreshCw } from 'lucide-react';
import { api } from '../lib/api';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onSaved: (msg: string) => void;
}

export function BrokerSettingsModal({ isOpen, onClose, onSaved }: Props) {
  const [brokerConnected, setBrokerConnected] = useState(false);
  const [maskedClientId, setMaskedClientId] = useState<string | null>(null);
  const [telegramConnected, setTelegramConnected] = useState(false);
  const [telegramUrl, setTelegramUrl] = useState('');
  const [loadingSettings, setLoadingSettings] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [apiKey, setApiKey] = useState('');
  const [clientId, setClientId] = useState('');
  const [password, setPassword] = useState('');
  const [totpSecret, setTotpSecret] = useState('');
  const [budget, setBudget] = useState('5000');
  const [saving, setSaving] = useState(false);

  const loadSettings = useCallback(async () => {
    setLoadingSettings(true);
    setLoadError(null);
    try {
      const res = await api.get('/settings/me');
      setBrokerConnected(Boolean(res.data.broker_connected));
      setMaskedClientId(res.data.angel_client_id_masked || null);
      setTelegramConnected(Boolean(res.data.telegram_connected));
      setTelegramUrl(res.data.telegram_connect_url || '');
      setBudget(String(res.data.trade_budget_inr || 5000));
    } catch (err) {
      console.error('Failed to load broker settings', err);
      setLoadError('Could not load connection status. Click refresh to retry.');
    } finally {
      setLoadingSettings(false);
    }
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    loadSettings();

    // Auto-refresh status when user switches back from Telegram tab/app
    const handleFocus = () => {
      loadSettings();
    };
    window.addEventListener('focus', handleFocus);
    return () => window.removeEventListener('focus', handleFocus);
  }, [isOpen, loadSettings]);

  if (!isOpen) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Record<string, string | number | null> = {
        trade_budget_inr: parseFloat(budget) || 5000,
      };
      if (apiKey.trim()) payload.angel_api_key = apiKey.trim();
      if (clientId.trim()) payload.angel_client_id = clientId.trim();
      if (password.trim()) payload.angel_password = password.trim();
      if (totpSecret.trim()) payload.angel_totp_secret = totpSecret.trim();

      await api.post('/settings/me', payload);
      setApiKey('');
      setClientId('');
      setPassword('');
      setTotpSecret('');
      await loadSettings();
      onSaved('Encrypted Angel One settings saved!');
    } catch {
      onSaved('Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleDisconnect = async () => {
    setSaving(true);
    try {
      await api.delete('/settings/me/broker');
      await loadSettings();
      onSaved('Broker keys removed from vault.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/75 backdrop-blur-sm z-[90] flex items-center justify-center p-4">
      <div className="bg-gray-900 border border-gray-700 rounded-xl shadow-2xl w-full max-w-lg overflow-hidden">
        <div className="p-4 border-b border-gray-800 bg-gray-950 flex items-center justify-between">
          <h3 className="text-sm font-bold uppercase tracking-wider text-white flex items-center gap-2">
            <KeyRound size={17} className="text-blue-400" />
            Broker & Telegram Setup
          </h3>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={loadSettings}
              disabled={loadingSettings}
              title="Refresh status"
              className="text-gray-400 hover:text-white p-1 rounded disabled:opacity-50"
            >
              <RefreshCw size={15} className={loadingSettings ? 'animate-spin' : ''} />
            </button>
            <button
              type="button"
              onClick={onClose}
              className="text-gray-400 hover:text-white p-1 rounded"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        <div className="p-5 space-y-5 max-h-[82vh] overflow-y-auto">
          {loadError && (
            <div className="text-xs text-red-400 bg-red-950/40 border border-red-800/50 rounded-lg px-3 py-2">
              {loadError}
            </div>
          )}

          {/* 1-CLICK TELEGRAM LINK */}
          <div className="bg-gray-950 border border-gray-800 rounded-lg p-4 flex items-center justify-between gap-4">
            <div>
              <div className="text-xs font-bold uppercase tracking-wider text-gray-300 flex items-center gap-2">
                <Send size={14} className="text-sky-400" />
                Telegram Live Alerts
              </div>
              <p className="text-xs text-gray-400 mt-1">
                {telegramConnected
                  ? 'Connected! Private SELL, BUY, and 3:35 PM summaries go straight to your DM.'
                  : 'Click Connect, then tap START in Telegram to receive instant private stock alerts.'}
              </p>
            </div>

            {telegramConnected ? (
              <span className="shrink-0 inline-flex items-center gap-1.5 text-xs font-bold text-emerald-400 bg-emerald-950/50 border border-emerald-700/50 px-3 py-1.5 rounded-full">
                <CheckCircle2 size={14} /> Linked
              </span>
            ) : telegramUrl ? (
              <a
                href={telegramUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="shrink-0 bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold px-3.5 py-2 rounded-lg transition-colors"
              >
                Connect Telegram
              </a>
            ) : (
              <button
                type="button"
                disabled
                className="shrink-0 bg-gray-800 text-gray-400 text-xs font-bold px-3.5 py-2 rounded-lg cursor-not-allowed"
              >
                {loadingSettings ? 'Loading...' : 'Unavailable'}
              </button>
            )}
          </div>

          {/* ANGEL ONE ENCRYPTED VAULT */}
          <form onSubmit={handleSave} className="space-y-3.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-gray-300 flex items-center gap-1.5">
                <Shield size={14} className="text-emerald-400" />
                Angel One SmartAPI Keys (Stored Encrypted)
              </span>
              {brokerConnected && (
                <span className="text-[11px] font-mono text-emerald-400">
                  Connected ({maskedClientId})
                </span>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] text-gray-400 mb-1">SmartAPI Key</label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder={brokerConnected ? '•••••••• (saved)' : 'Enter API Key'}
                  className="w-full bg-gray-950 border border-gray-700 rounded px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] text-gray-400 mb-1">Client ID</label>
                <input
                  type="text"
                  value={clientId}
                  onChange={(e) => setClientId(e.target.value)}
                  placeholder={brokerConnected ? `${maskedClientId} (saved)` : 'e.g. A123456'}
                  className="w-full bg-gray-950 border border-gray-700 rounded px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] text-gray-400 mb-1">Trading PIN / Password</label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={brokerConnected ? '•••• (saved)' : '4-digit PIN'}
                  className="w-full bg-gray-950 border border-gray-700 rounded px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] text-gray-400 mb-1">TOTP Secret Key</label>
                <input
                  type="password"
                  value={totpSecret}
                  onChange={(e) => setTotpSecret(e.target.value)}
                  placeholder={brokerConnected ? '•••••••• (saved)' : 'Base32 TOTP Secret'}
                  className="w-full bg-gray-950 border border-gray-700 rounded px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-[11px] text-gray-400 mb-1">
                Per-Trade Budget for Buy Suggestions (₹)
              </label>
              <input
                type="number"
                min={500}
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                className="w-full bg-gray-950 border border-gray-700 rounded px-3 py-2 text-xs text-white font-mono focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="flex items-center justify-between pt-2">
              {brokerConnected ? (
                <button
                  type="button"
                  onClick={handleDisconnect}
                  disabled={saving}
                  className="inline-flex items-center gap-1.5 text-xs text-red-400 hover:text-red-300"
                >
                  <Trash2 size={14} /> Remove Keys
                </button>
              ) : (
                <span />
              )}

              <button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-bold px-4 py-2 rounded-lg transition-colors"
              >
                {saving ? 'Saving...' : 'Save Keys Securely'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}