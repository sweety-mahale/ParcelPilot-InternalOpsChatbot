import React from 'react';
import type { ActionPreview } from '../lib/types';
import { AlertTriangle, CheckCircle, XCircle, Zap } from 'lucide-react';

interface Props {
  action: ActionPreview;
  onConfirm: () => void;
  onCancel: () => void;
  loading?: boolean;
}

const ACTION_LABELS: Record<string, string> = {
  create_escalation: 'Create Escalation',
  update_ticket: 'Update Ticket',
  create_followup_task: 'Create Follow-up Task',
};

export default function ConfirmModal({ action, onConfirm, onCancel, loading }: Props) {
  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4 animate-fade-in">
      <div className="glass-card w-full max-w-md shadow-2xl animate-slide-up">
        {/* Header */}
        <div className="flex items-center gap-3 p-5 border-b border-surface-border">
          <div className="w-10 h-10 bg-amber-500/20 rounded-lg flex items-center justify-center flex-shrink-0">
            <Zap className="w-5 h-5 text-amber-400" />
          </div>
          <div>
            <h2 className="text-white font-semibold text-sm">
              {ACTION_LABELS[action.action_type] ?? action.action_type}
            </h2>
            <p className="text-slate-400 text-xs mt-0.5">Action requires confirmation</p>
          </div>
        </div>

        {/* Body */}
        <div className="p-5 space-y-4">
          <div className="bg-amber-500/10 border border-amber-500/20 rounded-lg px-4 py-3">
            <div className="flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
              <div>
                <p className="text-amber-300 text-sm font-medium mb-1">Action Preview</p>
                <p className="text-amber-200/80 text-sm">{action.preview}</p>
              </div>
            </div>
          </div>

          {/* Params */}
          {action.params && Object.keys(action.params).length > 0 && (
            <div className="bg-surface-elevated rounded-lg p-3 text-xs space-y-1.5">
              {Object.entries(action.params).map(([k, v]) => (
                <div key={k} className="flex gap-2">
                  <span className="text-slate-500 capitalize w-28 flex-shrink-0">{k.replace(/_/g, ' ')}:</span>
                  <span className="text-slate-300">{String(v)}</span>
                </div>
              ))}
            </div>
          )}

          <p className="text-slate-400 text-xs">
            This action will be recorded in the audit log. No external systems will be affected (mocked).
          </p>
        </div>

        {/* Actions */}
        <div className="flex gap-3 p-5 border-t border-surface-border">
          <button
            onClick={onCancel}
            disabled={loading}
            className="btn-ghost flex-1 flex items-center justify-center gap-2 border border-surface-border"
          >
            <XCircle className="w-4 h-4" />
            Cancel
          </button>
          <button
            onClick={onConfirm}
            disabled={loading}
            className="btn-primary flex-1 flex items-center justify-center gap-2"
          >
            {loading ? (
              <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            ) : (
              <CheckCircle className="w-4 h-4" />
            )}
            Confirm Action
          </button>
        </div>
      </div>
    </div>
  );
}
