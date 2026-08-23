import React, { useState } from 'react';
import type { Issue } from '../lib/types';
import { AlertTriangle, AlertCircle, Info, ChevronDown, ChevronUp, MessageSquare, Users, Ticket } from 'lucide-react';

function PriorityIcon({ priority }: { priority: string }) {
  if (priority === 'critical') return <AlertCircle className="w-4 h-4 text-red-400" />;
  if (priority === 'high') return <AlertTriangle className="w-4 h-4 text-orange-400" />;
  return <Info className="w-4 h-4 text-yellow-400" />;
}

function PriorityBar({ priority }: { priority: string }) {
  const cls = priority === 'critical'
    ? 'bg-red-500'
    : priority === 'high'
      ? 'bg-orange-500'
      : 'bg-yellow-500';
  return <div className={`absolute left-0 top-0 bottom-0 w-0.5 ${cls} rounded-l`} />;
}

interface IssueCardProps {
  issue: Issue;
  onQueryClick: (query: string) => void;
  key?: React.Key;
}

function formatAge(minutes: number): string {
  const absMins = Math.abs(minutes);
  if (absMins < 60) {
    return `${Math.round(absMins)}m ago`;
  }
  const hours = absMins / 60;
  if (hours < 24) {
    const roundedHours = Math.round(hours);
    return `${roundedHours}h ago`;
  }
  const days = Math.round(hours / 24);
  return `${days}d ago`;
}

function IssueCard({ issue, onQueryClick }: IssueCardProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="relative glass-card pl-4 overflow-hidden animate-slide-up">
      <PriorityBar priority={issue.priority} />
      <div className="p-3">
        <div className="flex items-start gap-2">
          <PriorityIcon priority={issue.priority} />
          <div className="flex-1 min-w-0">
            <p className="text-slate-200 text-xs font-medium leading-snug">{issue.title}</p>
            <div className="flex items-center gap-3 mt-1.5">
              {issue.age_minutes !== undefined && issue.age_minutes !== null && (
                <span className="text-slate-500 text-xs">Detected {formatAge(issue.age_minutes)}</span>
              )}
              {issue.account_names?.length > 0 && (
                <span className="flex items-center gap-1 text-slate-500 text-xs">
                  <Users className="w-3 h-3" />
                  {issue.account_names.join(', ')}
                </span>
              )}
              {issue.related_tickets?.length > 0 && (
                <span className="flex items-center gap-1 text-slate-500 text-xs">
                  <Ticket className="w-3 h-3" />
                  {issue.related_tickets.join(', ')}
                </span>
              )}
            </div>
          </div>
          <button onClick={() => setExpanded(e => !e)} className="text-slate-500 hover:text-slate-300 ml-1 flex-shrink-0">
            {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          </button>
        </div>

        {expanded && (
          <div className="mt-3 space-y-2 animate-fade-in">
            <p className="text-slate-400 text-xs">{issue.description}</p>
            <div className={`text-xs rounded px-2 py-1.5 ${issue.priority === 'critical' ? 'bg-red-500/10 text-red-400' :
                issue.priority === 'high' ? 'bg-orange-500/10 text-orange-400' :
                  'bg-yellow-500/10 text-yellow-400'
              }`}>
              <strong>Action: </strong>{issue.recommended_action}
            </div>
            {issue.csm && (
              <p className="text-slate-500 text-xs">CSM: {issue.csm}</p>
            )}
            <button
              onClick={() => onQueryClick(issue.suggested_query)}
              className="flex items-center gap-1.5 text-brand-500 hover:text-brand-400 text-xs font-medium transition-colors"
            >
              <MessageSquare className="w-3 h-3" />
              Investigate in chat →
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

interface Props {
  issues: Issue[];
  loading: boolean;
  onQueryClick: (query: string) => void;
  stats?: { critical: number; high: number; medium: number; total: number };
}

export default function IssuesFeed({ issues, loading, onQueryClick, stats }: Props) {
  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-4 py-3 border-b border-surface-border flex-shrink-0">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-sm font-semibold text-white">Proactive Issues</h2>
          {!loading && stats && (
            <span className="text-xs text-slate-500">{stats.total} detected</span>
          )}
        </div>
        {stats && !loading && (
          <div className="flex gap-2">
            {stats.critical > 0 && <span className="badge-critical">{stats.critical} Critical</span>}
            {stats.high > 0 && <span className="badge-high">{stats.high} High</span>}
            {stats.medium > 0 && <span className="badge-medium">{stats.medium} Medium</span>}
          </div>
        )}
      </div>

      {/* Issues list */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {loading && (
          <div className="flex items-center justify-center py-8">
            <div className="flex flex-col items-center gap-2">
              <span className="w-6 h-6 border-2 border-brand-500/30 border-t-brand-500 rounded-full animate-spin" />
              <span className="text-slate-500 text-xs">Scanning for issues...</span>
            </div>
          </div>
        )}

        {!loading && issues.length === 0 && (
          <div className="text-center py-8 text-slate-500 text-sm">
            <div className="text-2xl mb-2">✅</div>
            No issues detected
          </div>
        )}

        {!loading && issues.map(issue => (
          <IssueCard key={issue.id} issue={issue} onQueryClick={onQueryClick} />
        ))}
      </div>
    </div>
  );
}
