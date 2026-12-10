import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';

export function AIPredictionChart({ analysisData }: { analysisData: any }) {
  const proposal = analysisData?.proposal;
  const hasData = Boolean(proposal);

  let chartData = [{ name: 'Awaiting Analysis', value: 100, color: '#374151' }];
  let centerPrimaryText = '--';
  let centerSubText = 'READY';

  if (hasData) {
    const direction = proposal.direction;
    const rawScore = Number(proposal.confidence_score ?? 50);

    if (direction === 'BUY') {
      const up = Math.min(95, Math.max(60, rawScore));
      const down = Math.max(3, Math.round((100 - up) * 0.4));
      const neutral = Math.max(2, 100 - up - down);
      chartData = [
        { name: 'Uptrend', value: up, color: '#10B981' },
        { name: 'Downtrend', value: down, color: '#EF4444' },
        { name: 'Neutral', value: neutral, color: '#374151' },
      ];
      centerPrimaryText = `${up}%`;
      centerSubText = 'BUY SIGNAL';
    } else if (direction === 'SELL') {
      const down = Math.min(95, Math.max(60, 100 - rawScore));
      const up = Math.max(3, Math.round((100 - down) * 0.4));
      const neutral = Math.max(2, 100 - down - up);
      chartData = [
        { name: 'Uptrend', value: up, color: '#10B981' },
        { name: 'Downtrend', value: down, color: '#EF4444' },
        { name: 'Neutral', value: neutral, color: '#374151' },
      ];
      centerPrimaryText = `${down}%`;
      centerSubText = 'SELL SIGNAL';
    } else {
      const up = Math.round(rawScore * 0.85);
      const down = Math.round((100 - rawScore) * 0.85);
      const neutral = Math.max(5, 100 - up - down);
      chartData = [
        { name: 'Uptrend', value: up, color: '#10B981' },
        { name: 'Downtrend', value: down, color: '#EF4444' },
        { name: 'Neutral', value: neutral, color: '#374151' },
      ];
      centerPrimaryText = 'HOLD';
      centerSubText = `SCORE ${rawScore}/100`;
    }
  }

  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg p-5 h-full flex flex-col relative shadow-lg">
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-gray-300 text-sm font-bold uppercase tracking-widest">AI Prediction</h3>
        <span className="text-xs bg-gray-900 border border-gray-700 px-2 py-1 rounded text-blue-400 font-mono">
          {hasData ? 'CONFIDENCE' : 'STANDBY'}
        </span>
      </div>

      <div className="flex-1 w-full min-h-[200px] relative">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              cx="50%"
              cy="50%"
              innerRadius={70}
              outerRadius={90}
              paddingAngle={hasData ? 4 : 0}
              dataKey="value"
              stroke="none"
              cornerRadius={4}
            >
              {chartData.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.color} />
              ))}
            </Pie>
            {hasData && (
              <Tooltip
                contentStyle={{ backgroundColor: '#111827', borderColor: '#374151', borderRadius: '8px', color: '#fff' }}
                itemStyle={{ color: '#fff' }}
              />
            )}
          </PieChart>
        </ResponsiveContainer>

        <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
          <span className="text-3xl font-black text-white">{centerPrimaryText}</span>
          <span className="text-xs text-gray-400 uppercase tracking-widest mt-1">{centerSubText}</span>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2 mt-2 border-t border-gray-700 pt-4">
        {hasData ? (
          chartData.map((item) => (
            <div key={item.name} className="flex flex-col items-center bg-gray-900/50 rounded py-2">
              <span className="text-gray-400 text-xs uppercase mb-1">{item.name}</span>
              <div className="flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: item.color }}></span>
                <span className="text-white font-mono font-semibold">{item.value}%</span>
              </div>
            </div>
          ))
        ) : (
          <div className="col-span-3 text-center text-xs text-gray-500 py-2">
            Run an analysis to calculate AI probabilities
          </div>
        )}
      </div>
    </div>
  );
}