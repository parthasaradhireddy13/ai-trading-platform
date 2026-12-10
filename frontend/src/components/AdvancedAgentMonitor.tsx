import { useState } from 'react';
import { 
  CheckCircle2, 
  CircleDashed, 
  XCircle, 
  Clock, 
  ChevronDown, 
  ChevronRight, 
  Terminal,
  Activity
} from 'lucide-react';

export type AgentStatus = 'idle' | 'running' | 'completed' | 'error';

export interface AgentActivity {
  id: string;
  name: string;
  status: AgentStatus;
  currentTask: string;
  latestOutput: string;
  logs: string[];
}

export function AdvancedAgentMonitor({ agents }: { agents: AgentActivity[] }) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const toggleExpand = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  const getStatusIcon = (status: AgentStatus) => {
    switch (status) {
      case 'completed': return <CheckCircle2 size={18} className="text-green-500" />;
      case 'running': return <CircleDashed size={18} className="text-blue-500 animate-spin" />;
      case 'error': return <XCircle size={18} className="text-red-500" />;
      case 'idle': return <Clock size={18} className="text-gray-600" />;
    }
  };

  return (
    <div className="bg-gray-900 border border-gray-700 rounded-lg p-4 shadow-xl w-full flex flex-col max-h-[600px]">
      <div className="flex items-center gap-2 mb-4 border-b border-gray-800 pb-3">
        <Activity size={18} className="text-blue-400" />
        <h3 className="text-gray-200 text-sm font-bold uppercase tracking-widest">
          Live System Telemetry
        </h3>
      </div>
      
      <div className="flex flex-col gap-2 overflow-y-auto pr-2 custom-scrollbar">
        {agents.map((agent) => {
          const isExpanded = expandedId === agent.id;
          
          return (
            <div 
              key={agent.id} 
              className={`border rounded-lg transition-colors duration-200 ${
                agent.status === 'running' ? 'border-blue-500/50 bg-blue-900/10' : 'border-gray-800 bg-gray-900/50'
              }`}
            >
              {/* Header Row - Always Visible */}
              <div 
                onClick={() => toggleExpand(agent.id)}
                className="flex items-center gap-3 p-3 cursor-pointer hover:bg-gray-800/50 rounded-t-lg"
              >
                {getStatusIcon(agent.status)}
                
                <div className="flex-1 min-w-0">
                  <div className="flex justify-between items-end mb-1">
                    <span className={`font-mono font-bold text-sm ${agent.status === 'running' ? 'text-blue-400' : 'text-gray-300'}`}>
                      {agent.name}
                    </span>
                    <span className="text-xs text-gray-500 uppercase tracking-wider">
                      {agent.status}
                    </span>
                  </div>
                  <div className="text-xs text-gray-400 truncate">
                    {agent.currentTask || 'Waiting for system trigger...'}
                  </div>
                </div>

                <div className="text-gray-500">
                  {isExpanded ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
                </div>
              </div>

              {/* Expanded Details Panel */}
              {isExpanded && (
                <div className="p-3 border-t border-gray-800 bg-black/40 rounded-b-lg">
                  <div className="mb-3">
                    <span className="text-xs text-gray-500 uppercase block mb-1">Latest Output</span>
                    <div className="text-sm text-green-400 font-mono bg-green-950/30 p-2 rounded border border-green-900/50">
                      {agent.latestOutput || 'No output generated yet.'}
                    </div>
                  </div>
                  
                  <div>
                    <span className="text-xs text-gray-500 uppercase flex items-center gap-1 mb-1">
                      <Terminal size={12} /> Execution Logs
                    </span>
                    <div className="bg-gray-950 rounded p-2 text-xs font-mono text-gray-400 max-h-40 overflow-y-auto">
                      {(!agent.logs || agent.logs.length === 0) ? (
                        <span className="text-gray-600">No logs available.</span>
                      ) : (
                        agent.logs.map((log, i) => (
                          <div key={i} className="mb-1 border-b border-gray-900 pb-1 last:border-0">
                            <span className="text-blue-500 mr-2">{'>'}</span>
                            {log}
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}