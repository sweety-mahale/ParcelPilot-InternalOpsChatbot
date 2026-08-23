import React from 'react';
import type { ToolEvent } from '../lib/types';
import { Search, Database, Zap, CheckCircle, Clock } from 'lucide-react';

const TOOL_META: Record<string, { icon: React.ElementType; label: string; color: string }> = {
  search_documents: { icon: Search, label: 'Searching documents', color: 'text-blue-400' },
  query_structured_data: { icon: Database, label: 'Querying data', color: 'text-purple-400' },
  perform_action: { icon: Zap, label: 'Preparing action', color: 'text-amber-400' },
};

interface Props {
  event: ToolEvent;
  key?: React.Key;
}

export default function ToolBadge({ event }: Props) {
  const meta = TOOL_META[event.tool] ?? { icon: Clock, label: event.tool, color: 'text-slate-400' };
  const Icon = meta.icon;
  const isDone = event.type === 'tool_end';

  return (
    <div className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium
      border transition-all duration-300 animate-fade-in
      ${isDone
        ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400'
        : 'bg-surface-elevated border-surface-border ' + meta.color
      }`}>
      {isDone ? (
        <CheckCircle className="w-3 h-3" />
      ) : (
        <Icon className={`w-3 h-3 ${meta.color} animate-pulse`} />
      )}
      <span>
        {isDone ? `✓ ${event.summary || 'Done'}` : meta.label + '...'}
      </span>
    </div>
  );
}
