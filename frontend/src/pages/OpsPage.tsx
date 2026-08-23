import React, { useEffect, useState, useCallback } from 'react';
import { Package, LogOut, RefreshCw, Ticket, ShoppingBag, AlertCircle, CheckSquare, User } from 'lucide-react';
import { useAuth } from '../lib/auth.tsx';
import { fetchIssues, fetchStats } from '../lib/api';
import type { Issue, Stats } from '../lib/types';
import IssuesFeed from '../components/IssuesFeed';
import ChatWindow from '../components/ChatWindow';

export default function OpsPage() {
  const { user, token, logout } = useAuth();
  const [issues, setIssues] = useState<Issue[]>([]);
  const [issueStats, setIssueStats] = useState<{ critical: number; high: number; medium: number; total: number }>();
  const [stats, setStats] = useState<Stats | null>(null);
  const [issuesLoading, setIssuesLoading] = useState(true);
  const [prefillQuery, setPrefillQuery] = useState<string | undefined>();

  const loadData = useCallback(async () => {
    if (!token) return;
    setIssuesLoading(true);
    try {
      const [issueData, statsData] = await Promise.all([
        fetchIssues(token),
        fetchStats(token).catch(() => null),
      ]);
      setIssues(issueData.issues);
      setIssueStats({ critical: issueData.critical, high: issueData.high, medium: issueData.medium, total: issueData.total });
      if (statsData) setStats(statsData);
    } catch (e) {
      console.error('Failed to load data', e);
    } finally {
      setIssuesLoading(false);
    }
  }, [token]);

  useEffect(() => { loadData(); }, [loadData]);

  const criticalCount = issues.filter(i => i.priority === 'critical').length;

  return (
    <div className="h-screen flex flex-col bg-surface overflow-hidden">
      {/* Top nav */}
      <header className="border-b border-surface-border flex-shrink-0 bg-surface-card">
        <div className="px-4 py-3 flex items-center justify-between">
          {/* Left: logo + title */}
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-brand-500 rounded-lg flex items-center justify-center shadow-lg shadow-brand-500/30">
              <Package className="w-4 h-4 text-white" />
            </div>
            <div>
              <h1 className="text-sm font-bold text-white leading-none">ParcelPilot Ops</h1>
              <p className="text-xs text-slate-500 leading-none mt-0.5">Internal Operations Centre</p>
            </div>
          </div>

          {/* Centre: stats */}
          {stats && (
            <div className="hidden md:flex items-center gap-4">
              {[
                { icon: Ticket, label: 'Open', value: stats.open_tickets, color: criticalCount > 0 ? 'text-red-400' : 'text-slate-300' },
                { icon: ShoppingBag, label: 'Orders', value: stats.total_orders, color: 'text-slate-300' },
                { icon: CheckSquare, label: 'Actions', value: stats.executed_actions, color: 'text-slate-300' },
              ].map(({ icon: Icon, label, value, color }) => (
                <div key={label} className="flex items-center gap-1.5 text-xs">
                  <Icon className={`w-3.5 h-3.5 ${color}`} />
                  <span className="text-slate-500">{label}:</span>
                  <span className={`font-semibold ${color}`}>{value}</span>
                </div>
              ))}
              {criticalCount > 0 && (
                <span className="badge-critical animate-pulse">
                  <AlertCircle className="w-3 h-3" />
                  {criticalCount} Critical
                </span>
              )}
            </div>
          )}

          {/* Right: user + actions */}
          <div className="flex items-center gap-2">
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-400">
              <User className="w-3.5 h-3.5" />
              <span>{user?.name}</span>
              <span className="badge bg-brand-500/20 text-brand-500 border-brand-500/30">{user?.role}</span>
            </div>
            <button onClick={loadData} className="btn-ghost p-1.5" title="Refresh">
              <RefreshCw className={`w-4 h-4 ${issuesLoading ? 'animate-spin' : ''}`} />
            </button>
            <button onClick={logout} className="btn-ghost p-1.5" title="Logout">
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {/* Main split layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left panel: issues feed */}
        <div className="w-80 flex-shrink-0 border-r border-surface-border flex flex-col overflow-hidden">
          <IssuesFeed
            issues={issues}
            loading={issuesLoading}
            stats={issueStats}
            onQueryClick={(q) => setPrefillQuery(q)}
          />
        </div>

        {/* Right panel: chat */}
        <div className="flex-1 flex flex-col overflow-hidden">
          <ChatWindow
            prefillQuery={prefillQuery}
            onPrefillConsumed={() => setPrefillQuery(undefined)}
          />
        </div>
      </div>
    </div>
  );
}
