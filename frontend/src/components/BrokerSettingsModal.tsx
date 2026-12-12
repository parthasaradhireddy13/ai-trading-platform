import { useState, useEffect } from 'react';
import { X, KeyRound, Send, CheckCircle2, Trash2, Shield } from 'lucide-react';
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

  const [apiKey, setApiKey] = useState('');
  const [clientId, setClientId] = useState('');
  const [password, setPassword] = useState('');
  const [totpSecret, setTotpSecret] = useState('');
  const [budget, setBudget] = useState('5000');
  const [saving, setSaving] = useState(false);

  const loadSettings = async () => {
    try {
      const res = await api.get('/settings/me');
      setBrokerConnected(res.data.broker_connected);
      setMaskedClientId(res.data.angel_client_id_masked);
      setTelegramConnected(res.data.telegram_connected);
      setTelegramUrl(res.data.telegram_connect_url);
      setBudget(String(res.data.trade_budget_inr || 5000));
    } catch (err) {
      console.error('Failed to load broker settings', err);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadSettings();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/settings/me', {
        angel_api_key: apiKey || null,
        angel_client_id: clientId || null,
        angel_password: password || null,
        angel_totp_secret: totpSecret || null,
        trade_budget_inr: parseFloat(budget) || 5000,
      });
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
          <button onClick={onClose} className="text-gray-400 hover:text-white p-1 rounded">
            <X size={18} />
          </button>
        </div>

        <div className="p-5 space-y-5 max-h-[82vh] overflow-y-auto">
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
            ) : (
              <a
                href={telegramUrl}
                target="_blank"
                rel="noreferrer"
                className="shrink-0 bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold px-3.5 py-2 rounded-lg transition-colors"
              >
                Connect Telegram
              </a>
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