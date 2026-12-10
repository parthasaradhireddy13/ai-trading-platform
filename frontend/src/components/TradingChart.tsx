import { BarChart3 } from 'lucide-react';

export function TradingChart({ symbol }: { symbol?: string }) {
  // Strip everything down to the pure ticker
  const cleanSymbol = symbol
    ?.toUpperCase()
    .replace('NSE:', '')
    .replace('BSE:', '')
    .replace('-EQ', '')
    .trim();

  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg p-2 h-full w-full flex flex-col shadow-lg relative">
      {!cleanSymbol ? (
        <div className="absolute inset-0 flex flex-col items-center justify-center text-gray-500 bg-[#111827] rounded z-10">
          <BarChart3 size={48} className="mb-3 opacity-20 text-gray-400" />
          <span className="text-sm font-bold uppercase tracking-widest text-gray-400">Chart Standby</span>
          <span className="text-xs mt-1">Select a stock to load the chart</span>
        </div>
      ) : (
        <div className="flex-1 w-full h-full rounded overflow-hidden relative">
          
          {/* Disclaimer badge explaining the price difference */}
          <div className="absolute top-2 right-12 z-10 pointer-events-none">
             <span className="bg-gray-900/90 text-gray-400 font-mono text-[9px] px-2 py-1 rounded border border-gray-700 backdrop-blur-sm tracking-wider">
               CHART: BSE FEED | EXECUTION: NSE FEED
             </span>
          </div>

          {/* IFRAME EMBED: Routed through BSE to bypass TradingView's NSE block */}
          <iframe
            title="TradingView Chart"
            src={`https://s.tradingview.com/widgetembed/?symbol=BSE:${cleanSymbol}&interval=D&theme=dark&style=1&timezone=Asia%2FKolkata&locale=in`}
            width="100%"
            height="100%"
            frameBorder="0"
            allowTransparency={true}
            scrolling="no"
            allowFullScreen={true}
          />
        </div>
      )}
    </div>
  );
}