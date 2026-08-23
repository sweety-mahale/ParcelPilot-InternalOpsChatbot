import React, { useState } from 'react';
import type { Source } from '../lib/types';
import { ChevronDown, ChevronUp, FileText, AlertTriangle, CheckCircle, XCircle } from 'lucide-react';

function ReliabilityBadge({ label, rank }: { label: string; rank: number }) {
  if (rank <= 2) return <span className="badge-source-high">HIGH</span>;
  if (rank === 3) return <span className="badge-source-medium">MEDIUM</span>;
  if (rank === 4) return <span className="badge-source-deprecated">DEPRECATED</span>;
  return <span className="badge-source-historical">HISTORICAL</span>;
}

function SourceIcon({ rank }: { rank: number }) {
  if (rank <= 2) return <CheckCircle className="w-4 h-4 text-emerald-400 flex-shrink-0" />;
  if (rank === 3) return <FileText className="w-4 h-4 text-blue-400 flex-shrink-0" />;
  if (rank === 4) return <AlertTriangle className="w-4 h-4 text-amber-400 flex-shrink-0" />;
  return <XCircle className="w-4 h-4 text-red-400 flex-shrink-0" />;
}

interface Props {
  sources: Source[];
}

export default function SourceCard({ sources }: Props) {
  const [expanded, setExpanded] = useState(false);

  if (!sources.length) return null;

  const sorted = [...sources].sort((a, b) => a.rank - b.rank);

  return (
    <div className="mt-2 border border-surface-border rounded-lg overflow-hidden text-xs animate-fade-in">
      <button
        onClick={() => setExpanded(e => !e)}
        className="w-full flex items-center justify-between px-3 py-2 bg-surface-elevated hover:bg-surface-border/50 transition-colors"
      >
        <span className="text-slate-400 font-medium">
          {sources.length} source{sources.length !== 1 ? 's' : ''} cited
        </span>
        {expanded ? <ChevronUp className="w-3.5 h-3.5 text-slate-400" /> : <ChevronDown className="w-3.5 h-3.5 text-slate-400" />}
      </button>

      {expanded && (
        <div className="divide-y divide-surface-border">
          {sorted.map((src, i) => (
            <div key={i} className="px-3 py-2.5 bg-surface-card">
              <div className="flex items-start gap-2">
                <SourceIcon rank={src.rank} />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap mb-1">
                    <span className="text-slate-300 font-medium truncate">{src.file}</span>
                    <ReliabilityBadge label={src.label} rank={src.rank} />
                  </div>
                  {(src.rank === 4) && (
                    <p className="text-amber-400 text-xs mb-1">
                      ⚠️ Deprecated — superseded by current policy. Do not use for current guidance.
                    </p>
                  )}
                  {(src.rank === 5) && (
                    <p className="text-red-400 text-xs mb-1">
                      ⚠️ Historical ticket resolution — context only, may contain incorrect guidance.
                    </p>
                  )}
                  {src.excerpt && (
                    <p className="text-slate-500 line-clamp-2 italic">"{src.excerpt}..."</p>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
